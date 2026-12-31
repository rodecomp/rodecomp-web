from hashlib import sha256
from sandbox import ROOT, BUILD


# Line ranges of the functions that ResourcePixels.inc provides.
RANGES={'Resource/ResourceMgr.cpp':[(20,589)],'Resource/Bitmap/BitmapImage.cpp':[(1,91)],'Resource/Sprites/ImfLayerIndex.cpp':[(63,10000)]}


def generate():
    root=ROOT/'upstream/rodecomp/Source/Resource'
    out=BUILD/'modes'
    out.mkdir(parents=True,exist_ok=True)
    source=(root/'ResourceMgr.cpp').read_bytes()
    if sha256(source).hexdigest()!='20f7c4cebdd4e53c194aae6d1963f0ce83a3f05f2fdc613f44bc677c4fa2d8fa':
        raise ValueError('Review native resource ownership and key bounds')
    lines=source.splitlines(keepends=True)
    # The registry owns its lock, which the native destructor leaves behind.
    lines[34]=b'    DeleteCriticalSection(&this->m_lock);\n  }\n'
    # libc++ supplies the tree destructor.
    lines[68:74]=[b'\n']*6
    # Native diagnostic is discarded, and the extension is not length-limited.
    lines[196]=b'    std::snprintf(text,sizeof(text),"Unknown extension: %s",extension);\n'
    lines[206]=b'  if (!name || std::strlen(name)>=sizeof(myGPack::PakName::m_name)) return nullptr;\n'+lines[206]
    for number in [223,250,303]:
        fail=b'false' if number==223 else b'nullptr'
        lines[number-1]=b'  if (StringFormat(normalized,sizeof(normalized),_TRUNCATE,"%s",name)<0) return '+fail+b';\n'
    for number in [231,258,311]:
        if b'AddResourcePrefix' not in lines[number-1]: raise ValueError('Missing resolved path')
        fail=b'false' if number==231 else b'nullptr'
        lines[number-1]+=b'  if (resolved.size()>=sizeof(myGPack::PakName::m_name)) return '+fail+b';\n'
    # The browser clock starts at zero; compare elapsed ticks across wrap.
    lines[501]=b'  const unsigned now=timeGetTime();\n'
    # The navigation windows below the manager are compiled with the other window units.
    data=b''.join(lines[:589]).replace(b'resource->lastUse >= threshold',b'now-resource->lastUse <= g_resourceReuseDelay')
    (out/'ResourceMgr.inc').write_bytes(data)
    bitmap=(root/'Bitmap/BitmapImage.cpp').read_bytes()
    imf=(root/'Sprites/ImfLayerIndex.cpp').read_bytes()
    if sha256(bitmap).hexdigest()!='49ae5e03b220daaf32b48f23ba183c8e72e755773901106355711dfce8d74477' or \
       sha256(imf).hexdigest()!='4bf5d3a57ee560bbfd4ab0f5c41656b81b6ae09e3de5ac9d11205105b537e360':
        raise ValueError('Review native bitmap dimensions and IMF frame indexing')
    lines=bitmap.splitlines(keepends=True)
    lines[35]=b'''  if (image.width<=0 || image.height<=0 || std::uint64_t(image.width)*image.height>16777216) return false;
'''+lines[35]
    lines[76]=lines[76].replace(b'if (',b'if (!image.pixels || ')
    frames=imf.splitlines(keepends=True)
    point=b''.join(frames[62:]).replace(b'm_imfData[layer][action]',b'm_imfData.at(layer).at(action)').replace(b'[motion]',b'.at(motion)')
    (out/'ResourcePixels.inc').write_bytes(b''.join(lines[:91])+frames[0]+point)


if __name__=='__main__': generate()
