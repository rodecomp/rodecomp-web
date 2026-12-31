"""Extract unmodified login frame definitions from the pinned client."""
from hashlib import sha256

from audit import save
from sandbox import BUILD, ROOT, snapshot

# Whole-file pins protect the reviewed definition boundaries.
SOURCES = {
    'Render/Text/FontCache.cpp': ('0dd4148eae9d9c5c7f065ec1bb59227fbd3bf1dcbc7b19fece56b37cb44bd6bf', [(27,27),(263,272)]),
    'UI/Window/WindowOrdering.cpp': ('ea5f050d7b09ddd6b5ee1b6a027f3f214a237a6567e0f962b5781efabddb0ff6', [(59,196),(283,325)]),
    'UI/Window/WindowRetirement.cpp': ('70fea7c58a7df22f27f2f8ca259787c8d0c975e4d68dc173775d4e193890bb19', [(31,36)]),
    'UI/Window/WindowFrameUpdate.cpp': ('6aa48c65d805db6f27e792b19af379559faa1560951048dfe41645312f4e19d5', [(7,17)]),
    'UI/Window/WindowMouseHit.cpp': ('c7f2b619b8ce1c3dd67253cb42dc159f5f82a20892ee4df222082a6d03802106', [(1,3),(5,796)]),
    'UI/Window/FrameFocus.cpp': ('06db7e70a3f34b7c6c29e2c4906fa44ffba5f9cfa06d5788b14f3aeccd9ef4cc', [(67,69),(143,151),(155,201)]),
    'Client/Mode/ModeLifetime.cpp': ('258c988c81b7bbb7bdc5321c915f2974cff1967dd061978ad76a8f61c5c0f2b0', [(8,18)]),
    'Contents/Pet/PetStrings.cpp': ('daf65f00fe6e7e7c63a72b78bfcd7a4e6eb1493c9e4ee99dd2f76245251de131', [(18,25)]),
    'UI/Lists/UIComboBox.cpp': ('322f685a28afbf1ee8e63bd71b7c9256fcd0221a68ca0eca4c1dd7941d3d10ba', [(8,168)]),
    'UI/Lists/UIListBoxID.cpp': ('35ea3e5ff723c9f93f548e14f79213364ca68b444ab6f768f8a1f32668aa4d11', [(15,180)]),
    'UI/Navigation/UIScrollBarNavi.cpp': ('8a405fdaa9c276f25522a2c3edeb49a394cbc8adc90b30ca0d306fc9cdd38edd', [(8,57)]),
    'UI/Lists/UIComboBoxEx.cpp': ('f30fbc84c602109f7bf64a56fc2cf7429d318907d0e6aa2fdf765a2856688683', [(8,199)]),
    'UI/Lists/UIListBoxEx.cpp': ('0e087d3847fadfb3470bbcad753ad16d106aeaebff48a82c28f8c36bb4ee17ee', [(11,398)]),
    'UI/Login/UIEmailAddressWnd.cpp': ('c39812f71386dee525213b9d130e5987b222c50201e0457274fb44d07ec2b243', [(10,28)]),
    'UI/Buttons/UISlotBmpButton.cpp': ('4c63cc7f00a2dd81d1bc5cd8b25a53daddd46fbe901efa41ae3f9d5fef9c55c2', [(6,49)]),
    'Contents/Effects/Particles/EZ2STREffectEx.cpp': ('678ce57da05b48288a582a43e192bf77bcca1c9ad1f0a5416a04b591cdb3e7e0', [(38,55)]),
    'Contents/Messenger/ClientMessenger.cpp': ('a8e02d6235ac126070cd39ce175e0689e2b328e3f56f52c845eb3f8d86c1054d',
        [(2769,2771),(2806,2819),(2831,2839),(2851,2859),(2863,2933),(3318,3333),(3344,3346),(3368,3370),
         (3389,3397)]),
    'Contents/Skills/SkillActionInfo.cpp': ('05d96893fdf39b171828dc70b905340f59ec93bd5b41ae8209862994b15a1d2a', [(57,59)]),
    'Contents/Sound/SoundMgr.cpp': ('5377d434609e58c26fecba3631a3e45f4ff893011ce867877d36512db0615de1', [(14,15),(352,368)]),
    'Render/DeviceContext/DCSurface.cpp': ('6e79f65d5467e898b2c7d6ac1acffd8940d238b2be5c12f5b24cb77b3e375bd1', [(165,173)]),
    'UI/Window/UIWindowMgr.cpp': ('b9cd1dc552cba9d9fbcdc201e4a8774051cb0917ae1a27737375aee1025c78f5',
        [(207,234),(246,249),(289,359),(526,616),(1009,1125),(1159,1185),(1291,1309),(1325,1337),(1355,1366),
         (1498,1504),(1553,1561),(1938,2067),(2072,2081),(2203,2211),(2349,2494),(9160,9259)]),
    'Client/Mode/LoginMode.cpp': ('d8bdacf8407ff771835f20f6079ff018d6a0af66795a745633fbf27b5e14dde6',
        [(72,93),(273,285),(294,296),(497,512),(1238,1397),(1406,1459),(2263,2304),(2711,2766),(3089,3472),
         (3474,3591),(3595,4248)]),
    'UI/Window/WindowTitlebar.cpp': ('02b64e44316a5fa7d5e50ce8528b519bff76594f5942c16f1ca518893e30e302', [(9,51)]),
    'UI/Window/WindowBackground.cpp': ('b06e8b26f94f0e531dad1fdf532b792a21a42691aeb88c60304c17513f8df13a', [(132,199)]),
    'UI/Window/UIWindow.cpp': ('62028341a60a10ab4561ae6aff9974fe34d5f2fcf54dfb7083618741059c4d94',
        [(153,153),(158,158),(181,190),(35,113),(194,224),(258,335),(360,375),(397,410),(414,422),(432,616),
         (644,805),(830,856),(860,868),(1027,1039),(1112,1127),(1182,1199),(1213,1242),(1269,1317),(1337,1348),
         (1399,1417),(1421,1550),(1600,1686),(1690,1720),(1791,1952),(2010,2228),(2311,2407),(2456,2484),
         (2818,2867),(3220,3322),(3538,3643),(3762,3788)]),
    'UI/Window/UIFrameWnd.cpp': ('fd60792026f9a61581c1f5bb60f109aaf4ae0f81d0196412c7fc8eeda128207f', [(9,11),(15,77),(100,116),(142,174)]),
    'Contents/Quest/RenewQuestMgr.cpp': ('157803ab5f8d5ec0cd0c1ee17eb72f6477e381479d46c77c3bc57ec9edf1aebf', [(986,1021)]),
    'UI/Buttons/UITextButton.cpp': ('9046e2d00ec84223be64a3eb5f4fe38cf156ea05b4d8e25a985dd3975316eeac',
        [(47,49),(65,72),(100,117),(121,266),(304,355),(366,395),(452,466),(486,499),(558,582),(637,665),(724,758),
         (864,901),(954,967),(1066,1072),(1102,1106),(1248,1285),(1289,1297),(1329,1349),(1432,1448),
         (1468,1514),(1525,1532),(1552,1573),(1672,1710),(1755,1790),(1813,1819),(1829,1831),(1878,1928),
         (2206,2277),(2287,2323),(2358,2378),(2414,2423),(2433,2435),(2538,2540),(2551,2555),(2582,2592),
         (2680,2693),(2697,2717),(2756,2802),(2821,2840),(2844,2870),(2907,2944),(3097,3118),(3193,3198),
         (3316,3341),(3347,3414),(4266,4304)]),
    'UI/Buttons/UIBmpRadioBtn.cpp': ('9ef059b9dd14661948053cd96f42db0c03387fd31b18cf784b65f78406dcb8a6', [(6,11)]),
    'UI/Navigation/UIListBoxNavi.cpp': ('bc071e74efb4f38e722a761e37c15db104b80405124e111f091ec7b49e0538d7', [(6,30)]),
    'UI/Edit/UIEditCtrl3.cpp': ('062246785d41bd61230e44e939931d08342f13da98d20bd6da5facf4cb055f3e', [(6,29)]),
    'UI/Buttons/UIBmpTextButton.cpp': ('a2f2450178ee50f7771002bf178fa7df632331b2c43033ddbb540fd279aef64a', [(10,119)]),
    'UI/Login/UINewSelectCharWnd.cpp': ('1d8095467deeb9a99e8d38d3ef4dc092fe0865ad6365e442ed5d7ef5182ad7a3', [(28,43),(60,109),(117,117),(220,590),(599,1256)]),
    'UI/Edit/EditViewport.cpp': ('7af1f6eb39963482b07483658c0151b50813dedbf3a5dfdfd10404d34612b242', [(6,60)]),
    'UI/Text/UIStaticText_LF.cpp': ('c844c32d9b9cee03e230bea32d28761fb445e01f42f9cd44d6e9d5cb1a3faf03', [(6,85)]),
    'UI/Text/UIStaticText.cpp': ('67dbe4de390521f469d4f5c328ba2b4aa557232104c7836c3bc0e6206f504a5e', [(9,78),(82,197),(251,323)]),
    'UI/Dialogs/UIMessageBox.cpp': ('b858e36f996151b967b83bb4aa12aaa24df66ba1ae2f7aa37fe89dffbcf1fe62',
        [(172,175),(192,195),(298,301),(319,322),(344,345),(364,366),(639,681),(751,882),(886,910),(914,955),
         (359,360),(1188,1262),(1266,1268),(1651,1661),(1776,1808),(1812,1813),(2309,2315),(2331,2340),
         (2709,2728),(2736,2760),(3876,3894),(3902,3930),(4130,4134),(4923,4966),(4254,4257),(4273,4284),
         (4286,4298),(4300,4304),(4329,4364),(4368,4406),(5365,5369),(5372,5372),(5382,5394),(5409,5450),
         (5461,5483)]),
}


def main():
    pins = snapshot()
    chunks = []
    for name, (digest, ranges) in SOURCES.items():
        path = 'upstream/rodecomp/Source/' + name
        data = (ROOT / path).read_bytes()
        if sha256(data).hexdigest() != digest:
            raise ValueError(f'Review login definition ranges in {name}')
        lines = data.splitlines(keepends=True)
        # Native COM browsers cannot exist in a worker. Reject unexpected
        # registrations instead of treating them as successfully polled.
        if name.endswith('/UIWindowMgr.cpp'):
            # Yield only on the waiting path, after all completed-response exits.
            # Keep the native response and focus cleanup on cancellation.
            lines[9237]=b'''      emscripten_sleep(16);
      if (!g_modeMgr.running || !g_modeMgr.currentMode) {
        if (this->TopModalWindow()==box) {
          this->modalWindows.pop_back();
          this->RetireWindow(box);
        }
        response=ID_CANCEL;
        break;
      }
      web_mouse_next();
      if (g_modeMgr.currentMode) {
'''
        # The line counts are size_t, which is a type of its own here.
        lines=[line.replace(b'std::min(static_cast<unsigned>(',b'std::min<std::size_t>(static_cast<unsigned>(') for line in lines]
        if name.endswith('/UIListBoxEx.cpp'):
            for i in (301,379): lines[i]=lines[i].replace(b'std::min(',b'std::min<std::size_t>(')
        if name.endswith('/EditViewport.cpp'): lines[49]=lines[49].replace(b'std::min(',b'std::min<std::size_t>(')
        if name.endswith('/WindowFrameUpdate.cpp'):
            lines[11]=b'  if (!browsers.empty()) throw std::runtime_error("Unsupported embedded browser");\n'
        if name.endswith('/WindowMouseHit.cpp'):
            lines[424:431]=[b'  if (!browsers.empty()) throw std::runtime_error("Unsupported embedded browser");\n']+[b'\n']*6
        if name.endswith('/UIWindow.cpp'):
            lines[2463:2483]=[b'''  if (extent<=width) return text;
  return fitLabel(text,width,g_textCodePage,[&](const char* label) {
    return this->TextWidth(label,0,0,12,0,0);
  });
''']+[b'\n']*19
            # The Windows text alignment flags are not CSS alignment values.
            lines[1453]=b'  case 2: // TA_RIGHT\n'
            lines[1456]=b'  case 6: // TA_CENTER\n'
            # Validate the entire color token before reading its six digits.
            lines[1494:1500]=[b'''      if (web::colorToken({current,size_t(end-current)})) {
        ParseColorCode(current,color);
''']+[b'\n']*5
            lines[1810:1815]=[b'      if (web::colorToken({current,size_t(end-current)})) {\n']+[b'\n']*4
            lines[2368:2374]=[b'''      if (web::colorToken({current,size_t(end-current)})) {
        colorCode.assign(current+1,6);
''']+[b'\n']*5
            for i in (1818,2338):
                lines[i]=lines[i].replace(b'current[1]',b'current[0]').replace(b'current[2]',b'current[1]')
            for i in (1505,1823,2383):
                lines[i]=lines[i].replace(b'CharNextExA(static_cast<WORD>(g_textCodePage), current, 0)',
                                          b'g_serverLanguage->NextChar(current,int(end-current))')
            # Keep byte offsets in the original encoding. A glyph wider than
            # an empty row must still consume one complete character.
            for first,last in [(1284,1317),(1690,1720)]:
                for i in range(first-1,last):
                    lines[i]=lines[i].replace(b'marker && *marker',b'end-marker>=3')
                    for cursor in (b'current',b'text'):
                        call=b'CharNextExA(static_cast<WORD>(g_textCodePage), '+cursor+b', 0)'
                        lines[i]=lines[i].replace(call,b'end-'+cursor+b'==1 ? end : std::clamp('+call+b','+cursor+b'+1,end)')
            lines[2030:2038]=[b'      static std::string truncated; truncated.assign(text,bytes);\n']+[b'\n']*7
            lines[2061]=b'      const char* end=text+length;\n'
            lines[2072]=b"            if (current<end && *current=='\\n') ++bytes;\n"
            lines[2076]=b'        if (lineWidth>width && bytes>characterBytes) {\n'
            lines[2083:2093]=[b'        lines->emplace_back(start,bytes); breaks->push_back(newline);\n']+[b'\n']*9
            lines[2129]=b'    const char* end=text+bytes;\n'
            lines[2157:2184]=[b'''      if (web::colorToken({glyphStart,size_t(end-glyphStart)})) {
        extent-=this->TextWidth("^000000",7,0,12,0,0);
      }
''']+[b'\n']*26
            lines[2200]=b'      if (extent>width && previous>0) {\n'
            lines[2210:2225]=[b'''    if (newline && count==1) lines.emplace_back(" ");
    else lines.emplace_back(begin,count-int(newline));
''']+[b'\n']*14
            # Malformed markup must not leave the original find loop stalled.
            lines[1870]=b'    if (close == -1) return source;\n'
            lines[1928:1950]=[b'''    return fitLabel(display, width, g_textCodePage, [&](const char* label) {
      return this->TextWidth(label, 0, family, height, bold, 0);
    });
''']+[b'\n']*21
        if name.endswith('/UITextButton.cpp'):
            lines[561]=lines[561].replace(b'index != -1',b'static_cast<size_t>(index)<balloonTexts.size()')
        if name.endswith('/RenewQuestMgr.cpp'): lines[993]+=b'  if (lineHeight<=0) return;\n'
        if name.endswith('/UINewSelectCharWnd.cpp'):
            # Registry CURSLOT is a numeric preference, not an account identifier.
            lines[233:253]=[b'''  const int slot=loadLoginIndex("CURSLOT",m_totalSlots,0);
  m_page=slot/m_slotsPerPage;
  m_pageSlot=slot%m_slotsPerPage;
''']+[b'\n']*19
            lines[1248:1255]=[b'  saveLoginIndex("CURSLOT",m_slotsPerPage*m_page+m_pageSlot);\n']+[b'\n']*6
            for i,line in enumerate(lines):
                for dest in (b'pageText',b'message',b'text'):
                    line=line.replace(b'std::sprintf('+dest+b',',b'std::snprintf('+dest+b',sizeof('+dest+b'),')
                lines[i]=line
            # Keep ownership local until all three allocations succeed.
            lines[85:88]=[b'''  auto infos=std::make_unique<CharSlotInfo[]>(m_totalSlots);
  auto status=std::make_unique<char[]>(m_totalSlots);
  auto shorts=std::make_unique<short[]>(m_totalSlots);
  m_charSlotInfos=infos.release();
  m_slotStatus=status.release();
  m_slotShorts=shorts.release();
''',b'\n',b'\n']
        if name.endswith('/UIScrollBarNavi.cpp'):
            lines[10]=b'  if (maximum<=0 || arrowLength<=0) {\n'
            lines[31]+=b'    if (!thumbUp || !thumbMiddle || !thumbDown) return;\n'
        if name.endswith('/UIEditCtrl3.cpp'):
            lines[5]+=b'  if (lineHeight<=0 || !scrollBar) return;\n'
        if name.endswith('/EditViewport.cpp'):
            # Never measure stale bytes after a selection replacement.
            lines[9]+=b'  this->firstVisible=std::clamp(this->firstVisible,0,int(this->text.size()));\n'
            for i in (13,14):
                lines[i]=lines[i].replace(b'std::min(',b'std::min<std::uint32_t>(')
        # Both paths truncate in the display encoding; only one uses bold.
        for unit,start,end,bold in [('/UITextButton.cpp',4278,4297,b'this->bold'),('/UIStaticText.cpp',93,108,b'0')]:
            if name.endswith(unit):
                lines[start:end]=[b'''      this->text=fitLabel(this->text,this->geometry.width,g_textCodePage,[&](const char* label) {
        return this->TextWidth(label,0,this->fontFamily,this->fontHeight,'''+bold+b''',0);
      });
''']+[b'\n']*(end-start-1)
        if name.endswith('/WindowBackground.cpp'):
            lines[183]=b'  if (middle && middle->image.width > 0) {\n'
        if name.endswith('/WindowTitlebar.cpp'):
            lines[29]=b'  if (middle && middle->image.width > 0) {\n'
        if name.endswith('/UIWindow.cpp'):
            # Worker rendering uses the base renderer's typed submission path.
            lines[1537]=lines[1537].replace(b'static_cast<CRendererDX9*>(g_renderer)',b'g_renderer')
            # Never index the color tables with truncated or non-hex input.
            lines[3229:3243]=[b'    if (web::colorToken({current,size_t(end-current)})) return current;\n']+[b'\n']*13
            for number in (3294,3584):
                lines[number-1]=b'    if (web::colorToken({current,size_t(end-current)})) current=ParseColorCode(current,color);\n'
            for number in (3299,3589,3625):
                lines[number-1]=b'    if (end-marker>=3) {\n'
            lines[3617]=b'    if (web::colorToken({text,size_t(end-text)})) {\n'
            # Malformed markup must not leave the original find loop stalled.
            lines[3779]=b'      return source;\n'
        if name.endswith('/UIMessageBox.cpp'):
            # Native drag rejection uses physical framebuffer dimensions.
            lines=[line.replace(b'g_configuredScreenWidth',b'g_renderer->viewport.width').replace(
                b'g_configuredScreenHeight',b'g_renderer->viewport.height') for line in lines]
            # The replay picker is exclusive to the desktop launcher.
            lines[4947]=b'    if (ids[i] == ID_SELECT_REPLAY) {\n'
            lines[3878]=b'    if (m_selectedServer<0 || m_selectedServer>=m_serverList->LineCount()) m_selectedServer=0;\n'+lines[3878]
            # No desktop registry, remembered IDs or external signup launch in
            # the browser profile. Leave account submission to the native mode.
            lines[1266]=b'  this->saveId=0; this->savedAccounts.clear(); this->accountListOpen=0;\n'
            lines[5449]=b'''  this->StoreInfo();
  this->idPlaceholder=false;
  this->idEdit->SetText("");
  this->passwordEdit->SetText("");
'''
            lines[4275]=lines[4275].replace(b'if (',b'if (!idPlaceholder && !passwordPlaceholder && ')
            # Only desktop relaunch and unsupported SSO consume this extra ID copy.
            lines[4277]=b'\n'
            # The worker may resume after the entire OTP interval has elapsed.
            lines[2336]=b'  const int remaining=otpRemaining(timeGetTime(),login->otpStarted);\n'
            for i in (764,903): lines[i]=b'      formatCountdown(text, this->format, this->remaining);\n'
        if name.endswith('/LoginMode.cpp'):
            for number,old,new in (
                    (3194,b'= argument1;',b'= argument1 == LOGIN_STATE_CONNECT_AGENCY && usePlainAccountLogin() ? LOGIN_STATE_CONNECT_ACCOUNT_SERVER : argument1;'),
                    (3910,b'if (g_serviceType != ServiceKorea &&',b'if (usePlainAccountLogin() || g_serviceType != ServiceKorea &&')):
                if lines[number-1].count(old)!=1: raise ValueError(f'Unexpected native login code at {path}:{number}')
                lines[number-1]=lines[number-1].replace(old,new)
        for start, end in ranges:
            chunks.append(f'#line {start} "{path}"\n'.encode())
            if name.endswith('/LoginMode.cpp') and start==72:
                chunks.extend(lines[start-1:end])
                chunks.append(b'#pragma pack(pop)\n')
            elif name.endswith('/LoginMode.cpp') and start==3595:
                # A browser cannot supply workstation address information. Refuse
                # these native-only flows instead of sending the desktop fallback.
                chunks.extend(lines[start-1:3926])
                chunks.append(b'        throw std::runtime_error("Stove requires an approved browser identity provider");\n')
                chunks.append(lines[3946])
                chunks.append(b'        throw std::runtime_error("SSO requires an approved browser identity provider");\n')
                chunks.extend(lines[3968:end])
            else:
                chunks.extend(lines[start - 1:end])
            chunks.append(b'\n')
    if pins != snapshot():
        raise RuntimeError('Source drift')
    out = BUILD / 'modes'
    out.mkdir(exist_ok=True)
    header=ROOT/'upstream/rodecomp/Source/Utility/Cipher/AES.h'
    data=header.read_bytes()
    if sha256(data).hexdigest()!='29eb2a930757473552b657938405185a60a5957bea611487ac684b2c93757105':
        raise ValueError('Review native exception constructors')
    adapted=out/'Utility/Cipher/AES.h'
    adapted.parent.mkdir(parents=True,exist_ok=True)
    adapted.write_bytes(data.replace(b'#include <exception>',b'#include <stdexcept>').replace(b'throw std::exception(',b'throw std::runtime_error('))
    (out / 'LoginFrame.inc').write_bytes(b''.join(chunks))
    save(out / 'login-origins.json', dict(inputs=pins, sources=SOURCES))


if __name__ == '__main__':
    main()
