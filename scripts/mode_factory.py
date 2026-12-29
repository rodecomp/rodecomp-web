"""Keep every native factory case and close path in the strict client link."""
from hashlib import sha256
from sandbox import ROOT, BUILD


UNIT='UI/Window/UIWindowMgr.cpp'
RANGES={UNIT:[(1,289),(297,301),(2756,4235),(4811,7766)]}


def main():
    path='upstream/rodecomp/Source/'+UNIT
    data=(ROOT/path).read_bytes()
    if sha256(data).hexdigest()!='011c33b1cb3e56ba1b2b6125c4b4a839bcfa00d982caecf55b606410c74b8081':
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
