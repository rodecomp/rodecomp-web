from hashlib import sha256
from sandbox import ROOT, BUILD


# Definitions that Language.inc provides under their native names.
RANGES={'Contents/Configuration/ServiceConfiguration.cpp':[(26,26)],'Resource/Bitmap/TextureNames.cpp':[(11,26)]}


def main():
    chunks=[]
    for unit,pin,ranges in [
        ('Contents/Configuration/ServiceConfiguration.cpp','7ace0e92523942c1e61d6629a8f7dc3b987de1dd6c26a395f2777281c177b550',
         [(26,26),(311,408)]),
        ('Client/Input/Language.cpp','0d43c3a4b7b1777657a156c66fdf8ea8d706eaaed76d5f684696754de5a26408',
         [(17,99),(137,142),(172,277),(311,400),(493,495),(499,500),(504,505),(509,510),(514,515),(519,551),(555,556),(565,566),(570,570),(592,592),(596,596)]),
        ('Client/Input/LanguageTC.cpp','0adbb4cbec3c3f4e0e02b9696a3e8e19d065412117952ccf6a9de23962cd7850',
         [(4,None)]),
        # The font and alphabet of each service, and texts that change their alphabet. mode_text.cpp draws the parts.
        ('Render/Text/TextContext.cpp','a5383174e4e67db04a7be9f42c5a3a40bee66e748c4fd6f296103e590c3a1ef1',
         [(8,33),(55,117),(139,170),(260,317)]),
        ('Resource/Bitmap/TextureNames.cpp','70b8067aaeccfff1078959d8174a26912203e9d0103c574c45a2cb050f0c59ea',[(11,26)])]:
        source='upstream/rodecomp/Source/'+unit
        data=(ROOT/source).read_bytes()
        if sha256(data).hexdigest()!=pin: raise ValueError(f'Review native language boundaries: {source}')
        lines=data.splitlines(keepends=True)
        if unit.endswith('ServiceConfiguration.cpp'):
            lines[310]=b'bool initializeServerLanguage() {\n'
            # Page 1145 is EBCDIC, but the client draws Chile's texts as Western ones.
            lines[380]=lines[380].replace(b'1145',b'1252')
            # An unknown service gets the English profile, as after the desktop client's message.
            lines[389]=b'\n'
            # The objects above copied the page before it was chosen. Windows tells them again later.
            lines[407]=b'  g_serverLanguage->codePage=g_serverLanguage->CodePage(g_textCodePage);\n  return true;\n}\n'
        elif unit.endswith('Language.cpp'):
            # The DOM owns IME composition. Cancel before clearing native state.
            lines[17:22]=[b'  cancelEditorComposition();\n']+[b'\n']*4
            lines[270]=b'  const char bytes[5]={char(value),char(value>>8),char(value>>16),char(value>>24),0};\n'
            # The editor delivers Unicode commits, not a Windows keyboard layout.
            lines[521]=b'      language(g_serviceType==ServiceKorea ? 0x0412 : 0x0409), underlineStart(0),\n'
            # The dictionary only breaks Thai lines between words. Here they break between letters.
            lines[564]=lines[564].replace(b'g_lexiconBoundary.InitializeLexicon()',b'false')
        elif unit.endswith('LanguageTC.cpp'):
            lines[111]=lines[111].replace(b'current, int)',b'current, int remaining)')
            lines[112]=b'  if (remaining<=1) return current+int(remaining>0);\n'+lines[112]
        elif unit.endswith('TextContext.cpp'):
            # The desktop client reads zeros behind the table, which is the Western alphabet.
            lines[113]=lines[113].replace(b': charsets[family]',b': family >= 20 ? 0 : charsets[family]')
        else:
            lines[15]=b'    if (this->servicePrefix.size()+std::strlen(name)>=sizeof(path)) return name;\n'+lines[15]
        for first,last in ranges:
            chunks.append(f'#line {first} "{source}"\n'.encode())
            chunks.extend(lines[first-1:last])
    (BUILD/'modes/Language.inc').write_bytes(b''.join(chunks))
    keys()


def keys():
    """Select the key and character cases of the native window procedure."""
    source='upstream/rodecomp/Source/Client/Application/ApplicationWindow.cpp'
    data=(ROOT/source).read_bytes()
    if sha256(data).hexdigest()!='44c74b4bcbd2abc009b54bc74cb041e1d29816efb4ecb8578edc833a2bec3ad5':
        raise ValueError(f'Review native key dispatch: {source}')
    lines=data.splitlines(keepends=True)
    output=[b'LRESULT dispatchKey(UINT message, WPARAM wParam, LPARAM lParam) {\n  switch (message) {\n']
    for first,last in ((170,196),(228,241)):
        output.append(f'#line {first} "{source}"\n'.encode())
        output.extend(lines[first-1:last])
    (BUILD/'modes/Keys.inc').write_bytes(b''.join(output)+b'  }\n  return 0;\n}\n')


if __name__=='__main__': main()
