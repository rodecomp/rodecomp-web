"""Compile the key virtual function and its peers, preserving original dispatch."""
from hashlib import sha256
from sandbox import ROOT, BUILD


UNIT='Client/Mode/GameMode.cpp'
# Keep the original declarations and all virtual bodies except Run, which
# already has one bounded definition in client_modes.cpp.
RANGES={UNIT:[(1,1260),(1331,1347),(1377,1413),(1442,1444),(1487,1494),(1554,1572),
              (1601,1742),(1746,1748),(6042,6049),(1751,1754),
              (1765,1788),(1792,5650),(5682,5717),(5733,5765),(5769,5770),(5817,5838),(5850,5866),
              (5925,5939),(5966,5981),(5999,6038),(6053,6088),(6100,6249),(6349,6603),
              (6705,7061),(7338,7434),(7483,7537),(7983,7984),(7987,7987),(7991,7991),
              (8013,8013),(8016,8035),(8039,8269),(8273,8558),(8560,8821),
              (8903,8959),(8982,9045),(9411,9797)]}


def main():
    path='upstream/rodecomp/Source/'+UNIT
    data=(ROOT/path).read_bytes()
    if sha256(data).hexdigest()!='3e70ea6a57739c2d8e8a7df186a9bd18951fb4d1f9043f3973fc4714add037c3':
        raise ValueError('Review CGameMode virtual definitions and packet types')
    lines=data.splitlines(keepends=True)
    target=BUILD/'modes/GameVirtual.inc'
    chunks=[]
    for first,last in RANGES[UNIT]:
        chunks.append(f'#line {first} "{path}"\n'.encode())
        for number,line in enumerate(lines[first-1:last],first):
            if 2556<=number<=2563:
                line=b'      if (copyGameCode(code.c_str())) {\n' if number==2556 else b'\n'
            if 7510<=number<=7521:
                line=b'  saveNamePosition(g_session.m_serverName.c_str(),g_serviceOptions.Get(TT_NAME_ABOVE_HEAD_ON_OFF)!=0);\n' if number==7510 else b'\n'
            if number==3166:
                line=b'      std::snprintf(filtered,sizeof(filtered),"%s",g_windowMgr.ChatInputText());\n'
            if number==3693:
                line=b"    if (std::strchr(name, '#')) {\n"
            if 8017<=number<=8034:
                line=b'  const int position=loadNamePosition(g_session.m_serverName.c_str());\n' if number==8017 else b'\n'
                if number==8018:
                    line=b'  if (position>=0) g_serviceOptions.Set(TT_NAME_ABOVE_HEAD_ON_OFF,position==1);\n'
            if 8982<=number<=9045 and not line.isascii():
                line=b''.join(bytes([b]) if b<128 else b'\\%03o'%b for b in line.decode().encode('cp949'))
            if 8273<=number<=8558:
                for key,code in ((b'SHIFT',16),(b'CONTROL',17),(b'MENU',18)):
                    line=line.replace(b'HIBYTE(GetAsyncKeyState(VK_'+key+b'))',f'workerModifier({code})'.encode())
            if number==9672:
                line=b'  g_pickModifierKey=workerModifier(16) ? 128 : 0;\n'
            if number==8179:
                # The desktop call only overwrites Winsock's thread-local string;
                # its return is unused and the browser has no Winsock buffer.
                line=b'\n'
            if number==5256:
                line=b'    if (!getcwd(directory,sizeof(directory))) throw std::runtime_error("Missing replay directory");\n'
            if b'&(std::string&)std::string("")' in line:
                line=b'    std::string replacement; '+line.replace(b'&(std::string&)std::string("")',b'&replacement')
            if line.strip() in (b'#include <mbstring.h>',b'#include <direct.h>',b'#include <io.h>',b'#include "Client/Browser/WebBrowser.h"'):
                line=b'\n'
            chunks.append(line)
    target.write_bytes(b''.join(chunks))
    path='upstream/rodecomp/Source/UI/Text/UIBalloonText.cpp'
    data=(ROOT/path).read_bytes()
    if sha256(data).hexdigest()!='ac748dc3c632a117acd07d398d1d7db2897e66199f0c084f7412b8d543d7c720':
        raise ValueError('Review native actor name buffers and icon paths')
    for name in (b'name',b'info.displayName',b'info.clanName',b'info.partyName',b'info.title'):
        data=data.replace(b'&*('+name+b'.begin()+0)',name+b'.c_str()')
    for dest,field in [(b'position',b'clanName'),(b'party',b'partyName'),(b'guild',b'guildName')]:
        data=data.replace(b'strncpy_s('+dest+b', sizeof('+dest+b'), info.'+field+b'.c_str(), info.'+field+b'.size());',
                          b'copyBalloonName('+dest+b',info.'+field+b');')
    data=data.replace(b'std::sprintf(line,',b'sprintf_s(line, sizeof(line),')
    encoded=b''.join(bytes([b]) if b<128 else b'\\%03o'%b for b in data.decode().encode('cp949'))
    (BUILD/'modes/UIBalloonText.cpp').write_bytes(f'#line 1 "{path}"\n'.encode()+encoded)


if __name__=='__main__': main()
