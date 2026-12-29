from hashlib import sha256
from sandbox import ROOT, BUILD


def generate():
    root=ROOT/'upstream/rodecomp/Source/Client'
    data=(root/'Input/Mouse.cpp').read_bytes()
    storage=(root/'Mode/ModeCursorDrawing.cpp').read_bytes()
    marker=b'// GLOBAL: gl_24570\nCMouse g_mouse;'
    if sha256(data).hexdigest()!='bfd0251b7d56fcaf0481b7930e6eeea2932288a9e4aeddd388e62a8f995d4e29' or storage.count(marker)!=1:
        raise ValueError('Review native mouse transitions and storage')
    out=BUILD/'mouse'
    out.mkdir(exist_ok=True,parents=True)
    (out/'Mouse.inc').write_bytes(marker+b'\n'+b''.join(data.splitlines(keepends=True)[6:60]))


if __name__=='__main__': generate()
