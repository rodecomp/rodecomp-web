from hashlib import sha256
from sandbox import ROOT, BUILD


def generate():
    root=ROOT/'upstream/rodecomp/Source/Client'
    data=(root/'Input/Mouse.cpp').read_bytes()
    storage=(root/'Mode/ModeCursorDrawing.cpp').read_bytes()
    marker=b'// GLOBAL: gl_24570\nCMouse g_mouse;'
    if sha256(data).hexdigest()!='0c6f889c6ca83acebfc9d66cbd75ea377a1d1506bae869bfd1f027bf0aec0f5c' or storage.count(marker)!=1:
        raise ValueError('Review native mouse transitions and storage')
    out=BUILD/'mouse'
    out.mkdir(exist_ok=True,parents=True)
    (out/'Mouse.inc').write_bytes(storage[storage.index(b'// OFFSET:'):]+b''.join(data.splitlines(keepends=True)[6:56]))


if __name__=='__main__': generate()
