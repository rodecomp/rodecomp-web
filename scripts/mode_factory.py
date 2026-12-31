"""Keep every native factory case and close path in the strict client link."""
from hashlib import sha256
from sandbox import ROOT, BUILD
from session_headers import native_includes


UNIT='UI/Window/UIWindowMgr.cpp'
RANGES={UNIT:[(1,234),(2762,4249),(5037,8013)]}


def main():
    path='upstream/rodecomp/Source/'+UNIT
    data=(ROOT/path).read_bytes()
    if sha256(data).hexdigest()!='b9cd1dc552cba9d9fbcdc201e4a8774051cb0917ae1a27737375aee1025c78f5':
        raise ValueError('Review native window factory and retirement paths')
    lines=data.splitlines(keepends=True)
    chunks=[b'#include "mode_platform.h"\n',native_includes(UNIT)]
    for first,last in RANGES[UNIT]:
        chunks.append(f'#line {first} "{path}"\n'.encode())
        for line in lines[first-1:last]:
            if line.strip() in (b'#include "Client/Browser/WebBrowser.h"',b'#include "Render/DeviceContext/DCSurface.h"'):
                line=b'\n'
            if not line.isascii():
                line=b''.join(bytes([b]) if b<128 else b'\\%03o'%b for b in line.decode().encode('cp949'))
            chunks.append(line)
    (BUILD/'modes/mbstring.h').write_bytes(b'#include "mode_multibyte.h"\n')
    (BUILD/'modes/WindowFactory.cpp').write_bytes(b''.join(chunks))


if __name__=='__main__': main()
