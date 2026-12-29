"""Compile the local viewer and serve only its self-contained public directory."""
import argparse
from functools import partial
import hashlib
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from sandbox import ROOT, BUILD, run, snapshot
from smoke import Handler

PUBLIC = BUILD / 'viewer'
GRAPHICS = 'upstream/rodecomp-plugins/Plugins/Graphics'


def bundle(fixture='probe-v1'):
    destination = PUBLIC if fixture=='probe-v1' else BUILD/'rotation-viewer'
    before = snapshot()
    import session_headers
    session_headers.generate_text(BUILD/'viewer-text')
    import mode_mouse
    mode_mouse.generate()
    import projection
    projection.generate()
    subprocess.run([sys.executable,'compat/src/generate_cp949.py'],cwd=ROOT,check=True)
    for module in ('codec','ground','world'):
        subprocess.run([sys.executable, f'platform/{module}/generate.py'], cwd=ROOT, check=True)
    subprocess.run([sys.executable,'renderer/CoreBridge/generate.py'],cwd=ROOT,check=True)
    manifest = json.loads((BUILD / 'fixtures'/fixture/'manifest.json').read_text())
    if manifest['id']!=fixture: raise ValueError('Fixture identity mismatch')
    with tempfile.TemporaryDirectory(dir=BUILD) as temp:
        out = Path(temp) / 'public'
        out.mkdir()
        run('em++','-std=c++20','-O2','-fexceptions','-fdeclspec','-msimd128','-msse2',
            '-I.','-Ibuild/corebridge','-Ibuild/codec','-Irenderer','-Irenderer/RendererWebGL/include','-Icompat/include',
            'build/corebridge/RenderDevice.cpp',
            '-I'+GRAPHICS,'-I'+GRAPHICS+'/RendererCore','-Ibuild/viewer-text','-Iupstream/rodecomp/Source',
            '-Ibuild/projection','web/scene.cpp','platform/ground/Ground.cpp','platform/world/World.cpp',
            'compat/angles/ClientAngles.cpp',
            '-Ibuild/mouse','platform/mode_mouse.cpp','compat/src/simulation_clock.cpp','web/mouse.cpp',
            'platform/mode_text.cpp',
            '-Iplatform','-Ibuild/platform','platform/mode_files.cpp','platform/mode_codepage.cpp','compat/src/path_encoding.cpp',
            'web/runtime.cpp','web/ready_files.cpp','platform/mode_file.cpp','platform/codec/Decode.cpp','renderer/RendererWebGL/WebGLDevice.cpp',
            '--no-entry','-sENVIRONMENT=worker','-sMODULARIZE=1','-sEXPORT_ES6=1','-sALLOW_MEMORY_GROWTH=1',
            '-sMIN_WEBGL_VERSION=2','-sMAX_WEBGL_VERSION=2','-sEXPORTED_RUNTIME_METHODS=HEAPU8,FS','-sCASE_INSENSITIVE_FS=1',
            '-sEXPORTED_FUNCTIONS=_web_init,_web_resize,_web_enqueue_event,_web_step,_web_load_ready,_web_shutdown,_web_textures,_web_texture_bytes,_web_capture,_malloc,_free',
            '-o',(out/'runtime.js').relative_to(ROOT).as_posix())
        for name in ('index.html','shell.js','viewer.js'):
            shutil.copyfile(ROOT/'web'/name,out/name)
        for path in ('content/store.js','content/pack.js','text/text.js','input/input.js','input/settings.js','input/window-settings.js','media/media.js'):
            shutil.copyfile(ROOT/'platform'/path,out/Path(path).name)
        identity = hashlib.sha256()
        for path in sorted(out.iterdir()):
            identity.update(path.read_bytes())
        identity.update(json.dumps(manifest,sort_keys=True).encode())
        pins = {k:v['commit'] for k,v in before.items() if 'commit' in v}
        info = dict(version=1, build=identity.hexdigest()[:16], content=manifest['id'], digests=manifest['sha256'], pins=pins)
        (out/'version.js').write_text('export const {version,build,content,digests,pins} = '+json.dumps(info)+';\n')
        if snapshot()!=before:
            raise RuntimeError('Source drift during viewer generation')
        old=Path(temp)/'old'
        if destination.exists():
            destination.rename(old)
        try:
            out.rename(destination)
        except OSError:
            if old.exists(): old.rename(destination)
            raise
        print(info['build'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--serve', action='store_true')
    parser.add_argument('--fixture', choices=['probe-v1','rotation-v1'],default='probe-v1')
    args = parser.parse_args()
    if args.serve:
        directory,port=(PUBLIC,8765) if args.fixture=='probe-v1' else (BUILD/'rotation-viewer',8766)
        with ThreadingHTTPServer(('127.0.0.1',port),partial(Handler,directory=directory)) as server:
            print(f'http://127.0.0.1:{port}/',flush=True)
            server.serve_forever()
    else:
        bundle(args.fixture)
