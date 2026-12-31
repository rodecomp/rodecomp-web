"""Write build/modes/licenses.txt, the notices of the libraries inside the files players download.

BasicExcel is not listed because the client does not link it; build() fails if that changes.
"""
import subprocess

from sandbox import BUILD, IMAGE, ROOT

THIRD='upstream/rodecomp/ThirdParty'
# Library: its notice, and whether that is only the first comment of the file.
LIBRARIES={'Lua':(f'{THIRD}/lua/COPYRIGHT',False),'zlib':(f'{THIRD}/zlib/LICENSE',False),'libpng':(f'{THIRD}/libpng/LICENSE',False),
           'LZ4':(f'{THIRD}/lz4/lz4.h',True),'xxHash':(f'{THIRD}/xxhash/LICENSE',False),'jsoncpp':(f'{THIRD}/jsoncpp/LICENSE',False),
           'jsoncons':(f'{THIRD}/jsoncons/LICENSE',False),'fmt':(f'{THIRD}/fmt/include/fmt/format.h',True),
           'granny-ro-js and blendergranny':('platform/granny/LICENSE.txt',False),'ReShade':('upstream/reshade/LICENSE.md',False),
           'RmlUi':('upstream/rodecomp-plugins/ThirdParty/rmlui/LICENSE.txt',False),
           'robin_hood and itlib, in RmlUi':('upstream/rodecomp-plugins/ThirdParty/rmlui/Include/RmlUi/Core/Containers/LICENSE.txt',False),
           'Lucide icons':('upstream/rodecomp-plugins/Plugins/Interface/CustomUI/icons/LICENSE.txt',False)}
# The compiler's own libraries, inside its image.
TOOLCHAIN={'Emscripten':'LICENSE','musl':'system/lib/libc/musl/COPYRIGHT','libc++':'system/lib/libcxx/LICENSE.TXT',
           'libc++abi':'system/lib/libcxxabi/LICENSE.TXT','compiler-rt':'system/lib/compiler-rt/LICENSE.TXT'}


def build():
    if 'BasicExcel' in (BUILD/'modes/link-map.txt').read_text(encoding='utf-8',errors='replace'):
        raise RuntimeError('BasicExcel is linked, and its licence is not known')
    texts={}
    for name,(path,comment) in LIBRARIES.items():
        text=(ROOT/path).read_text(encoding='utf-8')
        texts[name]=text[text.index('/*')+2:text.index('*/')] if comment else text
    for name,path in TOOLCHAIN.items():
        texts[name]=subprocess.run(['docker','run','--rm','--network=none',IMAGE,'cat',f'/emsdk/upstream/emscripten/{path}'],
                                   check=True,capture_output=True).stdout.decode('utf-8')
    line='='*78
    body='\n'.join(f'{line}\n{name}\n{line}\n\n{text.strip()}\n' for name,text in texts.items())
    (BUILD/'modes/licenses.txt').write_text('This web client contains the libraries below. Their notices follow.\n\n'+body,encoding='utf-8',newline='\n')


if __name__=='__main__': build()
