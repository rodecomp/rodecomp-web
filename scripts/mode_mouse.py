from hashlib import sha256
from sandbox import ROOT, BUILD


def generate():
    root=ROOT/'upstream/rodecomp/Source/Client'
    data=(root/'Input/Mouse.cpp').read_bytes()
    storage=(root/'Mode/ModeCursorDrawing.cpp').read_bytes()
    marker=b'// GLOBAL: gl_24570\nCMouse g_mouse;'
    if sha256(data).hexdigest()!='44931aa57bc52212882a2a95b2c3defaea4484ab873ebef5333309bf0557150b' or storage.count(marker)!=1:
        raise ValueError('Review native mouse transitions and storage')
    out=BUILD/'mouse'
    out.mkdir(exist_ok=True,parents=True)
    (out/'Mouse.inc').write_bytes(storage[storage.index(b'// OFFSET:'):]+b''.join(data.splitlines(keepends=True)[6:56]))


if __name__=='__main__': generate()
