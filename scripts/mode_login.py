"""Extract unmodified login frame definitions from the pinned client."""
from hashlib import sha256

from audit import save
from sandbox import BUILD, ROOT, snapshot

# Whole-file pins protect the reviewed definition boundaries.
SOURCES = {
    'Render/Text/FontCache.cpp': ('adf4d138aa3e2124d73956e0f25174ad61597a2699b7e78505056818c30a4a33', [(27,27),(255,264)]),
    'UI/Window/WindowOrdering.cpp': ('743375931da1107d64fc95ccf679ff500b28f0f895528ff765ae7129e93b1b18', [(26,111),(197,240)]),
    'UI/Window/WindowRetirement.cpp': ('8b3c8efd10891a2445d2380736d446a195fa829798e03670921ddecbcfa89de4', [(91,96)]),
    'UI/Window/WindowDialogs.cpp': ('5749f597285ca9ac2828d8c75c32b6462a657c59725bddca060fa1e7e125be87', [(113,145),(205,304)]),
    'UI/Window/WindowFrameUpdate.cpp': ('9463f9c61bdd2a4ec64fcf00d3a9e009c637c53fd56b9662531eda8909475139', [(8,28)]),
    'UI/Window/WindowMouseHit.cpp': ('59fad357460fc095491cf65c084aecae0d98dabea240fcd4d50a105c008918b4',
        [(1,4),(6,83),(102,137),(180,450)]),
    'UI/Window/FrameFocus.cpp': ('c68a17d90598a9ccca82124b33216023ce2cdf5cb6be0c62a90294dcdeece912', [(67,69),(132,179)]),
    'Client/Mode/ModeLifetime.cpp': ('1e20be3396f9e89041361ca60961e6fb0c0d2400a0f61f18362c0d21b98d19ab', [(8, 15)]),
    'Contents/Pet/PetStrings.cpp': ('c1886aa6e54ced23b6c3981938e302cdf958addb1e0a6c3ba01f72b64660a0c6', [(20, 27)]),
    'UI/Lists/UIComboBox.cpp': ('1020742e59f9b4df9c4ffac4c6af0191d45f71c36ccf7c04b35cc0d5956a5db5',[(12,172)]),
    'UI/Lists/UIListBoxID.cpp': ('dd61a8bd53c48ae3ffa5c24bf27f88f7a664cc57b45bca69c2fe7071ed33c6a9',[(8,162)]),
    'UI/Navigation/UIScrollBarNavi.cpp': ('c390d441ac29720708eb7708d734afe23d6d6991d6dfb534f3225421a176a323',[(7,60)]),
    'UI/Lists/UIComboBoxEx.cpp': ('ce555fed857f3f8569b8368c0966a8919ba0671f3a3fd8158372328ee2ef9fc9',[(19,335)]),
    'UI/Lists/UIListBoxEx.cpp': ('42e3f6039412adc4a7dfa298825d72d987eb9f7ed1156cb34c547e169e613faf',[(19,334)]),
    'UI/Login/UIEmailAddressWnd.cpp': ('e513e1f163d3fe4cc2fad77471eb3330a6b08fa1e27975b24af1bb6ecb40408b',[(10,28)]),
    'UI/Buttons/UISlotBmpButton.cpp': ('75832ad63f4e577981b34c7517c51cc95e8e35ced91cde621068a90ce3d3d2e2',[(5,14)]),
    'Contents/Effects/Particles/EZ2STREffectEx.cpp': ('b0f5565fe643c3d9df57bd0f71eaba7c97f791ade3114b608c75918bf95b74c0', [(33,50)]),
    'Contents/Messenger/ClientMessenger.cpp': ('cd480dafcdff71d91da4d482626597e0bc5f5c42382458af14c43dac5f722d6c',
        [(3955,3957),(3992,4005),(4009,4017),(4029,4037),(4075,4145),(4454,4469),(4479,4486),
         (4512,4514),(4536,4538),(4560,4568),(4584,4588),(4617,4621)]),
    'Contents/Skills/SkillActionInfo.cpp': ('1710f45b50adc846eed044b6886cebcd580271252271a84659ede053efb66813', [(46,48)]),
    'Contents/Sound/SoundMgr.cpp': (
        '3c9ff09219d9bad53ea3f87ecfd9e36fd3119f5b0fc46cb46c1bdadd0acbf787',
        [(17, 18), (355, 371)]),
    'Render/DeviceContext/DCSurface.h': (
        '3365f65a833dcaad3c9a005c129797d9fe26a60b829e7a27613c707f2f94698e',
        [(19, 35), (49, 65)]),
    'Render/DeviceContext/DCSurface.cpp': (
        '6290b5b2e3879d384098e2ef368e79bb15b7fc690780f1fb0b500b6f02cbb27f',
        [(181, 191)]),
    'UI/Text/ColoredText.cpp': ('092bc52f1ce94ae903e064204681f46cac90fbc0b3e8818a1347bc815e7c777d', [(15,126),(296,401)]),
    'UI/Window/UIWindowMgr.cpp': ('011c33b1cb3e56ba1b2b6125c4b4a839bcfa00d982caecf55b606410c74b8081',
        [(262,289),(304,390),(544,634),(1000,1111),(1137,1163),(1259,1277),(1296,1309),(1327,1338),(1384,1391),
         (1515,1523),(1904,2027),(2047,2056),(2200,2208),(2344,2489)]),
    'Client/Mode/LoginMode.cpp': (
        '6b3c45b61d10452706c73d4e1be8f7a188222c3a5260feb272a1ce855d63f8af',
        [(111, 132), (312, 324), (332, 335), (476,491), (851, 1003), (1012, 1065), (1616, 1660),
         (2065,2120),(2802, 3180), (3182, 3320), (3324, 3918)]),
    'UI/Window/WindowAncestry.cpp': ('707519448979647fac760204c92625d6f3af61749456610e99ac3ca7e31ab114', [(11,55),(73,91)]),
    'UI/Window/WindowTitlebar.cpp': ('0eef58827d78b86e28e712210caee1f8e64ac1cd56299325698cb22786d92a5a', [(8,50)]),
    'UI/Text/TextLinkInfo.cpp': ('cb0ba29f6cf62740091052fae1c42980741a28f097da8bf921c2cd47e98494ed', [(10,13),(77,103)]),
    'UI/Window/WindowBorder.cpp': ('0cdb7664e8ae1371ac769a25122376482c27c80648e0e8e76facd3dc42dc06ee', [(13,51),(70,138)]),
    'UI/Window/UIWindow.cpp': ('b003d75355c56d7659b575b6edd0ed5cd5e1c1ef993062574ac339c8778244a7',
        [(97,209),(241,317),(341,357),(379,392),(396,592),(619,786),(811,837),(841,849),(980,992),
         (1065,1080),(1116,1176),(1203,1266),(1317,1335),(1339,1468),(1516,1602),
         (1606,1636),(1707,1868),(1925,2243),(2284,2312),(2579,2628)]),
    'UI/Window/UIFrameWnd.cpp': ('bd2c555e96ddb729507b87bb61023a668ed449b770c74d8233b3e976b273ed94',
        [(74,76),(88,88),(92,92),(96,96),(123,334),(357,373),(399,456),(1218,1233)]),
    'UI/Buttons/UITextButton.cpp': ('b94a1258bfe91dc60564ffef48f88a0a8d3f2e42787162ee61baf5661e6e600c',
        [(83,90),(96,113),(117,262),(300,351),(362,391),(448,462),(482,495),(558,582),(641,669),(697,760),(820,854),
         (958,995),(1048,1061),(1160,1166),(1197,1201),(1343,1400),(1405,1456),(1514,1534),
         (1617,1633),(1653,1699),(1710,1717),(1737,1758),(1857,1895),(1940,1975),(1998,2004),
         (2014,2016),(2054,2095),(2371,2443),(2453,2489),(2524,2544),(2583,2592),(2602,2604),
         (2707,2709),(2721,2725),(2752,2762),(2855,2907),(2911,2931),(2970,3016),(3035,3054),(3060,3086),
         (3128,3165),(3342,3363),(3437,3442),(3565,3588),(3597,3658)]),
    'UI/Buttons/UIBmpRadioBtn.cpp': ('45b363bb931b8ad9f8f08983d70d9fb123987f3d5158d1b608c1ba0591c91518',[(6,11),(35,35)]),
    'UI/Navigation/UIListBoxNavi.cpp': ('daa5bf8fe0ecd019f1d3779bb5b610c6cc29dd0e891ec64cb92524f18e1bb664',[(8,26)]),
    'UI/Edit/UIEditCtrl3.cpp': ('b1a71204c52f1f9a5ef2e4fd941d4686fac25ba6bd626ba79cd384c13b4cad78',[(10,33)]),
    'UI/Buttons/UIBmpTextButton.cpp': ('26e2dba4089edbb06ee27f852f156f5ed7fe732bc5133174eae02b182522cce0',[(12,121)]),
    'UI/Login/UINewSelectCharWnd.cpp': ('cc43048b0486e68f2263dce0ed60a905917e8ffc5ff6ef2672b1edb58b62eb92',
        [(46,103),(111,111),(120,129),(133,526),(535,1230)]),
    'UI/Edit/EditViewport.cpp': ('8b20a1489bbbb8a206d33578e14baf20c79f1b29e4c4f595ae70ebf12fbd4301',[(13,67)]),
    'UI/Text/UIStaticText_LF.cpp': ('27774666b80b28c5fe6c857ee2089f802858da7201f3e7fc4087e4fa4fcf09d1',[(14,63)]),
    'UI/Text/UIStaticText.cpp': ('3f40fa1f8d13f02cec93a9f6243dada3701a59803438809714cd2883147d3794',
        [(14,264),(318,390)]),
    'UI/Dialogs/UIMessageBox.cpp': ('bd3bef849d67e0914e385196f065337f9bb5cb104469a7a78aa05912c5b7884b',
        [(125,128),(145,148),(260,263),(281,284),(306,307),(326,328),(601,643),(712,716),(730,855),(859,879),(883,924),
         (321,322),(1159,1233),(1237,1239),(1623,1633),(1649,1650),(2108,2114),(2130,2140),
         (2505,2529),(2537,2562),(2971,2989),(2997,3025),(3226,3230),(3916,3959),
         (3253,3256),(3272,3283),(3285,3297),(3299,3302),(3327,3365),(3369,3407),
         (4356,4360),(4363,4363),(4373,4385),(4400,4437),(4448,4470)]),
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
        if name.endswith('/WindowOrdering.cpp'):
            lines[204]=lines[204].removeprefix(b'__forceinline ')
        if name.endswith('/WindowDialogs.cpp'):
            # Yield only on the waiting path, after all completed-response exits.
            # Keep the native response and focus cleanup on cancellation.
            lines[282]=b'''      emscripten_sleep(16);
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
        if name.endswith('/WindowFrameUpdate.cpp'):
            lines[12:23]=[b'  if (!browsers.empty()) throw std::runtime_error("Unsupported embedded browser");\n']+[b'\n']*10
        if name.endswith('/WindowMouseHit.cpp'):
            lines[436:443]=[b'  if (!browsers.empty()) throw std::runtime_error("Unsupported embedded browser");\n']+[b'\n']*6
        if name.endswith('/UIWindow.cpp'):
            lines[2291:2311]=[b'''  if (extent<=width) return text;
  return fitLabel(text,width,g_textCodePage,[&](const char* label) {
    return this->TextWidth(label,0,0,12,0,0);
  });
''']+[b'\n']*19
            # The Windows text alignment flags are not CSS alignment values.
            lines[1371]=b'  case 2: // TA_RIGHT\n'
            lines[1374]=b'  case 6: // TA_CENTER\n'
            # Validate the entire color token before reading its six digits.
            lines[1412:1418]=[b'''      if (web::colorToken({current,size_t(end-current)})) {
        ParseColorCode(current,color);
''']+[b'\n']*5
            lines[1726:1731]=[b'      if (web::colorToken({current,size_t(end-current)})) {\n']+[b'\n']*4
            lines[2204:2210]=[b'''      if (web::colorToken({current,size_t(end-current)})) {
        colorCode.assign(current+1,6);
''']+[b'\n']*5
            for i in (1734,2174):
                lines[i]=lines[i].replace(b'current[1]',b'current[0]').replace(b'current[2]',b'current[1]')
            for i in (1423,1739,2219):
                lines[i]=lines[i].replace(b'CharNextExA(static_cast<WORD>(g_textCodePage), current, 0)',
                                          b'g_serverLanguage->NextChar(current,int(end-current))')
            # Keep byte offsets in the original encoding. A glyph wider than
            # an empty row must still consume one complete character.
            for first,last in [(1218,1251),(1606,1636)]:
                for i in range(first-1,last):
                    lines[i]=lines[i].replace(b'marker && *marker',b'end-marker>=3')
                    for cursor in (b'current',b'text'):
                        call=b'CharNextExA(static_cast<WORD>(g_textCodePage), '+cursor+b', 0)'
                        lines[i]=lines[i].replace(call,b'end-'+cursor+b'==1 ? end : std::clamp('+call+b','+cursor+b'+1,end)')
            lines[1945:1953]=[b'      static std::string truncated; truncated.assign(text,bytes);\n']+[b'\n']*7
            lines[1976]=b'      const char* end=text+length;\n'
            lines[1987]=b"            if (current<end && *current=='\\n') ++bytes;\n"
            lines[1991]=b'        if (lineWidth>width && bytes>characterBytes) {\n'
            lines[1998:2008]=[b'        lines->emplace_back(start,bytes); breaks->push_back(newline);\n']+[b'\n']*9
            lines[2044]=b'    const char* end=text+bytes;\n'
            lines[2072:2099]=[b'''      if (web::colorToken({glyphStart,size_t(end-glyphStart)})) {
        extent-=this->TextWidth("^000000",7,0,12,0,0);
      }
''']+[b'\n']*26
            lines[2115]=b'      if (extent>width && previous>0) {\n'
            lines[2125:2140]=[b'''    if (newline && count==1) lines.emplace_back(" ");
    else lines.emplace_back(begin,count-int(newline));
''']+[b'\n']*14
            # Malformed markup must not leave the original find loop stalled.
            lines[1786]=b'    if (close == -1) return source;\n'
            lines[1844:1866]=[b'''    return fitLabel(display, width, g_textCodePage, [&](const char* label) {
      return this->TextWidth(label, 0, family, height, bold, 0);
    });
''']+[b'\n']*21
        if name.endswith('/UITextButton.cpp'):
            lines[561]=lines[561].replace(b'index != -1',b'static_cast<size_t>(index)<balloonTexts.size()')
            # Radio labels use UIWindow text methods, never the desktop cache local.
            lines[2388]=b'\n'
            lines[2880]+=b'  if (lineHeight<=0) return;\n'
        if name.endswith('/UINewSelectCharWnd.cpp'):
            # Registry CURSLOT is a numeric preference, not an account identifier.
            lines[133:153]=[b'''  const int slot=loadLoginIndex("CURSLOT",m_totalSlots,0);
  m_page=slot/m_slotsPerPage;
  m_pageSlot=slot%m_slotsPerPage;
''']+[b'\n']*19
            lines[1222:1229]=[b'  saveLoginIndex("CURSLOT",m_slotsPerPage*m_page+m_pageSlot);\n']+[b'\n']*6
            for i,line in enumerate(lines):
                for dest in (b'pageText',b'message',b'text'):
                    line=line.replace(b'std::sprintf('+dest+b',',b'std::snprintf('+dest+b',sizeof('+dest+b'),')
                lines[i]=line
            # Keep ownership local until all three allocations succeed.
            lines[91:94]=[b'''  auto infos=std::make_unique<CharSlotInfo[]>(m_totalSlots);
  auto status=std::make_unique<char[]>(m_totalSlots);
  auto shorts=std::make_unique<short[]>(m_totalSlots);
  m_charSlotInfos=infos.release();
  m_slotStatus=status.release();
  m_slotShorts=shorts.release();
''',b'\n',b'\n']
            lines[102]=b'''UINewSelectCharWnd::~UINewSelectCharWnd() {
  delete[] m_charSlotInfos;
  delete[] m_slotStatus;
  delete[] m_slotShorts;
}
'''
        if name.endswith('/UIScrollBarNavi.cpp'):
            lines[13]=b'  if (maximum<=0 || arrowLength<=0) {\n'
            lines[34]+=b'    if (!thumbUp || !thumbMiddle || !thumbDown) return;\n'
        if name.endswith('/UIEditCtrl3.cpp'):
            lines[9]+=b'  if (lineHeight<=0 || !scrollBar) return;\n'
        if name.endswith('/EditViewport.cpp'):
            # Never measure stale bytes after a selection replacement.
            lines[16]+=b'  this->firstVisible=std::clamp(this->firstVisible,0,int(this->text.size()));\n'
            for i in (20,21):
                lines[i]=lines[i].replace(b'std::min(',b'std::min<std::uint32_t>(')
        if name.endswith('/UIStaticText.cpp'):
            # Both paths truncate in the display encoding; only one uses bold.
            for start,end,bold in [(119,138,b'this->bold'),(160,175,b'0')]:
                lines[start:end]=[b'''      this->text=fitLabel(this->text,this->geometry.width,g_textCodePage,[&](const char* label) {
        return this->TextWidth(label,0,this->fontFamily,this->fontHeight,'''+bold+b''',0);
      });
''']+[b'\n']*(end-start-1)
        if name.endswith('/ColoredText.cpp'):
            # Never index the color tables with truncated or non-hex input.
            lines[36:50]=[b'    if (web::colorToken({current,size_t(end-current)})) return current;\n']+[b'\n']*13
            for number in (98,342):
                lines[number-1]=b'    if (web::colorToken({current,size_t(end-current)})) current=ParseColorCode(current,color);\n'
            for number in (103,347,383):
                lines[number-1]=b'    if (end-marker>=3) {\n'
            lines[375]=b'    if (web::colorToken({text,size_t(end-text)})) {\n'
        if name.endswith('/TextLinkInfo.cpp'):
            lines[94]=b'      return source;\n'
        if name.endswith('/WindowBorder.cpp'):
            lines[121]=b'  if (middle && middle->image.width > 0) {\n'
        if name.endswith('/WindowTitlebar.cpp'):
            lines[28]=b'  if (middle && middle->image.width > 0) {\n'
        if name.endswith('/UIWindow.cpp'):
            # Worker rendering uses the base renderer's typed submission path.
            lines[1455]=lines[1455].replace(b'static_cast<CRendererDX9*>(g_renderer)',b'g_renderer')
        if name.endswith('/UIFrameWnd.cpp'):
            # Native drag rejection uses physical framebuffer dimensions.
            lines=[line.replace(b'g_configuredScreenWidth',b'g_renderer->viewport.width').replace(
                b'g_configuredScreenHeight',b'g_renderer->viewport.height') for line in lines]
        if name.endswith('/UIMessageBox.cpp'):
            # The replay picker is exclusive to the desktop launcher.
            lines[3940]=b'    if (ids[i] == ID_SELECT_REPLAY) {\n'
            lines[2973]=b'    if (m_selectedServer<0 || m_selectedServer>=m_serverList->LineCount()) m_selectedServer=0;\n'+lines[2973]
            # No desktop registry, remembered IDs or external signup launch in
            # the browser profile. Leave account submission to the native mode.
            lines[1237]=b'  this->saveId=0; this->savedAccounts.clear(); this->accountListOpen=0;\n'
            lines[4436]=b'''  this->StoreInfo();
  this->idPlaceholder=false;
  this->idEdit->SetText("");
  this->passwordEdit->SetText("");
'''
            lines[3274]=lines[3274].replace(b'if (',b'if (!idPlaceholder && !passwordPlaceholder && ')
            # Only desktop relaunch and unsupported SSO consume this extra ID copy.
            lines[3276]=b'\n'
            # The worker may resume after the entire OTP interval has elapsed.
            lines[2135]=b'  const int remaining=otpRemaining(timeGetTime(),login->otpStarted);\n'
            lines[713]=b'  formatCountdown(text, this->format, this->remaining);\n'
        if name.endswith('/LoginMode.cpp'):
            for number,old,new in (
                    (2905,b'= argument1;',b'= argument1 == LOGIN_STATE_CONNECT_AGENCY && usePlainAccountLogin() ? LOGIN_STATE_CONNECT_ACCOUNT_SERVER : argument1;'),
                    (3596,b'if (g_serviceType != ServiceKorea &&',b'if (usePlainAccountLogin() || g_serviceType != ServiceKorea &&')):
                if lines[number-1].count(old)!=1: raise ValueError(f'Unexpected native login code at {path}:{number}')
                lines[number-1]=lines[number-1].replace(old,new)
        # Native narrow literals use CP949. Octal escapes have a fixed width.
        for i in {'UI/Window/UIWindowMgr.cpp':range(2343,2489), 'Client/Mode/LoginMode.cpp':range(3323,3918),
                  'UI/Login/UINewSelectCharWnd.cpp':range(132,1230),
                  'UI/Lists/UIComboBoxEx.cpp':range(18,335),
                  'UI/Window/WindowTitlebar.cpp':range(7,50),'UI/Window/WindowBorder.cpp':range(69,138),
                  'UI/Window/UIFrameWnd.cpp':range(283,456),
                  'UI/Navigation/UIScrollBarNavi.cpp':range(6,60),
                  'UI/Buttons/UITextButton.cpp':(*range(2053,2095),*range(2452,2489),*range(2582,2592),*range(3034,3054),*range(3127,3165),*range(3341,3363),*range(3564,3658)),
                  'UI/Dialogs/UIMessageBox.cpp':(*range(600,643),*range(1158,1233),*range(2970,3025),*range(3252,3407),*range(3915,3959),*range(4355,4470))}.get(name,()):
            if not lines[i].isascii():
                lines[i]=b''.join(bytes([b]) if b<128 else b'\\%03o'%b for b in lines[i].decode().encode('cp949'))
        for start, end in ranges:
            chunks.append(f'#line {start} "{path}"\n'.encode())
            # Backend selection itself needs the native session ABI. Keep the
            # declaration, not a substitute backend or a synthetic session.
            if name.endswith('DCSurface.h') and start == 49:
                chunks.append(b'  static int PreferredBackend();\n')
            if name.endswith('/LoginMode.cpp') and start==111:
                chunks.extend(lines[start-1:end])
                chunks.append(b'#pragma pack(pop)\n')
            elif name.endswith('/LoginMode.cpp') and start==3324:
                # A browser cannot supply workstation address information. Refuse
                # these native-only flows instead of sending the desktop fallback.
                chunks.extend(lines[start-1:3612])
                chunks.append(b'        throw std::runtime_error("Stove requires an approved browser identity provider");\n')
                chunks.append(lines[3632])
                chunks.append(b'        throw std::runtime_error("SSO requires an approved browser identity provider");\n')
                chunks.extend(lines[3654:end])
            else:
                chunks.extend(lines[start - 1:end])
            chunks.append(b'\n')
    if pins != snapshot():
        raise RuntimeError('Source drift')
    out = BUILD / 'modes'
    out.mkdir(exist_ok=True)
    header=ROOT/'upstream/rodecomp/Source/Utility/Cipher/AES.h'
    data=header.read_bytes()
    if sha256(data).hexdigest()!='fee444ca586421ec53291e1687a71bc32a4ca8eb00f372d3777948d5aaa8644b':
        raise ValueError('Review native exception constructors')
    adapted=out/'Utility/Cipher/AES.h'
    adapted.parent.mkdir(parents=True,exist_ok=True)
    adapted.write_bytes(data.replace(b'#include <exception>',b'#include <stdexcept>').replace(b'throw std::exception(',b'throw std::runtime_error('))
    (out / 'LoginFrame.inc').write_bytes(b''.join(chunks))
    save(out / 'login-origins.json', dict(inputs=pins, sources=SOURCES))


if __name__ == '__main__':
    main()
