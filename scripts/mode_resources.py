from hashlib import sha256
from sandbox import ROOT, BUILD


# Line ranges of the functions that ResourcePixels.inc provides.
RANGES={'Resource/ResourceMgr.cpp':[(13,582)],'Resource/Bitmap/BitmapImage.cpp':[(1,90)],'Resource/Sprites/ImfLayerIndex.cpp':[(63,10000)]}


def generate():
    root=ROOT/'upstream/rodecomp/Source/Resource'
    out=BUILD/'modes'
    out.mkdir(parents=True,exist_ok=True)
    source=(root/'ResourceMgr.cpp').read_bytes()
    if sha256(source).hexdigest()!='30e7abe11373e9e8f89127cf8e4a283400cb50e91411a585b3d0dbb0f32dec81':
        raise ValueError('Review native resource ownership and key bounds')
    lines=source.splitlines(keepends=True)
    # The registry owns its lock, which the native destructor leaves behind.
    lines[27]=b'    DeleteCriticalSection(&this->m_lock);\n  }\n'
    # libc++ supplies the tree destructor.
    lines[61:67]=[b'\n']*6
    # Native diagnostic is discarded, and the extension is not length-limited.
    lines[189]=b'    std::snprintf(text,sizeof(text),"Unknown extension: %s",extension);\n'
    lines[199]=b'  if (!name || std::strlen(name)>=sizeof(myGPack::PakName::m_name)) return nullptr;\n'+lines[199]
    for number in [216,243,296]:
        fail=b'false' if number==216 else b'nullptr'
        lines[number-1]=b'  if (StringFormat(normalized,sizeof(normalized),_TRUNCATE,"%s",name)<0) return '+fail+b';\n'
    for number in [224,251,304]:
        if b'AddResourcePrefix' not in lines[number-1]: raise ValueError('Missing resolved path')
        fail=b'false' if number==224 else b'nullptr'
        lines[number-1]+=b'  if (resolved.size()>=sizeof(myGPack::PakName::m_name)) return '+fail+b';\n'
    # The browser clock starts at zero; compare elapsed ticks across wrap.
    lines[494]=b'  const unsigned now=timeGetTime();\n'
    # The navigation windows below the manager are compiled with the other window units.
    data=b''.join(lines[:582]).replace(b'resource->lastUse >= threshold',b'now-resource->lastUse <= g_resourceReuseDelay')
    (out/'ResourceMgr.inc').write_bytes(data)
    bitmap=(root/'Bitmap/BitmapImage.cpp').read_bytes()
    imf=(root/'Sprites/ImfLayerIndex.cpp').read_bytes()
    if sha256(bitmap).hexdigest()!='f1b4bb6060bd4a1965265e228464ce0bf1901bb71d0a51884364308a3962cdf4' or \
       sha256(imf).hexdigest()!='c0bf0911b9f7d563637f3c374a91826f296e5d0b66c1d8701d7971d83b292fce':
        raise ValueError('Review native bitmap dimensions and IMF frame indexing')
    lines=bitmap.splitlines(keepends=True)
    lines[34]=b'''  if (image.width<=0 || image.height<=0 || std::uint64_t(image.width)*image.height>16777216) return false;
'''+lines[34]
    lines[75]=lines[75].replace(b'if (',b'if (!image.pixels || ')
    frames=imf.splitlines(keepends=True)
    point=b''.join(frames[62:]).replace(b'm_imfData[layer][action]',b'm_imfData.at(layer).at(action)').replace(b'[motion]',b'.at(motion)')
    (out/'ResourcePixels.inc').write_bytes(b''.join(lines[:91])+frames[0]+point)


if __name__=='__main__': generate()
