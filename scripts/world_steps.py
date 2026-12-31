"""Serial client profile: all dependencies must be mounted before InitWorld.

Publish deferred actors during the original OnProcess. The desktop thread
failure path calls FinishModelLoading and zeroes pending before publication;
that path is not a suitable serial substitute.
"""
from hashlib import sha256
from sandbox import ROOT, BUILD, snapshot
from structural import CPP, Parser, _walk
from audit import save

# The worker runs no protection threads. The native header declares the loader
# with this equivalent return type, which DWORD does not match on wasm32.
FILE_EDITS = {
    'WorldModelLoading': [(b'#include "Security/ThemidaMgr.h"', b''),
                          (b'DWORD WINAPI CWorld::LoadDeferredModels', b'unsigned long CWorld::LoadDeferredModels')],
}

RULES = {
    'WorldModelLoading': ('295af962679f60fda9cea7321e603b9c09b5b22ed147730d53ec355f3d126015', {
        'LoadDeferredModels': [
            (b's_threadIds.insert(', b''), (b'SetThreadPriority(', b''),
            (b'InterlockedIncrement(&world->pending);', b'++world->pending;'),
            (b'Sleep(0);', b''), (b's_threadIds.erase(', b'')],
        'InitWorld': [(b'DWORD threadId;',b''), (b'hObject = CreateThread(',b''),
                      (b'if (!hObject)', b'CWorld::LoadDeferredModels(this);\n    g_deferredWorldModels.clear();')],
    }),
    'WorldModelView': ('88d9a1dc720d8961ae15a67c9b000accbfac96a7f55995c0938751e3e97d85bc', {
        'FinishModelLoading': [(b'if (hObject)',b'')],
    }),
    'WorldObjects': ('55eeb8f0d7a3d03b98e34155c56a6af070f919bc3b40ad59145214bb3f7cb2c0', {
        'OnExitFrame': [(b'if (hObject)',b'')],
        'AddModel': [(b'InterlockedIncrement(&this->pending);',b'++this->pending;')],
        'OnProcess': [(b'_InterlockedDecrement(&this->pending);',b'--this->pending;')],
    }),
}


def definitions(data):
    # Calling convention macro is not a C++ token. Preserve all byte offsets.
    root=Parser(CPP).parse(data.replace(b' WINAPI ',b'        ')).root_node
    return [n for n in root.named_children if n.type=='function_definition']


def function(nodes, name):
    match, = [n for n in nodes if b'CWorld::'+name.encode()+b'(' in n.text.split(b'{',1)[0]]
    if match.has_error: raise ValueError(f'{name}: invalid function at {match.start_point}')
    return match


def adapt(name, data):
    expected,rules=RULES[name]
    if sha256(data).hexdigest()!=expected: raise ValueError(f'{name}: review loading/publication contract')
    nodes=definitions(data)
    edits=[]
    for key,operations in rules.items():
        body=function(nodes,key).child_by_field_name('body')
        for prefix,new in operations:
            match,=[n for n in _walk(body) if n.type in ('declaration','if_statement','expression_statement') and n.text.startswith(prefix)]
            edits.append((match.start_byte,match.end_byte,new))
    for old,new in FILE_EDITS.get(name,()):
        if data.count(old)!=1: raise ValueError(f'{name}: expected one {old.decode()}')
        start=data.index(old)
        edits.append((start,start+len(old),new))
    result=bytearray()
    ranges=[]
    cursor=0
    for start,end,new in sorted(edits):
        if start<cursor: raise ValueError('Overlapping scheduler edits')
        result.extend(data[cursor:start])
        ranges.append(dict(original=[start,end],generated=[len(result),len(result)+len(new)]))
        result.extend(new)
        cursor=end
    result.extend(data[cursor:])
    nodes=definitions(bytes(result))
    for key in rules:
        method=function(nodes,key)
        if b'WaitForSingleObject(' in method.text or b'CreateThread(' in method.text:
            raise ValueError(f'{key}: desktop wait survived')
    return bytes(result),ranges


def main():
    pins=snapshot()
    output=BUILD/'serial-world'
    generated={}
    for name in RULES:
        path=ROOT/'upstream/rodecomp/Source/Contents/World'/(name+'.cpp')
        generated[name]=adapt(name,path.read_bytes())
    if snapshot()!=pins: raise RuntimeError('Source drift')
    output.mkdir(exist_ok=True)
    for name,(data,_) in generated.items(): (output/(name+'.cpp')).write_bytes(data)
    save(output/'sources.json',dict(inputs=pins,edits={k:v[1] for k,v in generated.items()}))
    # Exercise the actual serial publication and cleanup statements without
    # pulling unrelated UI, movie, input or service dependencies into the test.
    objects=definitions(generated['WorldObjects'][0])
    loading=definitions(generated['WorldModelLoading'][0])
    def body(nodes,name): return function(nodes,name).child_by_field_name('body').named_children
    process=body(objects,'OnProcess')
    exit_frame=body(objects,'OnExitFrame')
    worker=body(loading,'LoadDeferredModels')
    selected=[b'void CWorld::Load() { void* parameter=this;',*(n.text for n in worker[:-1]),b'}',
              b'void CWorld::Publish() {',process[1].text,process[2].text,b'}',
              b'void CWorld::Unload() {',*(exit_frame[i].text for i in [0,1,4,5]),b'}']
    (output/'ownership.inc').write_bytes(b'\n'.join(selected))


if __name__=='__main__': main()
