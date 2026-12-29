from hashlib import sha256
from sandbox import ROOT, BUILD


# Definitions that Language.inc provides under their native names.
RANGES={'Contents/Configuration/ServiceConfiguration.cpp':[(42,42)],'Resource/Bitmap/TextureNames.cpp':[(15,30)]}


def main():
    chunks=[]
    for unit,pin,ranges in [
        ('Contents/Configuration/ServiceConfiguration.cpp','1df0364afabc6cb77593dde068e14ec003654ca980c407d61da33f9e0490315a',
         [(42,42),(321,323),(331,336),(413,418)]),
        ('Client/Input/Language.cpp','34df35da9eba3fa9b5d4731eb34243840f920c2463202c201b905ae72c2879d1',
         [(31,106),(169,274),(308,399),(407,411),(413,417),(419,422),(429,432),(434,446),(450,455),(474,475),(482,482),(499,499)]),
        ('Client/Input/LanguageTC.cpp','321a2be8840793e6331794e0ed04cacab597bbbb6738335703b277f3bcc1df1c',
         [(49,50),(71,73),(98,100),(114,116),(126,127),(137,143)]),
        ('Resource/Bitmap/TextureNames.cpp','ed67ea6dfe56e823dad3c5da86b928110c9a2093fc04d23f3ae02af6867cd3e2',[(15,30)])]:
        source='upstream/rodecomp/Source/'+unit
        data=(ROOT/source).read_bytes()
        if sha256(data).hexdigest()!=pin: raise ValueError(f'Review native language boundaries: {source}')
        lines=data.splitlines(keepends=True)
        if unit.endswith('ServiceConfiguration.cpp'):
            # Only the Korean profile has a full legacy input codec. Set the
            # page before constructing the native charset that snapshots it.
            lines[320]=b'''bool initializeServerLanguage() {
  if (g_serviceType!=ServiceKorea) return false;
  g_textCodePage=949;
'''
            lines[417]=b'  return true;\n}\n'
        elif unit.endswith('Language.cpp'):
            # The DOM owns IME composition. Cancel before clearing native state.
            lines[31:36]=[b'  cancelEditorComposition();\n']+[b'\n']*4
            lines[267]=b'  const char bytes[5]={char(value),char(value>>8),char(value>>16),char(value>>24),0};\n'
            for number in (327,338):
                lines[number-1]=b'      if (!copySelection(*this)) break;\n'
            # The editor delivers Unicode commits, not a Windows keyboard layout.
            # The only admitted server profile uses Korean and the default prefix.
            lines[452]=b'      language(0x0412), underlineStart(0),\n'
            lines[454]=b'  this->codePage = g_textCodePage;\n'
        elif unit.endswith('LanguageTC.cpp'):
            lines[113]=lines[113].replace(b'current, int)',b'current, int remaining)')
            lines[114]=b'  if (remaining<=1) return current+int(remaining>0);\n'+lines[114]
        else:
            lines[19]=b'    if (this->servicePrefix.size()+std::strlen(name)>=sizeof(path)) return name;\n'+lines[19]
        for first,last in ranges:
            chunks.append(f'#line {first} "{source}"\n'.encode())
            chunks.extend(lines[first-1:last])
    (BUILD/'modes/Language.inc').write_bytes(b''.join(chunks))
    keys()


def keys():
    """Select the key and character cases of the native window procedure."""
    source='upstream/rodecomp/Source/Client/Application/ApplicationWindow.cpp'
    data=(ROOT/source).read_bytes()
    if sha256(data).hexdigest()!='51ae0ecd40596e68bb460e7d1aea2290be4034e515b1edd36b3e7d3c17990250':
        raise ValueError(f'Review native key dispatch: {source}')
    lines=data.splitlines(keepends=True)
    output=[b'LRESULT dispatchKey(UINT message, WPARAM wParam, LPARAM lParam) {\n  switch (message) {\n']
    for first,last in ((180,206),(238,251)):
        output.append(f'#line {first} "{source}"\n'.encode())
        output.extend(lines[first-1:last])
    (BUILD/'modes/Keys.inc').write_bytes(b''.join(output)+b'  }\n  return 0;\n}\n')


if __name__=='__main__': main()
