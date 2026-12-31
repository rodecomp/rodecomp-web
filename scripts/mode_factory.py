"""Keep every native factory case and close path in the strict client link."""
from hashlib import sha256
from sandbox import ROOT, BUILD


UNIT='UI/Window/UIWindowMgr.cpp'
RANGES={UNIT:[(1,292),(2818,4305),(5093,8069)]}


def main():
    path='upstream/rodecomp/Source/'+UNIT
    data=(ROOT/path).read_bytes()
    if sha256(data).hexdigest()!='a193643389fe40721e2d05a31b21cd3320b302ee4cc6de7c798e3fa047594f38':
        raise ValueError('Review native window factory and retirement paths')
    lines=data.splitlines(keepends=True)
    chunks=[b'#include "mode_platform.h"\n']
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
