"""Extract unmodified login frame definitions from the pinned client."""
from hashlib import sha256

from audit import save
from sandbox import BUILD, ROOT, snapshot

# Whole-file pins protect the reviewed definition boundaries.
SOURCES = {
    'Render/Text/FontCache.cpp': ('56586495d0e90deb96501851d2992ae18025c4f70667d46cfec30a97a3879d69', [(30,30),(266,275)]),
    'UI/Window/WindowOrdering.cpp': ('2307cc2370396694e98a6548fd34edb5cc88c38696df222aba7daac687db313b', [(68,205),(292,334)]),
    'UI/Window/WindowRetirement.cpp': ('1f6ee0dae66d27f04c33fe28ebc8651a68a5ceabb42b3029e772749e243b62d7', [(42,47)]),
    'UI/Shortcuts/ShortcutDrop.cpp': ('d61397f796fc8aea93cd561cf23fc46a619d5e1f422b0bda98cb44d56e963541', [(837,936)]),
    'UI/Window/WindowFrameUpdate.cpp': ('8fde44049e448312c3987d6b45f1bf77a145bcb7abd2a88b2ea946bd055fba71', [(8,18)]),
    'UI/Window/WindowMouseHit.cpp': ('a27b2ed7b739265fee5c2fc4501d06c701e8d605f3a1c50fa211ed43e90b22e2', [(1,4),(6,808)]),
    'UI/Window/FrameFocus.cpp': ('33df431849e915371762c58eaa2bb9f4fb51381184e95fe7bda3a44c7038ff07', [(76,78),(152,160),(164,210)]),
    'Client/Mode/ModeLifetime.cpp': ('68b93a11ba7c78fda8770bc347afd060cec5d5172e8c5c11e6bc57d35964aea5', [(8,18)]),
    'Contents/Pet/PetStrings.cpp': ('c1886aa6e54ced23b6c3981938e302cdf958addb1e0a6c3ba01f72b64660a0c6', [(20,27)]),
    'UI/Lists/UIComboBox.cpp': ('dadd0b95ac43ef30fb626045995a52196e70506c09ef0b781b9be7f1864c92de', [(12,172)]),
    'UI/Lists/UIListBoxID.cpp': ('f3c2b0162bc0869b9b6bce9727ca9b31c158abe432561ac9db76d5d6cdf459fb', [(15,180)]),
    'UI/Navigation/UIScrollBarNavi.cpp': ('d1ed883feec490c54adcac7ec5c23fdee00127960699cf7991e2877ca0c9b72d', [(9,58)]),
    'UI/Lists/UIComboBoxEx.cpp': ('ade7b5b454d679590ff27d36a39e36e00e60d301131bc1832627f9f60d518eae', [(19,210)]),
    'UI/Lists/UIListBoxEx.cpp': ('eae500ec775db21058efa931caf634fd1a0661d6bf0c1a571cc8cd7b98a70199', [(18,334)]),
    'UI/Login/UIEmailAddressWnd.cpp': ('c39812f71386dee525213b9d130e5987b222c50201e0457274fb44d07ec2b243', [(10,28)]),
    'UI/Buttons/UISlotBmpButton.cpp': ('4c63cc7f00a2dd81d1bc5cd8b25a53daddd46fbe901efa41ae3f9d5fef9c55c2', [(6,49)]),
    'Contents/Effects/Particles/EZ2STREffectEx.cpp': ('bea512cfccfa2dfa3dd2c893587d1e8a71b3729134d7f942f7f16a8fdb43021d', [(41,58)]),
    'Contents/Messenger/ClientMessenger.cpp': ('9a362de1bac9ce1f47582a5fca7daa5f370fb68ec785b6ecbf39926d82d0830d',
        [(2806,2808),(2843,2856),(2868,2876),(2888,2896),(2900,2970),(3355,3370),(3381,3383),(3405,3407),
         (3426,3434)]),
    'Contents/Skills/SkillActionInfo.cpp': ('4f63950fabb6f86f03add5afed36f824e34ec5ecf430ed8d5a672709090293ba', [(61,63)]),
    'Contents/Sound/SoundMgr.cpp': ('46974084aa18e9d85cf24fdfa739f919efa3390a7fd0e61fa922979e7ca097cc', [(17,18),(355,371)]),
    'Render/DeviceContext/DCSurface.cpp': ('1d713915f6a104854c33f0bf0400939adb69590e7dcf12c96bfcbc50c6e1ff5e', [(173,181)]),
    'UI/Window/UIWindowMgr.cpp': ('a193643389fe40721e2d05a31b21cd3320b302ee4cc6de7c798e3fa047594f38',
        [(265,292),(304,307),(347,417),(584,674),(1067,1183),(1217,1243),(1349,1367),(1383,1395),(1413,1424),
         (1556,1562),(1611,1619),(1996,2125),(2130,2139),(2261,2269),(2405,2550)]),
    'Client/Mode/LoginMode.cpp': ('86d7e777ed5a5ea6c695036279e1b19512d7fd2d37caba2828c3f51352e87446',
        [(114,135),(315,327),(336,338),(539,554),(1280,1439),(1448,1501),(2305,2346),(2753,2808),(3131,3514),
         (3516,3633),(3637,4290)]),
    'UI/Window/WindowTitlebar.cpp': ('d288e31723cbde98215834f20fb3ce1a6f98015ffff0f99908d330787acf7e01', [(10,52)]),
    'UI/Window/WindowBackground.cpp': ('f22eb8d59e07758089307c0eee38e4e9ae5dcd8cd9702467162de02ea830f259', [(146,213)]),
    'UI/Window/UIWindow.cpp': ('029b8ca0ec98481480b370157bb51fbeacb685a9388740a18ab586f5212ca71b',
        [(232,232),(237,237),(260,269),(114,192),(273,303),(337,414),(439,454),(476,489),(493,501),(511,695),
         (723,884),(909,935),(939,947),(1106,1118),(1191,1206),(1261,1278),(1292,1321),(1348,1396),(1416,1427),
         (1478,1496),(1500,1629),(1679,1765),(1769,1799),(1870,2031),(2089,2307),(2390,2486),(2535,2563),
         (2897,2946),(3299,3401),(3617,3722),(3841,3867)]),
    'UI/Window/UIFrameWnd.cpp': ('6083c40678e2aed9c931ea11659eb853e60183765ae58bf2f4f47887c7cd8730', [(14,16),(20,82),(105,121),(147,179)]),
    'UI/Buttons/UITextButton.cpp': ('66e848deab3048147a07128165b82872b80cb37ed3b1ce437dabbc24f7256ec8',
        [(74,76),(92,99),(127,144),(148,293),(331,382),(393,422),(479,493),(513,526),(585,609),(664,692),(751,785),
         (891,928),(981,994),(1093,1099),(1129,1133),(1275,1312),(1316,1324),(1356,1376),(1459,1475),
         (1495,1541),(1552,1559),(1579,1600),(1699,1737),(1782,1817),(1840,1846),(1856,1858),(1905,1955),
         (2233,2304),(2314,2350),(2385,2405),(2441,2450),(2460,2462),(2565,2567),(2579,2583),(2610,2620),
         (2711,2763),(2767,2787),(2826,2872),(2891,2910),(2916,2942),(2979,3016),(3200,3221),(3296,3301),
         (3420,3445),(3452,3519),(4438,4476)]),
    'UI/Buttons/UIBmpRadioBtn.cpp': ('9ef059b9dd14661948053cd96f42db0c03387fd31b18cf784b65f78406dcb8a6', [(6,11)]),
    'UI/Navigation/UIListBoxNavi.cpp': ('6a300d2c15cb0268198e2e764e49729ad5e2623141f8e562d91659dd608e70a6', [(9,33)]),
    'UI/Edit/UIEditCtrl3.cpp': ('b1a71204c52f1f9a5ef2e4fd941d4686fac25ba6bd626ba79cd384c13b4cad78', [(10,33)]),
    'UI/Buttons/UIBmpTextButton.cpp': ('0607ae4e5c9ae20784e462a51184a870024ff974301ad8847790d1ad5fbb93cc', [(13,122)]),
    'UI/Login/UINewSelectCharWnd.cpp': ('beb7625c7d894043a92481ecd89eaa5b5422c695048e5612157a9b9e718a78d9', [(47,62),(79,128),(136,136),(239,609),(618,1275)]),
    'UI/Edit/EditViewport.cpp': ('bb55fdd5ded0f1bc1102bc6426260686c9a5726a7bb3ede05a783dcec03d3b3d', [(13,67)]),
    'UI/Text/UIStaticText_LF.cpp': ('d182eace0ceb899fdd66ee2fca20e49a42e62092902b67249bfe921b6790d97b', [(9,88)]),
    'UI/Text/UIStaticText.cpp': ('ecf7c80bdbdc5bf1472274504bca413f5a7dc2e1de81c4c5c439ab3148af0b58', [(14,83),(87,202),(256,328)]),
    'UI/Dialogs/UIMessageBox.cpp': ('0864287b9229188cd9f97a5865a48857631ad95b665e45f9a9ce5856162be561',
        [(221,224),(241,244),(347,350),(368,371),(393,394),(413,415),(688,730),(800,931),(935,959),(963,1004),
         (408,409),(1237,1311),(1315,1317),(1700,1710),(1825,1857),(1861,1862),(2358,2364),(2380,2389),
         (2758,2777),(2785,2809),(3925,3943),(3951,3979),(4179,4183),(4972,5015),(4303,4306),(4322,4333),
         (4335,4347),(4349,4353),(4378,4413),(4417,4455),(5414,5418),(5421,5421),(5431,5443),(5458,5499),
         (5510,5532)]),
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
        if name.endswith('/ShortcutDrop.cpp'):
            # Yield only on the waiting path, after all completed-response exits.
            # Keep the native response and focus cleanup on cancellation.
            lines[914]=b'''      emscripten_sleep(16);
      if (!g_modeMgr.running || !g_modeMgr.currentMode) {
        if (this->Top()==box) {
          this->modalWindows.pop_back();
          this->Schedule(box);
        }
        response=ID_CANCEL;
        break;
      }
      web_mouse_next();
      if (g_modeMgr.currentMode) {
'''
        # The line counts are size_t, which is a type of its own here.
        lines=[line.replace(b'std::min(static_cast<unsigned>(',b'std::min<std::size_t>(static_cast<unsigned>(') for line in lines]
        if name.endswith('/UIListBoxEx.cpp'): lines[308]=lines[308].replace(b'std::min(',b'std::min<std::size_t>(')
        if name.endswith('/EditViewport.cpp'): lines[56]=lines[56].replace(b'std::min(',b'std::min<std::size_t>(')
        if name.endswith('/WindowFrameUpdate.cpp'):
            lines[12]=b'  if (!browsers.empty()) throw std::runtime_error("Unsupported embedded browser");\n'
        if name.endswith('/WindowMouseHit.cpp'):
            lines[436:443]=[b'  if (!browsers.empty()) throw std::runtime_error("Unsupported embedded browser");\n']+[b'\n']*6
        if name.endswith('/UIWindow.cpp'):
            lines[2542:2562]=[b'''  if (extent<=width) return text;
  return fitLabel(text,width,g_textCodePage,[&](const char* label) {
    return this->TextWidth(label,0,0,12,0,0);
  });
''']+[b'\n']*19
            # The Windows text alignment flags are not CSS alignment values.
            lines[1532]=b'  case 2: // TA_RIGHT\n'
            lines[1535]=b'  case 6: // TA_CENTER\n'
            # Validate the entire color token before reading its six digits.
            lines[1573:1579]=[b'''      if (web::colorToken({current,size_t(end-current)})) {
        ParseColorCode(current,color);
''']+[b'\n']*5
            lines[1889:1894]=[b'      if (web::colorToken({current,size_t(end-current)})) {\n']+[b'\n']*4
            lines[2447:2453]=[b'''      if (web::colorToken({current,size_t(end-current)})) {
        colorCode.assign(current+1,6);
''']+[b'\n']*5
            for i in (1897,2417):
                lines[i]=lines[i].replace(b'current[1]',b'current[0]').replace(b'current[2]',b'current[1]')
            for i in (1584,1902,2462):
                lines[i]=lines[i].replace(b'CharNextExA(static_cast<WORD>(g_textCodePage), current, 0)',
                                          b'g_serverLanguage->NextChar(current,int(end-current))')
            # Keep byte offsets in the original encoding. A glyph wider than
            # an empty row must still consume one complete character.
            for first,last in [(1363,1396),(1769,1799)]:
                for i in range(first-1,last):
                    lines[i]=lines[i].replace(b'marker && *marker',b'end-marker>=3')
                    for cursor in (b'current',b'text'):
                        call=b'CharNextExA(static_cast<WORD>(g_textCodePage), '+cursor+b', 0)'
                        lines[i]=lines[i].replace(call,b'end-'+cursor+b'==1 ? end : std::clamp('+call+b','+cursor+b'+1,end)')
            lines[2109:2117]=[b'      static std::string truncated; truncated.assign(text,bytes);\n']+[b'\n']*7
            lines[2140]=b'      const char* end=text+length;\n'
            lines[2151]=b"            if (current<end && *current=='\\n') ++bytes;\n"
            lines[2155]=b'        if (lineWidth>width && bytes>characterBytes) {\n'
            lines[2162:2172]=[b'        lines->emplace_back(start,bytes); breaks->push_back(newline);\n']+[b'\n']*9
            lines[2208]=b'    const char* end=text+bytes;\n'
            lines[2236:2263]=[b'''      if (web::colorToken({glyphStart,size_t(end-glyphStart)})) {
        extent-=this->TextWidth("^000000",7,0,12,0,0);
      }
''']+[b'\n']*26
            lines[2279]=b'      if (extent>width && previous>0) {\n'
            lines[2289:2304]=[b'''    if (newline && count==1) lines.emplace_back(" ");
    else lines.emplace_back(begin,count-int(newline));
''']+[b'\n']*14
            # Malformed markup must not leave the original find loop stalled.
            lines[1949]=b'    if (close == -1) return source;\n'
            lines[2007:2029]=[b'''    return fitLabel(display, width, g_textCodePage, [&](const char* label) {
      return this->TextWidth(label, 0, family, height, bold, 0);
    });
''']+[b'\n']*21
        if name.endswith('/UITextButton.cpp'):
            lines[588]=lines[588].replace(b'index != -1',b'static_cast<size_t>(index)<balloonTexts.size()')
            lines[2736]+=b'  if (lineHeight<=0) return;\n'
        if name.endswith('/UINewSelectCharWnd.cpp'):
            # Registry CURSLOT is a numeric preference, not an account identifier.
            lines[252:272]=[b'''  const int slot=loadLoginIndex("CURSLOT",m_totalSlots,0);
  m_page=slot/m_slotsPerPage;
  m_pageSlot=slot%m_slotsPerPage;
''']+[b'\n']*19
            lines[1267:1274]=[b'  saveLoginIndex("CURSLOT",m_slotsPerPage*m_page+m_pageSlot);\n']+[b'\n']*6
            for i,line in enumerate(lines):
                for dest in (b'pageText',b'message',b'text'):
                    line=line.replace(b'std::sprintf('+dest+b',',b'std::snprintf('+dest+b',sizeof('+dest+b'),')
                lines[i]=line
            # Keep ownership local until all three allocations succeed.
            lines[104:107]=[b'''  auto infos=std::make_unique<CharSlotInfo[]>(m_totalSlots);
  auto status=std::make_unique<char[]>(m_totalSlots);
  auto shorts=std::make_unique<short[]>(m_totalSlots);
  m_charSlotInfos=infos.release();
  m_slotStatus=status.release();
  m_slotShorts=shorts.release();
''',b'\n',b'\n']
        if name.endswith('/UIScrollBarNavi.cpp'):
            lines[11]=b'  if (maximum<=0 || arrowLength<=0) {\n'
            lines[32]+=b'    if (!thumbUp || !thumbMiddle || !thumbDown) return;\n'
        if name.endswith('/UIEditCtrl3.cpp'):
            lines[9]+=b'  if (lineHeight<=0 || !scrollBar) return;\n'
        if name.endswith('/EditViewport.cpp'):
            # Never measure stale bytes after a selection replacement.
            lines[16]+=b'  this->firstVisible=std::clamp(this->firstVisible,0,int(this->text.size()));\n'
            for i in (20,21):
                lines[i]=lines[i].replace(b'std::min(',b'std::min<std::uint32_t>(')
        # Both paths truncate in the display encoding; only one uses bold.
        for unit,start,end,bold in [('/UITextButton.cpp',4450,4469,b'this->bold'),('/UIStaticText.cpp',98,113,b'0')]:
            if name.endswith(unit):
                lines[start:end]=[b'''      this->text=fitLabel(this->text,this->geometry.width,g_textCodePage,[&](const char* label) {
        return this->TextWidth(label,0,this->fontFamily,this->fontHeight,'''+bold+b''',0);
      });
''']+[b'\n']*(end-start-1)
        if name.endswith('/WindowBackground.cpp'):
            lines[197]=b'  if (middle && middle->image.width > 0) {\n'
        if name.endswith('/WindowTitlebar.cpp'):
            lines[30]=b'  if (middle && middle->image.width > 0) {\n'
        if name.endswith('/UIWindow.cpp'):
            # Worker rendering uses the base renderer's typed submission path.
            lines[1616]=lines[1616].replace(b'static_cast<CRendererDX9*>(g_renderer)',b'g_renderer')
            # Never index the color tables with truncated or non-hex input.
            lines[3308:3322]=[b'    if (web::colorToken({current,size_t(end-current)})) return current;\n']+[b'\n']*13
            for number in (3373,3663):
                lines[number-1]=b'    if (web::colorToken({current,size_t(end-current)})) current=ParseColorCode(current,color);\n'
            for number in (3378,3668,3704):
                lines[number-1]=b'    if (end-marker>=3) {\n'
            lines[3696]=b'    if (web::colorToken({text,size_t(end-text)})) {\n'
            # Malformed markup must not leave the original find loop stalled.
            lines[3858]=b'      return source;\n'
        if name.endswith('/UIMessageBox.cpp'):
            # Native drag rejection uses physical framebuffer dimensions.
            lines=[line.replace(b'g_configuredScreenWidth',b'g_renderer->viewport.width').replace(
                b'g_configuredScreenHeight',b'g_renderer->viewport.height') for line in lines]
            # The replay picker is exclusive to the desktop launcher.
            lines[4996]=b'    if (ids[i] == ID_SELECT_REPLAY) {\n'
            lines[3927]=b'    if (m_selectedServer<0 || m_selectedServer>=m_serverList->LineCount()) m_selectedServer=0;\n'+lines[3927]
            # No desktop registry, remembered IDs or external signup launch in
            # the browser profile. Leave account submission to the native mode.
            lines[1315]=b'  this->saveId=0; this->savedAccounts.clear(); this->accountListOpen=0;\n'
            lines[5498]=b'''  this->StoreInfo();
  this->idPlaceholder=false;
  this->idEdit->SetText("");
  this->passwordEdit->SetText("");
'''
            lines[4324]=lines[4324].replace(b'if (',b'if (!idPlaceholder && !passwordPlaceholder && ')
            # Only desktop relaunch and unsupported SSO consume this extra ID copy.
            lines[4326]=b'\n'
            # The worker may resume after the entire OTP interval has elapsed.
            lines[2385]=b'  const int remaining=otpRemaining(timeGetTime(),login->otpStarted);\n'
            for i in (813,952): lines[i]=b'      formatCountdown(text, this->format, this->remaining);\n'
        if name.endswith('/LoginMode.cpp'):
            for number,old,new in (
                    (3236,b'= argument1;',b'= argument1 == LOGIN_STATE_CONNECT_AGENCY && usePlainAccountLogin() ? LOGIN_STATE_CONNECT_ACCOUNT_SERVER : argument1;'),
                    (3952,b'if (g_serviceType != ServiceKorea &&',b'if (usePlainAccountLogin() || g_serviceType != ServiceKorea &&')):
                if lines[number-1].count(old)!=1: raise ValueError(f'Unexpected native login code at {path}:{number}')
                lines[number-1]=lines[number-1].replace(old,new)
        for start, end in ranges:
            chunks.append(f'#line {start} "{path}"\n'.encode())
            if name.endswith('/LoginMode.cpp') and start==114:
                chunks.extend(lines[start-1:end])
                chunks.append(b'#pragma pack(pop)\n')
            elif name.endswith('/LoginMode.cpp') and start==3637:
                # A browser cannot supply workstation address information. Refuse
                # these native-only flows instead of sending the desktop fallback.
                chunks.extend(lines[start-1:3968])
                chunks.append(b'        throw std::runtime_error("Stove requires an approved browser identity provider");\n')
                chunks.append(lines[3988])
                chunks.append(b'        throw std::runtime_error("SSO requires an approved browser identity provider");\n')
                chunks.extend(lines[4010:end])
            else:
                chunks.extend(lines[start - 1:end])
            chunks.append(b'\n')
    if pins != snapshot():
        raise RuntimeError('Source drift')
    out = BUILD / 'modes'
    out.mkdir(exist_ok=True)
    header=ROOT/'upstream/rodecomp/Source/Utility/Cipher/AES.h'
    data=header.read_bytes()
    if sha256(data).hexdigest()!='3d9bde6a2fe8277cf8d0dedb77d0e5f3c9fb21632abf818ccb6da1b9391aaa4b':
        raise ValueError('Review native exception constructors')
    adapted=out/'Utility/Cipher/AES.h'
    adapted.parent.mkdir(parents=True,exist_ok=True)
    adapted.write_bytes(data.replace(b'#include <exception>',b'#include <stdexcept>').replace(b'throw std::exception(',b'throw std::runtime_error('))
    (out / 'LoginFrame.inc').write_bytes(b''.join(chunks))
    save(out / 'login-origins.json', dict(inputs=pins, sources=SOURCES))


if __name__ == '__main__':
    main()
