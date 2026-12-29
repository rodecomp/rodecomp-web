"""Read-only inventory of native reference prerequisites, never archive extraction."""
import argparse
import hashlib
import json
from pathlib import Path

from sandbox import ROOT, BUILD, snapshot
from structural import CPP, Parser, _walk


def login_textures():
    source=ROOT/'upstream/rodecomp/Source/UI/Dialogs/UIMessageBox.cpp'
    nodes=Parser(CPP).parse(source.read_bytes()).root_node.named_children
    index,=[i for i,n in enumerate(nodes) if n.type=='comment' and n.text==b'// FUNCTION: fn_11742']
    fn=nodes[index+1]
    if fn.type!='function_definition' or fn.has_error or hashlib.sha256(fn.text).hexdigest()!='1fe8e20a5161fb169f5e6c2ef0f54171af6dcb2bda23a27899de2c3897648fae':
        raise ValueError('Review UILoginWnd::OnCreate texture references')
    literals=[json.loads(n.text.decode()).replace('\\','/') for n in _walk(fn) if n.type=='string_literal']
    prefix,=[s for s in literals if s.endswith('/login_interface/')]
    return sorted({'data/texture/'+(s if '/' in s else prefix+s) for s in literals if s.endswith(('.bmp','.tga'))})


def inventory(folder):
    root=folder.resolve(strict=True)
    files={}
    for name in [*login_textures(),'data/model/3dmob/guildflag90_1.gr2']:
        path=(root/name).resolve()
        if not path.is_relative_to(root): raise ValueError('Reference escapes selected directory')
        if path.is_file():
            with path.open('rb') as stream:
                files[name]=dict(size=path.stat().st_size,sha256=hashlib.file_digest(stream,'sha256').hexdigest())
        else:
            files[name]=None
    return files


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('client',type=Path)
    args=parser.parse_args()
    pins=snapshot()
    files=inventory(args.client)
    missing=[k for k,v in files.items() if v is None]
    report=dict(inputs=pins,scope='loose files only; archive contents unknown',files=files,missing=missing)
    out=BUILD/'reports/native-reference.json'
    out.parent.mkdir(exist_ok=True,parents=True)
    out.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    print(f'{len(files)-len(missing)}/{len(files)} exact loose asset paths present; archive contents not inspected')
