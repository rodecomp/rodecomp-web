"""Compile the key virtual function and its peers, preserving original dispatch."""
from hashlib import sha256
from sandbox import ROOT, BUILD
from session_headers import native_includes


UNIT='Client/Mode/GameMode.cpp'
# Keep the original declarations and all virtual bodies except Run, which
# already has one bounded definition in client_modes.cpp.
RANGES={UNIT:[(1,1199),(1262,1278),(1321,1349),(1379,1381),(1423,1430),(1489,1501),(1530,1592),
              (1596,1650),(1661,1731),(1734,5652),(5679,5710),(5726,5763),(5810,5831),(5843,5849),
              (5908,5922),(5963,6019),(6031,6180),(6286,6536),(6641,6958),(7305,7401),(7460,7497),
              (7956,7960),(7978,7978),(7982,8020),(8038,8561),(8600,8602),(8616,8774),(8805,8860),
              (8883,8932),(9343,9383),(9416,9515),(9617,9754)]}


def main():
    path='upstream/rodecomp/Source/'+UNIT
    data=(ROOT/path).read_bytes()
    if sha256(data).hexdigest()!='e2c243aa38e991dcac1ee1329644a868ba377b48a9773c9667273a85fec0604d':
        raise ValueError('Review CGameMode virtual definitions and packet types')
    lines=data.splitlines(keepends=True)
    target=BUILD/'modes/GameVirtual.inc'
    chunks=[native_includes(UNIT)]
    for first,last in RANGES[UNIT]:
        chunks.append(f'#line {first} "{path}"\n'.encode())
        for number,line in enumerate(lines[first-1:last],first):
            if 2505<=number<=2512:
                line=b'      if (copyGameCode(code.c_str())) {\n' if number==2505 else b'\n'
            if 7983<=number<=8002:
                line=b'  const int position=loadNamePosition(g_session.m_serverName.c_str());\n' if number==7983 else b'\n'
                if number==7984:
                    line=b'  if (position>=0) g_serviceOptions.Set(TT_NAME_ABOVE_HEAD_ON_OFF,position==1);\n'
            if 8008<=number<=8019:
                line=b'  saveNamePosition(g_session.m_serverName.c_str(),g_serviceOptions.Get(TT_NAME_ABOVE_HEAD_ON_OFF)!=0);\n' if number==8008 else b'\n'
            if number==3117:
                line=b'      std::snprintf(filtered,sizeof(filtered),"%s",g_windowMgr.ChatInputText());\n'
            if number==3661:
                line=b"    if (std::strchr(name, '#')) {\n"
            if 8883<=number<=8932 and not line.isascii():
                line=b''.join(bytes([b]) if b<128 else b'\\%03o'%b for b in line.decode().encode('cp949'))
            if 8271<=number<=8555:
                for key,code in ((b'SHIFT',16),(b'CONTROL',17),(b'MENU',18)):
                    line=line.replace(b'HIBYTE(GetAsyncKeyState(VK_'+key+b'))',f'workerModifier({code})'.encode())
            if number==9662:
                line=b'  g_pickModifierKey=workerModifier(16) ? 128 : 0;\n'
            if number==8178:
                # The desktop call only overwrites Winsock's thread-local string;
                # its return is unused and the browser has no Winsock buffer.
                line=b'\n'
            if number==5247:
                line=b'    if (!getcwd(directory,sizeof(directory))) throw std::runtime_error("Missing replay directory");\n'
            if b'&(std::string&)std::string("")' in line:
                line=b'    std::string replacement; '+line.replace(b'&(std::string&)std::string("")',b'&replacement')
            if line.strip() in (b'#include <mbstring.h>',b'#include <direct.h>',b'#include <io.h>',b'#include "Client/Browser/WebBrowser.h"'):
                line=b'\n'
            chunks.append(line)
    target.write_bytes(b''.join(chunks))
    path='upstream/rodecomp/Source/UI/Text/UIBalloonText.cpp'
    data=(ROOT/path).read_bytes()
    if sha256(data).hexdigest()!='822b9aff2066f095f89504f6be3dbf2991f3384ded2928ec2e0d957c969bd687':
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
