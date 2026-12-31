from hashlib import sha256
from sandbox import ROOT, BUILD


# Definitions that Language.inc provides under their native names.
RANGES={'Contents/Configuration/ServiceConfiguration.cpp':[(43,43)],'Resource/Bitmap/TextureNames.cpp':[(15,30)]}


def main():
    chunks=[]
    for unit,pin,ranges in [
        ('Contents/Configuration/ServiceConfiguration.cpp','310c72927a90820a022cd688ed7892caabc46abba1ec926cf21910f31c302dda',
         [(43,43),(328,330),(338,343),(420,425)]),
        ('Client/Input/Language.cpp','494f30d5d937fa0623d7f733dabf6cbf5c20677001d329a30380154460189ab9',
         [(29,111),(149,154),(184,289),(323,412),(505,507),(511,512),(516,517),(521,522),(526,527),(531,536),(555,556),(563,563),(582,582),(604,604),(608,608)]),
        ('Client/Input/LanguageTC.cpp','4767bb2224b0aef8e9b62aa5748661a6d64b4782c95129d3261a1d6f5a39e988',
         [(49,50),(71,73),(98,100),(114,116),(126,127),(137,143)]),
        ('Resource/Bitmap/TextureNames.cpp','a45e63822a0eed29c8d96c8287666554c96587744c1836eb2f632a370def34f0',[(15,30)])]:
        source='upstream/rodecomp/Source/'+unit
        data=(ROOT/source).read_bytes()
        if sha256(data).hexdigest()!=pin: raise ValueError(f'Review native language boundaries: {source}')
        lines=data.splitlines(keepends=True)
        if unit.endswith('ServiceConfiguration.cpp'):
            # Only the Korean profile has a full legacy input codec. Set the
            # page before constructing the native charset that snapshots it.
            lines[327]=b'''bool initializeServerLanguage() {
  if (g_serviceType!=ServiceKorea) return false;
  g_textCodePage=949;
'''
            lines[424]=b'  return true;\n}\n'
        elif unit.endswith('Language.cpp'):
            # The DOM owns IME composition. Cancel before clearing native state.
            lines[29:34]=[b'  cancelEditorComposition();\n']+[b'\n']*4
            lines[282]=b'  const char bytes[5]={char(value),char(value>>8),char(value>>16),char(value>>24),0};\n'
            # The editor delivers Unicode commits, not a Windows keyboard layout.
            # The only admitted server profile uses Korean and the default prefix.
            lines[533]=b'      language(0x0412), underlineStart(0),\n'
            lines[535]=b'  this->codePage = g_textCodePage;\n'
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
    if sha256(data).hexdigest()!='2b781d444e4c6566d90a8e753c133602f86f233da2ca327a1ac06af9e947ad93':
        raise ValueError(f'Review native key dispatch: {source}')
    lines=data.splitlines(keepends=True)
    output=[b'LRESULT dispatchKey(UINT message, WPARAM wParam, LPARAM lParam) {\n  switch (message) {\n']
    for first,last in ((177,203),(235,248)):
        output.append(f'#line {first} "{source}"\n'.encode())
        output.extend(lines[first-1:last])
    (BUILD/'modes/Keys.inc').write_bytes(b''.join(output)+b'  }\n  return 0;\n}\n')


if __name__=='__main__': main()
