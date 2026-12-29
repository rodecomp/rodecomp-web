from hashlib import sha256
from sandbox import ROOT, BUILD


# Line ranges of the functions that ResourcePixels.inc provides.
RANGES={'Resource/Bitmap/BitmapImage.cpp':[(1,95)],'Resource/Sprites/ImfLayerIndex.cpp':[(63,10000)]}


def generate():
    root=ROOT/'upstream/rodecomp/Source/Resource'
    out=BUILD/'modes'
    out.mkdir(parents=True,exist_ok=True)
    source=(root/'ResourceMgr.cpp').read_bytes()
    if sha256(source).hexdigest()!='7c83b267a9eb909f1aa5c30245b9adba51b02a108a1d9b640231ac21e14234d1':
        raise ValueError('Review native resource ownership and key bounds')
    lines=source.splitlines(keepends=True)
    # Native diagnostic is discarded, and the extension is not length-limited.
    lines[100]=b'    std::snprintf(text,sizeof(text),"Unknown extension: %s",extension);\n'
    lines[110]=b'  if (!name || std::strlen(name)>=sizeof(ResourceName::text)) return nullptr;\n'+lines[110]
    for number in [127,154,207]:
        fail=b'false' if number==127 else b'nullptr'
        lines[number-1]=b'  if (StringFormat(normalized,sizeof(normalized),_TRUNCATE,"%s",name)<0) return '+fail+b';\n'
    for number in [135,162,215]:
        if b'AddResourcePrefix' not in lines[number-1]: raise ValueError('Missing resolved path')
        fail=b'false' if number==135 else b'nullptr'
        lines[number-1]+=b'  if (resolved.size()>=sizeof(ResourceName::text)) return '+fail+b';\n'
    # The browser clock starts at zero; compare elapsed ticks across wrap.
    lines[337]=b'  const unsigned now=timeGetTime();\n'
    data=b''.join(lines).replace(b'resource->lastUse >= threshold',b'now-resource->lastUse <= g_resourceReuseDelay')
    (out/'ResourceMgr.inc').write_bytes(data)
    bitmap=(root/'Bitmap/BitmapImage.cpp').read_bytes()
    imf=(root/'Sprites/ImfLayerIndex.cpp').read_bytes()
    if sha256(bitmap).hexdigest()!='e24d136f4e02416704cd3ec54d195b41d1bb5e04dd1df8e1eb662dcbb0ae20ce' or \
       sha256(imf).hexdigest()!='20ea04e167de1fc34c15c1ce1d152c42e413ae2522101b986a6bb5120c610d6b':
        raise ValueError('Review native bitmap dimensions and IMF frame indexing')
    lines=bitmap.splitlines(keepends=True)
    lines[42]=b'''  if (image.width<=0 || image.height<=0 || std::uint64_t(image.width)*image.height>16777216) return false;
'''+lines[42]
    lines[81]=lines[81].replace(b'if (',b'if (!image.pixels || ')
    frames=imf.splitlines(keepends=True)
    point=b''.join(frames[62:]).replace(b'm_imfData[layer][action]',b'm_imfData.at(layer).at(action)').replace(b'[motion]',b'.at(motion)')
    (out/'ResourcePixels.inc').write_bytes(b''.join(lines[:95])+frames[0]+point)
    header=(root/'ResourceFailures.h').read_bytes()
    if sha256(header).hexdigest()!='c5fd81a9c449567ce384dfbd10d998d377d147bee70d99ed84b2e9fc8d68276b':
        raise ValueError('Review failure registry lock ownership')
    path=out/'Resource/ResourceFailures.h'
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(header.replace(b'~ResourceFailures() = default;',b'~ResourceFailures() { DeleteCriticalSection(&m_lock); }'))


if __name__=='__main__': generate()
