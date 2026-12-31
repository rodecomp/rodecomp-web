"""Compile the key virtual function and its peers, preserving original dispatch."""
from hashlib import sha256
from sandbox import ROOT, BUILD
from session_headers import native_includes


UNIT='Client/Mode/GameMode.cpp'
# Keep the original declarations and all virtual bodies except Run, which
# already has one bounded definition in client_modes.cpp.
RANGES={UNIT:[(1,1242),(1305,1321),(1364,1392),(1422,1424),(1466,1473),(1532,1544),(1573,1635),
              (1639,1693),(1704,1774),(1777,5695),(5727,5758),(5774,5811),(5858,5879),(5891,5897),
              (5956,5970),(6011,6067),(6079,6228),(6334,6591),(6696,7017),(7364,7460),(7519,7556),
              (8015,8023),(8045,8045),(8049,8087),(8105,8628),(8667,8669),(8683,8841),(8872,8927),
              (8950,8999),(9414,9460),(9493,9592),(9694,9831)]}


def main():
    path='upstream/rodecomp/Source/'+UNIT
    data=(ROOT/path).read_bytes()
    if sha256(data).hexdigest()!='4fff9638c70f8617030eb3b6e2d603a7cc7372421bc116393923bfaf7d371171':
        raise ValueError('Review CGameMode virtual definitions and packet types')
    lines=data.splitlines(keepends=True)
    target=BUILD/'modes/GameVirtual.inc'
    chunks=[]
    for first,last in RANGES[UNIT]:
        chunks.append(f'#line {first} "{path}"\n'.encode())
        for number,line in enumerate(lines[first-1:last],first):
            if 2548<=number<=2555:
                line=b'      if (copyGameCode(code.c_str())) {\n' if number==2548 else b'\n'
            if 8050<=number<=8069:
                line=b'  const int position=loadNamePosition(g_session.m_serverName.c_str());\n' if number==8050 else b'\n'
                if number==8051:
                    line=b'  if (position>=0) g_serviceOptions.Set(TT_NAME_ABOVE_HEAD_ON_OFF,position==1);\n'
            if 8075<=number<=8086:
                line=b'  saveNamePosition(g_session.m_serverName.c_str(),g_serviceOptions.Get(TT_NAME_ABOVE_HEAD_ON_OFF)!=0);\n' if number==8075 else b'\n'
            if number==3160:
                line=b'      std::snprintf(filtered,sizeof(filtered),"%s",g_windowMgr.ChatInputText());\n'
            if number==3704:
                line=b"    if (std::strchr(name, '#')) {\n"
            if 8950<=number<=8999 and not line.isascii():
                line=b''.join(bytes([b]) if b<128 else b'\\%03o'%b for b in line.decode().encode('cp949'))
            if 8338<=number<=8622:
                for key,code in ((b'SHIFT',16),(b'CONTROL',17),(b'MENU',18)):
                    line=line.replace(b'HIBYTE(GetAsyncKeyState(VK_'+key+b'))',f'workerModifier({code})'.encode())
            if number==9739:
                line=b'  g_pickModifierKey=workerModifier(16) ? 128 : 0;\n'
            if number==8245:
                # The desktop call only overwrites Winsock's thread-local string;
                # its return is unused and the browser has no Winsock buffer.
                line=b'\n'
            if number==5290:
                line=b'    if (!getcwd(directory,sizeof(directory))) throw std::runtime_error("Missing replay directory");\n'
            if b'&(std::string&)std::string("")' in line:
                line=b'    std::string replacement; '+line.replace(b'&(std::string&)std::string("")',b'&replacement')
            if line.strip() in (b'#include <mbstring.h>',b'#include <direct.h>',b'#include <io.h>',b'#include "Client/Browser/WebBrowser.h"'):
                line=b'\n'
            chunks.append(line)
    target.write_bytes(b''.join(chunks))
    path='upstream/rodecomp/Source/UI/Text/UIBalloonText.cpp'
    data=(ROOT/path).read_bytes()
    if sha256(data).hexdigest()!='9c88b7c614ece1dc1d85c50aa2be610e311b495617887b408c324a13e3b98818':
        raise ValueError('Review native actor name buffers and icon paths')
    for name in (b'name',b'info.displayName',b'info.clanName',b'info.partyName',b'info.title'):
        data=data.replace(b'&*('+name+b'.begin()+0)',name+b'.c_str()')
    for dest,field in [(b'position',b'clanName'),(b'party',b'partyName'),(b'guild',b'guildName')]:
        data=data.replace(b'strncpy_s('+dest+b', sizeof('+dest+b'), info.'+field+b'.c_str(), info.'+field+b'.size());',
                          b'copyBalloonName('+dest+b',info.'+field+b');')
    data=data.replace(b'std::sprintf(line,',b'sprintf_s(line, sizeof(line),')
    encoded=b''.join(bytes([b]) if b<128 else b'\\%03o'%b for b in data.decode().encode('cp949'))
    (BUILD/'modes/UIBalloonText.cpp').write_bytes(
        native_includes('UI/Text/UIBalloonText.cpp')+f'#line 1 "{path}"\n'.encode()+encoded)


if __name__=='__main__': main()
