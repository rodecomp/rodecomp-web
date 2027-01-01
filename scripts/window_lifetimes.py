"""Adapt complete native window units whose desktop calls need browser services."""
from hashlib import sha256
import re
import mode_factory
import mode_game
import mode_language
import mode_login
import mode_navigation
import mode_resources
import mode_session
import mode_windows
import modes
from sandbox import ROOT, BUILD
from session_headers import LIBRARY_COPY, native_includes
from structural import CPP, Parser
from window_units import C_UNITS, CRT_UNITS, SERIAL_UNITS, WINDOW_UNITS


# Complete units: source digest, then exact replacements that must each match once.
# Text written to fixed arrays is bounded in all of them.
ADAPTED_UNITS={
    'UI/CashShop/UIMileageWnd.cpp':('24b98c6a0cb90ed3c6d601cfa375bbf2ffb06ef68d1288c52117bcbd903e7253',((b'std::max(3600 - c, 0)',b'std::max<int>(3600 - c, 0)'),)),
    'UI/Text/UITextViewer.cpp':('002ff8e7ace1366743dc5b1db0207d5e172b0075238fa3d7f06bd594aa8bc41c',((b'std::min(static_cast<unsigned>(limit)',b'std::min<std::size_t>(static_cast<unsigned>(limit)'),)),
    'UI/Lists/UIListBox.cpp':('5775b0e0dd08d209595971271c84248ec95cdc68a538d8f0fa6df78546113c7a',(
        (b'    std::strcpy(copy, lines[index].c_str());\n',b'    web::copyText(copy, length + 1, lines[index].c_str());\n'),
        (b'    std::strcpy(line, lines[index].c_str());\n',b'    web::copyText(line, length + 1, lines[index].c_str());\n'),
        (b'    if (line[length - 2] == ',b'    if (length > 1 && line[length - 2] == '),
        (b'    std::sprintf(buffer, "%s%s", prefix, line);\n',b'    std::snprintf(buffer, std::strlen(line) + std::strlen(prefix) + 1, "%s%s", prefix, line);\n'),
       (b'std::min(static_cast<unsigned>(limit)',b'std::min<std::size_t>(static_cast<unsigned>(limit)'),)),
    'UI/Lists/UIChatHisBox.cpp':('0db4d7a32fdc878748efd3d09a59a837147d6bbfeb8dabf8c657c18105fea284',((b'std::min(\n',b'std::min<std::size_t>(\n',2),)),
    # A header declares this function for all units.
    'UI/Items/UIChangeMaterialWnd.cpp':('94abf8bfa6f48bdf4296c54708a4d2199ec15c5b5e3d9c6e7bfd94c6d104a3eb',((b'static std::string ItemDisplayName(int id) {',b'std::string ItemDisplayName(int id) {'),)),
    # platform/mode_connection.cpp closes the connection.
    'Client/Session/SessionState.cpp':('973fbbdab57849e5835f8643a1be70019c30303ab36f590fc689eda1d0166d8a',(
        (b'#include "Client/Session/Session.h"\n',b'#include "Client/Session/Session.h"\n#include <xtimec.h>\n#line 2\n'),(880,892,b''))),
    'Contents/Effects/Skills/CloudKillEffect.cpp':('df406dfd02bffb0cc06eb0b017c8f38fff80a2644577be4d5872f2a618a2b3cd',((b'using AllocListSpriteNode = std::allocator<std::_List_node<CSpriteParticle*, void*>>;\n',b'\n'),)),
    'Contents/Navigation/WorldNavigation.cpp':('05bdd17856af59eeaf9757868c3e9d531784243fc3f3322ec92ea6a6c281b823',()),
    'UI/Window/UIImageTextButtonControl.cpp':('9ce44b9943f962b8841187cc1d04f214023bfc5daa80f399b8692d84e023561b',()),
    'UI/Quest/UIQuestDisplay.cpp':('8e355881e21cccd246300d6d3500f131d6bf968c006706e550a0bbbf40b12e92',()),
    'UI/Party/UISeekPartyListWnd.cpp':('51f1f5f41815f2fc22879b77eb8c0e9f43fadd08595ba2cdd85099c94ecf2a6c',()),
    'Render/Primitives/UIRPData.cpp':('85f708aa13b811b5ffcdd4ab3d01bc2a2a18e8aebe0832ed4c4b5f6e1778b7ef',()),
    'Contents/Models/ModelNode.cpp':('24bf1a745f09f9d1d154dc662e7f4b86f327b561740d587cfdfa1625def017c3',()),
    'Contents/Map/TownInfoMgr.cpp':('270fe300a7fcf34cabdd6c39ae408e54f8fd0742051fab66c68043e2cfcbc868',()),
    'Contents/Quest/RenewQuestMgr.cpp':('157803ab5f8d5ec0cd0c1ee17eb72f6477e381479d46c77c3bc57ec9edf1aebf',()),
    'Contents/Party/PartyBookingMgr.cpp':('374e4f7e3fb19c4f8022434d03c6a99cc0cf4c09d9c26f843dcde32c15fe7aee',()),
    'Contents/Map/MapSkyMgr.cpp':('bf41d597a6ea0fbc246acbea9f291dbe73958fc0f33a0870d9902c3c556eb9e5',()),
    'Contents/Jobs/JobNames.cpp':('2d04c5d9a71fda5a01cc9d703b443b53c23cf5e3c53f80ed339fbc9b62850fb9',()),
    'Contents/Guild/GuildInfo.cpp':('eb64ff3439e6a0044bd7c6f4ad5f79964b9a060c18d9f96419524368cfc2e2a2',()),
    'Contents/RuneSystem/RuneSystem.cpp':('303701cddf5baf697d4d1379eb5d4740e3ed132d6e8586b2a652ebdd07132189',()),
    'Contents/Repute/ReputeMgr.cpp':('ccfe9650d009d9bb5da5b3634922d2a22ad1bf1bd7f23760743462d8b29b1f03',()),
    'Contents/Events/CheckAttendanceMgr.cpp':('f53bdb417c445c41dfb1156071ec190861d3364c0ccd744564b4d91e9e868d99',()),
    'Contents/Effects/Core/EffectLists.cpp':('2e5d6e78bb8a526af1205836b05575e0f714be4ecb138a83b0f533a8a163247c',()),
    'UI/GameSettings/GameSettingsUI.cpp':('afa74b808920adb4398c4c313c809ba3f2ae1067af7c4c000fe785f9bc0e594a',()),
    'Resource/Models/AnimatedModelResource.cpp':('a8b415c425595733f3aa881c132ed9227a0d101f2cb4d21ffcac7e86665148a6',()),
    'UI/Window/UIControl.cpp':('9c2f18f91e3bf8ca55b7bd9398b5080185becd227c0481d7c5a67be66bcecf69',()),
    'UI/Window/FrameSkin.cpp':('9a4888a658390fd777e6b913278acc3209322eff6be6f09d0c2d8f7e96f4798b',()),
    'UI/Cooldowns/CooldownOwner.cpp':('4ecb26401a9403b9e2dbf12691941031fdd29dfb2de875087eca8abfee4f3a2a',()),
    'Contents/Effects/EffectResourceSwitcher.cpp':('52d883c1bafc683f0d9be6c2c3fc7ebc971c53b3ccda7330c93bb656c7e6be98',()),
    'Contents/Messenger/UIDragMiniPartyWnd.cpp':('e123d1913e430e7e0f06c83d8d998ae4f3b4c6cb55c1985ff109ce9fb3d0199a',()),
    'UI/Window/UIRegisterMgr.cpp':('39bfa04c0882682f05b4bda196521a1691b302135c348f7cc85de5b7ae401371',()),
    'UI/GameSettings/UIHotkeyGuideWnd.cpp':('70e512cc97c9364e386a0f979953384732dccb614d37c2a889a014732f63027d',()),
    'Contents/CashEmotion/CashEmotionActions.cpp':('f9a77f871202e04857877f2364a2202a1b88f82f85c7a318b68e87c368f299e1',()),
    'UI/Chat/UIChatRoomTitle.cpp':('cf29b6834b7304376aca82e718de2b8c72c5b897e49f6f742e61aa5f6fc28750',()),
    'UI/Navigation/UINavigationWnd.cpp':('009afdd13e5a635c66bf46b39c8da8f549f0e1b08abc3e61240f36022dc9da80',()),
    # This layout check describes the 32-bit Windows build only.
    'UI/Shortcuts/ShortcutCooldowns.cpp':('1dd940dcabe217b4b6aba2fe68dd073bd27b1c2523a90cc73c7d54b87f4f1d42',(
        (b'  static_assert(offsetof(UIRoMapWnd, m_kafraBounds) == 0x218);',b''),)),
    'UI/Edit/UIEditBoxEx.cpp':('0d2529afe064b427ecdde84e09cbaacd820292934a9a1639cdf4f07bf661c201',(
        (b'std::clamp(this->scrollPosition + a,',b'std::clamp<int>(this->scrollPosition + a,'),)),
    'UI/Guild/UIGuildWnd.cpp':('8ce4c584b32ced21602357fc947ebeb3e5af25206523b157350f54e216e15263',(
        (b'request = {g_guildInfo.m_guildId, target.accountId',
         b'request = {static_cast<std::uint32_t>(g_guildInfo.m_guildId), target.accountId'),)),
    'UI/Achievement/UIAchWnd.cpp':('5916fd11c5a839184f40b5963a376af23ae45098318ab9d38057212c8e225330',(
        (b'std::min(static_cast<unsigned>(viewer->geometry.height + first)',
         b'std::min<std::size_t>(static_cast<unsigned>(viewer->geometry.height + first)'),
        (b'std::min(static_cast<unsigned>(viewer->geometry.height / viewer->lineHeight',
         b'std::min<std::size_t>(static_cast<unsigned>(viewer->geometry.height / viewer->lineHeight'))),
    'UI/RuneSystem/UIRuneSystemWnd.cpp':('ca7e18ab9bdbe09dc7960d56a1f769ae1dcb04eb0f5725a660f602ba59643e2d',(
        (b'std::max(argument1 - this->visible, 0)',b'std::max<int>(argument1 - this->visible, 0)'),)),
    'Contents/Tables/ForbiddenWords.cpp':('40096594785537016baaf872fdc641147df4f62c3e776d27a0f15fdebef783e5',(
        (b'#include <mbstring.h>',b''),)),
    'Contents/Items/EnchantMgr.cpp':('9dd83b07d423f8b3f72b7e85166537c887eebec1591d3582f99cb66c32c99e67',(
        (b'using TreeNodeEnchantRandomUpgradeInfo = std::_Tree_node<std::pair<int const, EnchantRandomUpgradeInfo>, void*>;',b''),
        (b'using AllocTreeNodeEnchantRandomUpgradeInfo = std::allocator<TreeNodeEnchantRandomUpgradeInfo>;',b''))),
    'Contents/CashEmotion/CashEmotionMgr.cpp':('07d4151c34a54bc5af411c00fd87c1d4f808662e03f1a727e2e35e6e405c4f2a',()),
    'UI/CashEmotion/UICashEmotionWnd.cpp':('960ffb5a9175b7e357673a98429c0b233deda0d2ccd6fc982b7f8b6e6ea76c59',()),
    'Utility/Cipher/Rijndael.cpp':('b84a31a831e619a7f37659ad5fe65589ccf3a0a67e1ae22386d043a5296b1369',()),
    'Utility/Math/ClientAngles.cpp':('302de04881c8c9f7f72f9355ccc9187d813bac6abcd1daf42a376ea0256aab57',()),
    'Contents/Skills/GraffiSkill.cpp':('1630fc4465a746cdf2d0a3c4346f7cbef6be2a95979bf7ebd328c85df795bb7b',()),
    'Resource/World/WorldResource.cpp':('a74f84e41ceeb8e36c01eca6c2b4f24e2897cf441d2724d2119c602c9450b193',()),
    'Contents/Effects/Particles/Particle.cpp':('22d02b0df8b9fe00b85966707d941aa5a9f2b89a514b0176ddf9ec54e94ae5ee',(
        (b'_splitpath(name.c_str(), nullptr, directory, nullptr, nullptr)',b'web::copyDirectory(directory, name)'),)),
    'Contents/Schedule/EmotionSchedule.cpp':('18d71f2068b89750912d9b70fb9dee953d7ca6cd7fba8fcaf99ebe1bcae9ea59',()),
    'UI/CashShop/UICashShopWnd.cpp':('b41655571bc8c8f9b9f1db8be897ad7f89e89c587b491a59b2ad002b9e60b9fb',(
        (b'_countof(tooltips)',b'std::size(tooltips)'),
        (b'reinterpret_cast<LPBYTE>(',b'reinterpret_cast<BYTE*>('))),
    # A server-supplied name must never be used as the format.
    'Client/Mode/GameModeHandlers.cpp':('399347fcb8c8b1814d9dd4acd36e4f403f3a705c016894d943b71d66e1dd1afc',(
        (b'char* name = g_session.m_homunName;',b'auto& name = g_session.m_homunName;',2),
        (b'std::sprintf(name, packet->name);',b'web::copyText(name, sizeof(packet->name) + 1, packet->name);',2))),
    'Client/Mode/GameModePackets.cpp':('91ecab4898bd43d33f386b3e9cc3bf0c912fbe34aa104ef061f5d8f8436dac6e',(
        (b'#include "Client/Mode/GameModeEnums.h"\n',b'#include "Client/Mode/GameModeEnums.h"\n#include <xtimec.h>\n#line 2\n'),
        (b'!std::_Traits_equal<std::char_traits<char>>(memberMap.data(), memberMap.size(), currentMap.data(), currentMap.size())',b'memberMap != currentMap',2),
        (b'    g_forbiddenWords.Mask(name, &(std::string&)std::string(""));\n',b'    std::string replacement; g_forbiddenWords.Mask(name, &replacement);\n',2),
        # A trailing lead byte must not step over the terminator.
        (b'if (IsDBCSLeadByte(*cursor)) {',b'if (IsDBCSLeadByte(*cursor) && cursor[1]) {'),
        (b'sprintf(reinterpret_cast<char *>(window->m_petName), packet->name);',
         b'web::copyText(reinterpret_cast<char *>(window->m_petName), sizeof(window->m_petName), packet->name);'))),
    # The desktop unit includes ATL without using it.
    'Client/Mode/GameModeNotices.cpp':('466453031f731b7a29a518f56f236400fe183e8b858f28b9653e3308c2735f3f',(
        (b'#include "Client/Mode/GameModeEnums.h"\n',b'#include "Client/Mode/GameModeEnums.h"\n#include <xtimec.h>\n#line 2\n'),
        (b'std::strcpy(reinterpret_cast<char*>(item.recordName)',
         b'std::strcpy(reinterpret_cast<char (&)[sizeof(item.recordName)]>(item.recordName)',2),
        (b'std::strcpy(reinterpret_cast<char*>(item.recordDate)',
         b'std::strcpy(reinterpret_cast<char (&)[sizeof(item.recordDate)]>(item.recordDate)',2))),
    # Virtual methods come from mode_game.py. Web addresses go through the page, which may refuse them.
    'Client/Mode/GameMode.cpp':('e2c243aa38e991dcac1ee1329644a868ba377b48a9773c9667273a85fec0604d',(
        # Only the extracted message handler uses these copies.
        (1687,1731,b''),
        # The log lives in the client directory; read back what was written there.
        (11263,11270,b'  int size = 0;\n  web::copyText(path, name);\n'),
        (11273,11273,b'  if (file.Open(path, 0, false, false)) {\n'),
        (b'#include "Client/Browser/WebBrowser.h"\n',b'#include <shellapi.h>\n'),
        # The native actor would use a model that never loaded when the content lacks its file.
        (b'if (std::strstr(jobName, ".gr2") != nullptr) {',
         b'bool ResourceExists(const char*, bool); if (std::strstr(jobName, ".gr2") != nullptr && ResourceExists((std::string("model\\\\3dmob\\\\") + jobName).c_str(), false)) {'),
        (b'std::sprintf(directory, "%s\\\\Chat", g_applicationDirectory);',
         b'std::snprintf(directory, 2048, "%s\\\\Chat", g_applicationDirectory);',2),
        # Nothing calls this registration of the installation folder.
        (8022,8034,b''),
        (b'''      GetCurrentDirectoryA(sizeof(path), path);
      char* data = std::strstr(path, "\\\\data");
      if (data) {
        std::memcpy(path, path, data - path);
      }
      std::strcat(path, "\\\\TraceAI.txt");
''',b'      std::strcpy(path, "TraceAI.txt");\n\n\n\n\n\n'),
        (b'''    CWebBrowser* browser = g_windowMgr.activeBrowser;
    if (browser) {
      browser->ShowAddressBar(browser->addressBarVisible == 0);
    }
''',b'\n\n\n\n'),
        (b'''    CWebBrowser* browser = g_windowMgr.EnsureSharedBrowser(g_renderer->viewport.width, g_renderer->viewport.height);
    if (browser) {
      browser->Navigate(parts[0].c_str());
    }
''',b'    ShellExecuteA(hWnd, "open", parts[0].c_str(), nullptr, nullptr, SW_SHOWNORMAL);\n\n\n\n'))),
    # Browsers cannot install the remote EOT fonts; the text service picks its own.
    'Contents/Messenger/ClientMessenger.cpp':('a8e02d6235ac126070cd39ce175e0689e2b328e3f56f52c845eb3f8d86c1054d',(
        (b'#include "Render/Text/EmbedFont.h"\n',b'\n'),
        (b'''template <>
__forceinline auto count_digits<3, unsigned __int64>(unsigned __int64 n) -> int {
  int num_digits = 0;
  do {
    ++num_digits;
  } while ((n >>= 3) != 0);
  return num_digits;
}
''',b'\n'*8),
        (b'sprintf(g_session.m_mercenaryName, packet->name);',
         b'web::copyText(g_session.m_mercenaryName, sizeof(packet->name) + 1, packet->name);'),
        (b'    InitEmbedFont();\n    SetEmbedFontRootUrl("http://www.ragnarok.co.kr");\n',b'\n\n'),
        *((b'    LoadEmbedFont(&g_embedFontFiles, "Rix'+name+b'_10.eot", 0);\n',b'\n') for name in
          (b'Squirrel',b'Loveangel',b'NHCgogo',b'Diary',b'MiniHeart',b'Freshman',b'Kid',b'Magic',b'JJangu')))),
    # The rest of these units is already extracted by mode_session.py or modes.py.
    'Contents/Skills/SkillActionInfo.cpp':('05d96893fdf39b171828dc70b905340f59ec93bd5b41ae8209862994b15a1d2a',()),
    'Contents/Actors/Resources/RobeResources.cpp':('a4b06490f46ed7e29a32582596c0f53ad7d0205d1f339186dbb9ddf55a72e2ad',()),
    'Contents/Navigation/NpcLocationRadius.cpp':('1730dcddc370a039a432a70e6acaa98e3a4a024bef5e9b082a312c7b82e0c51d',()),
    'Contents/Pet/PetStrings.cpp':('daf65f00fe6e7e7c63a72b78bfcd7a4e6eb1493c9e4ee99dd2f76245251de131',()),
    # The native decoders trust their input; mode_images.h rejects files that would leave it.
    'Resource/Bitmap/BitmapImage.cpp':('f1b4bb6060bd4a1965265e228464ce0bf1901bb71d0a51884364308a3962cdf4',(
        (b'#include <windows.h>\n',b'#include "mode_images.h"\n'),
        (b'DecodeBitmap(const void* input, int, bool iconOnly) {',b'DecodeBitmap(const void* input, int size, bool iconOnly) {'),
        (b'  const auto* data = static_cast<const unsigned char*>(input);\n',
         b'  if (!web::validBitmap(input, size)) return false; const auto* data = static_cast<const unsigned char*>(input);\n'),
        (b'DecodeTga(const void* input, int) {',b'DecodeTga(const void* input, int size) {'),
        (b'  const auto* source = static_cast<const unsigned char*>(input);\n',
         b'  if (!web::validTga(input, size)) return false; const auto* source = static_cast<const unsigned char*>(input);\n'))),
    # The native function reads uninitialized pixels after a failed header.
    'Resource/Bitmap/BitmapImageJpeg.cpp':('c7e33a2f36a34e2c69e8c0a4bdfd60f6aa8a664f33e57aed70f05deaf70bca29',(
        (b'      this->image.pixels = nullptr;\n      return false;\n    }\n  }\n',
         b'      this->image.pixels = nullptr;\n      ijlFree(&properties); return false;\n    }\n  } else { ijlFree(&properties); return false; }\n'),)),
    'Resource/Bitmap/BitmapImagePng.cpp':('fed39184a469429f5eb7877592d911e2c66707cec15f475d89812948e6557242',(
        (b'  if (data) {\n',b'  if (data && bytes >= 8) {\n'),
        (b'    *_errno() = 22;\n    _invalid_parameter_noinfo();\n',b'    return false;\n\n'),
        (b'    static_cast<std::istream*>(png_get_io_ptr(png))->read(reinterpret_cast<char*>(output), bytes);\n',
         b'    if (!static_cast<std::istream*>(png_get_io_ptr(png))->read(reinterpret_cast<char*>(output), bytes)) png_error(png, "Truncated PNG");\n'),
        (b'  const unsigned colorType = png_get_color_type(png, info);\n',
         b'  if (static_cast<std::int64_t>(this->image.width) * this->image.height > 16777216) png_error(png, "PNG too large");'
         b' const unsigned colorType = png_get_color_type(png, info);\n'))),
    'Resource/Sprites/ImfLayerIndex.cpp':('c0bf0911b9f7d563637f3c374a91826f296e5d0b66c1d8701d7971d83b292fce',()),
    'Contents/Emblems/EmblemCacheRaw.cpp':('412c96d685ab3cee9f469e5eb8cdca3c8eb75b28c1918b78f39ebe058e6b8108',()),
    # A missing notice has no text, and the line table has a fixed size.
    'UI/Dialogs/UINoticeWnd.cpp':('1818c40521d475deab432901a565cdfd2653232a81162220206be6495679455c',(
        (b'  std::fseek(file, 0, SEEK_END);\n',b'  if (!file) return; std::fseek(file, 0, SEEK_END);\n'),
        (b'      if (end != 0) {\n',b'      if (end != 0 || lineCount >= 9999) {\n'))),
    'Contents/Messenger/EquipmentProperties.cpp':('39ecb1e770eb9086351bfab5ded44c2a5b3069cb0550ccb291717840415bd74e',()),
    'Contents/Messenger/EquipmentPropertyStore.cpp':('2e1e6874ea7da8d5dc6353d77f7fd5890a7635429a5d15c855f18d5e0607045f',()),
    # The rest of these units is already extracted.
    'Contents/Items/ItemLink.cpp':('51198b91faaaad8ec91b4834ece31eec4dcd8630469a3a71e32c61dea3fd2236',()),
    'Contents/Actors/GroundScope.cpp':('801fadf8d1488a4690da403060d0e0bcecc493bbbedd6fae98b6dc5004f75d74',()),
    'Contents/Sprites/SpriteLayerDepth.cpp':('927c74b218ec3aeb77e61b76d3f95fd3712a26deffd3d497125fd9976aaca95e',()),
    'UI/Window/FrameFocus.cpp':('06db7e70a3f34b7c6c29e2c4906fa44ffba5f9cfa06d5788b14f3aeccd9ef4cc',()),
    # Names are text, never formats, and may fill their packet field.
    'Network/Packets/ActorNamePacket.cpp':('9d53c9b7d0a9b10621050f86f8a34f4bbcad7fc47583f0ce44789fd8bbe89806',(
        (b'std::sprintf(g_session.petName, packet->name);',
         b'web::copyText(g_session.petName, sizeof(packet->name) + 1, packet->name);'),
        (b'window->nameEdit->SetText(packet->name);',b'window->nameEdit->SetText(g_session.petName);'))),
    # Every caller of the speech functions passes 256-byte buffers.
    'Contents/Monster/EnemyMonsterTalk.cpp':('2108ea4cdec51cccbb2a5d5576332d11a1bddade8a28ee18f8f75257222ad9dc',(
        (b'std::sprintf(text, "");',b"*text = '\\0';"),
        (b'std::sprintf(line, talks[std::rand() % count]);',b'std::strcpy(line, talks[std::rand() % count]);'))),
    'Contents/Pet/PetTalk.cpp':('6335ecf0b475ee13fd8603536b9dd9e694c5ed91b86e99ea565508e2f8b2419c',(
        (b'std::strcpy(text, talks[std::rand() % count]);',b'web::copyText(text, 256, talks[std::rand() % count]);'),)),
    # The input text may start one byte into its buffer.
    'Contents/Monster/MonsterSpeech.cpp':('07d13c0096cbed5539df17df1eda66d5a1279df8e0082a9dddebcf77fdd6ef5b',(
        (b'std::sprintf(output, text);',b'web::copyText(output, 256, text);'),
        (b'std::strcpy(output, monsterSpeechReplacements[index + monsterSpeechReplacementCount]);',
         b'web::copyText(output, start + 256 - output, monsterSpeechReplacements[index + monsterSpeechReplacementCount]);'
         b' length = static_cast<int>(std::strlen(output));'),
        (b'text = text + length + offset;',b'if (static_cast<std::size_t>(length + offset) < std::strlen(text))'),
        (b'std::strcat(output, text);',
         b'  web::copyText(output + length, start + 256 - output - length, text + length + offset);'),
        (b'text = text - length - offset;',b''),
        (b'std::sprintf(text, "%s : ",',b'std::snprintf(text, 255, "%s : ",',2),
        (b'std::strcpy(output, "");',b"*output = '\\0';"),
        (b'std::strcat(text, output);',b'web::copyText(text + std::strlen(text), 255 - std::strlen(text), output);'),
        (b'std::strcpy(output, text);',b'web::copyText(output, 256, text);'))),
    'UI/Chat/UINewChatWnd.cpp':('33bae8cf4a1c521bc6d6bfb16d12c28962b472d5442af941f36d702b9b6320fa',()),
    'UI/Shortcuts/ShortcutPainting.cpp':('f508be5f225e3e5fca509418758758c8a94d71484076c168ef8e5333bc42ee27',()),
    'UI/Items/UISwapEquipmentWnd.cpp':('a28107e78a14d3f00443a2d2a675f9ad51c21def8a68a8d697988f5e9feff099',(
        (b'LookupMessage(MSI_EA5), item.DisplayName(0))',b'LookupMessage(MSI_EA5), item.DisplayName(0).c_str())'),)),
    # The worker has a single thread, so one buffer is enough.
    'File/MapName.cpp':('fbc25eb9a1a9d484cf16c7acde5dfe8f9fa48bf4b92b7da43e92381c281f93b9',(
        (b'reinterpret_cast<std::intptr_t>(GetCurrentThread())',b'0'),
        (b'_snprintf_s(output.data(), output.size(), _TRUNCATE, ',b'std::snprintf(output.data(), output.size(), '))),
    'Contents/Messenger/MessengerMember.cpp':('caf3de0fbbbfc75c04969f703c30cc24281614b61d0ae8fcef43c4c8e0786432',()),
    'Contents/Models/ModelKeyframes.cpp':('74792a8be8c7ce05f87ca0f76d5ba2e360d8c4e646ea9f7a83aea4111039eabc',()),
    'UI/Window/FrameTextCache.cpp':('0470e39ee8d6ddbc20b265e9352b35f60fd7657fb0c18a8fd1fd7e9a5e16a391',()),
    'UI/Navigation/NavigationLink.cpp':('ffaa81fcef3e28eed50e04eb26b03d3475e031f45d5b770fef790d9e24cf19ab',(
        (b'#include <atlbase.h>\n',b'\n'),)),
    # The rest of these units is already extracted by mode_login.py or mode_windows.py.
    'UI/Window/WindowOrdering.cpp':('ea5f050d7b09ddd6b5ee1b6a027f3f214a237a6567e0f962b5781efabddb0ff6',()),
    'UI/Window/WindowTitlebar.cpp':('02b64e44316a5fa7d5e50ce8528b519bff76594f5942c16f1ca518893e30e302',()),
    'UI/Window/InputFocus.cpp':('6a82c0e93075dc4081f1aadf0dc00e1794b0e5de94dbcce572cbc7300deb3bb4',()),
    'UI/Text/UIStaticText.cpp':('67dbe4de390521f469d4f5c328ba2b4aa557232104c7836c3bc0e6206f504a5e',()),
    'UI/Lists/UIDropDownBox.cpp':('c7cbf6f9ffab4fc8c332409ecca6175a2efb9281446a75e6dca82a8735679c7c',()),
    'UI/Buttons/UITextButton.cpp':('9046e2d00ec84223be64a3eb5f4fe38cf156ea05b4d8e25a985dd3975316eeac',(
        (2961,2961,b'  const int end = static_cast<int>(std::min<std::size_t>(static_cast<unsigned>(limit), this->lines.size()));\n'),
        (b'std::min(static_cast<unsigned>(this->geometry.height / this->lineHeight',b'std::min<std::size_t>(static_cast<unsigned>(this->geometry.height / this->lineHeight',4),)),
    'Utility/Cipher/AES.cpp':('26c6d289d20f896409e8192de6717964848c07de71932ee2dd12beb66164257d',()),
    # The DC of a worker surface is its BitmapPixels, as in mode_text.cpp.
    'UI/Window/UIWindow.cpp':('62028341a60a10ab4561ae6aff9974fe34d5f2fcf54dfb7083618741059c4d94',(
        (b'''    HRGN region = CreatePolygonRgn(points, static_cast<int>(sizeof(points) / sizeof(points[0])), WINDING);
    HBRUSH brush = CreateSolidBrush(color);
    FillRgn(dc, region, brush);
    DeleteObject(region);
    DeleteObject(brush);
''',b'''    auto& bitmap = *static_cast<BitmapPixels*>(dc);
    if (bitmap.pixels) {
      web::fillTriangle(bitmap.pixels, bitmap.width, bitmap.height, points, 0xFF000000u | color);
      bitmap.dirty = true;
    }
'''),)),
    'UI/Window/UIFrameWnd.cpp':('fd60792026f9a61581c1f5bb60f109aaf4ae0f81d0196412c7fc8eeda128207f',()),
    # The trace log lives in the client directory; read back what was written there.
    'Contents/Actors/MercenaryAI.cpp':('17f18b5034b3096c50d1ad4e95ee3a0befc027b34e0ec16af5037b4431a42838',(
        (b'GetCurrentDirectoryA(sizeof(path), path);\n  char* data = std::strstr(path, "\\\\data");',
         b'std::strcpy(path, "TraceAI.txt");\n'),
        (b'  if (data) {\n    std::memcpy(path, path, data - path);\n  }\n  std::strcat(path, "\\\\TraceAI.txt");\n',b'\n\n\n\n'),
        (b'file.Open(path, 0, true, false)',b'file.Open(path, 0, false, false)'))),
    # Only the extracted login window uses the IME.
    'UI/Dialogs/UIMessageBox.cpp':('b858e36f996151b967b83bb4aa12aaa24df66ba1ae2f7aa37fe89dffbcf1fe62',(
        (b'std::strftime(text, 128,',b'std::strftime(text, sizeof(text),'),
        (b'char* const name = g_session.m_homunName;',b'auto& name = g_session.m_homunName;',2),
        (b'std::sprintf(name, g_session.GetJobName(',b'std::strcpy(name, g_session.GetJobName('),
        (b'std::sprintf(name, this->nameEdit->Text());',b'std::strcpy(name, this->nameEdit->Text());'))),
    'Client/Mode/ModeScreenshot.cpp':('c0296a98a2c078c2f995af8d048df9ca87978488be0750638f8af8ea36f491ff',()),
    # Chat logs become browser downloads instead of files beside the client.
    'UI/Shortcuts/UIShortCutWnd.cpp':('694e14eb2f0273b115506a418101184383fa26f27110647aaa28a3770bb9eb1f',(
        (b'(std::min)(160u, this->fieldNames.size() * 16)',b'std::min<std::size_t>(160, this->fieldNames.size() * 16)'),
        (b'(*tab)->SaveChatLog(path)',b'(*tab)->SaveChatLog(path) && saveDialogChat(path, "Chat_" + name + ".txt")'),
        (b'->ChatBox()->SaveChatLog(path)',b'->ChatBox()->SaveChatLog(path) && saveDialogChat(path, "Chat_" + name + ".txt")'),
        (b'#include <direct.h>',b'#include "mode_dialogs.h"'))),
    'Contents/Emblems/GuildEmblemLookup.cpp':('ac7e0676910dbe756bb03241a96aade646aa3cced9c802fc3a6002fe46674353',()),
    'Contents/Hotkeys/EmotionHotkeys.cpp':('35b95ca15e587187c4ddf6e34ce08749d880099f423929f4e84731df11aad218',()),
    # An actor whose Granny model is missing gets a placeholder sprite.
    'Contents/Sound/SoundMaker.cpp':('b70598951d9903d6bac47f4e1ea6ec30b3f16e4113495657f24a51a5b6a36fab',(
        (1083,1083,b'  void useGrannyPlaceholder(const char*, char (&)[128], char (&)[128]); useGrannyPlaceholder(g_session.GetJobName(job, -1), spriteName, actionName);\n'),)),
    # The browser cannot run the external archive extractor; zipped skins stay unprepared.
    'Contents/Skin/SkinInfo.cpp':('d7e20b02142d520041e3baaa4cf56173dfb117e697efecc68b6f241bda05c9b2',(
        (b'#include <process.h>',b''),
        (b'  _spawnl(_P_WAIT, "runzip.exe", "runzip.exe", arguments[0], arguments[1], arguments[2], arguments[3], nullptr);',b'  return;'))),
    'Contents/Skin/SkinMgr.cpp':('0290f2dc78b01727515d3d7128e6b044809a169905a54d3a3e85636b678b5bad',()),
    'Contents/Skin/SkinCatalog.cpp':('2622c4d86762950f53ff01e5b85c36e8dec2cd245315ad5bc6fac1d3e32c8e76',()),
    'Script/LuaFileOperations.cpp':('6f41051076e2da693e0e1d1074d0077eb414c129848c6dab11f9c32d814ff4dc',()),
    'Contents/Guild/GuildTip.cpp':('0671141bbc15a201239bbda5864ee989271ef53a0cfa8268bb33d76d45585dd5',()),
    'Contents/Tables/TipOfTheDay.cpp':('35b62a8a7a7617b0753809dc01dd3b9baa47a591ac5bce703db18a6fea820d58',()),
    'UI/Dialogs/UIEditctrlWnd.cpp':('c250c9a475ef0f3e419c64b7bfaa7a8b42ac5fecb8d4f5fe902dacf7d056925c',()),
    'UI/Navigation/UINavigationV4Wnd.cpp':('12bd6d707e874777ee3c7952a6c8f845ddcc94492f0fb9069556e325db410f43',()),
    'UI/StylingShop/UIStylingShopWnd.cpp':('b16d496341ece306eba122b2aeaa1527532d79a2d44d0a077ab17e3232e81e3c',()),
    'Contents/Tables/MessageTable.cpp':('222b670f986a78e8ed8d08218316ab5c46416296430062c5e611d0e570a9a81f',(
        (b'using MessageBucket = MessageMap::_Unchecked_iterator;',b''),
        (b'void FillMessageBuckets(MessageBucket* first, MessageBucket* last, const MessageBucket& value);',b''))),
    'Client/Session/SessionAchievements.cpp':('ca47ea67a8c922fa6b0dfaf0d3f065a6d95dcb594a09339e64b6ec5e70ffcddb',()),
    'Contents/UserData/CharacterConfigSave.cpp':('e19b84cca65eba9dda0e2ab41a202f397aa8527745670887ba860f6b5d1be53d',()),
    'Contents/Effects/Core/EffectMemoryMgr.cpp':('d87382082916ef7bb401f48e3ced6d56fb35294cc159d72aef1999ffbdbaacd5',()),
    'Contents/UserData/AccountLinkedUserDataMgr.cpp':('058e070c7c893d47c5c459ca7bd383fe03597ffb4155b46d28a669bee4a995c9',()),
    # The browser heap has no compaction service.
    'Render/Textures/TextureCache.cpp':('a7109c720379e2306cfcad79b2af1fedd7ed044189de0dc095a95b90842c66ea',(
        (b'  HeapCompact(GetProcessHeap(), 0);',b''),)),
    'Client/Mode/GameModeActorPick.cpp':('b9cff5db60605648d18e5ae88bfe80e33662ec2d2ca05987975f07f644cb85c5',(
        (b'#include "Client/Browser/WebBrowser.h"\n',b'\n'),)),
    # No embedded browser can be created here, so none may ever be registered.
    'UI/Window/UIWindowMgr.cpp':('b9cd1dc552cba9d9fbcdc201e4a8774051cb0917ae1a27737375aee1025c78f5',(
        (1443,1448,b''),
        (b'#include "Client/Browser/WebBrowser.h"\n',b'\n'),
        (b'  PollBrowserWindows(this->browsers);\n',b'  if (!this->browsers.empty()) throw std::runtime_error("Unsupported embedded browser");\n'),
        (946,954,b'  if (!this->browsers.empty() || this->sharedBrowser) throw std::runtime_error("Unsupported embedded browser");\n'),
        (8220,8254,b''))),
    # Same queue as CRendererDX9::Submit(LightmappedPrimitive*, int).
    'Contents/Ground/GroundLighting.cpp':('400597b6b29e0512fa10e18696fbe2c1db9671a89bf5f80055d79098210dfe3a',(
        (b'static_cast<CRendererDX9*>(g_renderer)->Submit(primitive, LIGHTMAPPED_QUEUE_FIRST);',
         b'if (g_renderer->fog.supported) primitive->ApplyFogFactor(); g_renderer->lightmappedFirst.push_back(primitive);'),)),
    'UI/Buttons/UIBmpRadioBtn.cpp':('9ef059b9dd14661948053cd96f42db0c03387fd31b18cf784b65f78406dcb8a6',()),
    'UI/Replay/UISelectReplayDataWnd.cpp':('da0a1ed038234ad2bc2b236f9b6acf7e7d78d576dfdde668463c9aaf7b1e9116',()),
    'UI/Dialogs/UILocaleTextWnd.cpp':('c19fbb490dab050687fe7f9f38345eaf8ba43d443331450efcf5db2b90696d7f',()),
    # Only the Korean profile has an input codec. Startup stops for any other.
    'Contents/Configuration/ServiceConfiguration.cpp':('7ace0e92523942c1e61d6629a8f7dc3b987de1dd6c26a395f2777281c177b550',(
        (311,408,b'bool initializeServerLanguage();\nvoid InitializeLanguage() { initializeServerLanguage(); }\n'),)),
    'Resource/Bitmap/TextureNames.cpp':('70b8067aaeccfff1078959d8174a26912203e9d0103c574c45a2cb050f0c59ea',()),
    'Utility/Text/TextTokens.cpp':('e2878b0078284b508ea1fa75ba512fec1f272c627fdbfa440d95f5f78467294e',()),
    # The worker has no executable protection, so it takes the native unprotected path.
    'Utility/Random/RandomBytes.cpp':('8cf9fa2a6bc9a82c05118aece0c8d09a3fba2b0814e6938903bffc3db3cb8f18',(
        (b'#include "Security/ThemidaMgr.h"\n',b'\n'),
        (b'  if (!CThemidaMgr::IsProtected()) {\n    return;\n  }\n',b'  return;\n\n\n'))),
    'UI/Login/UINewSelectCharWnd.cpp':('1d8095467deeb9a99e8d38d3ef4dc092fe0865ad6365e442ed5d7ef5182ad7a3',()),
    # A page cannot read network adapters, so it takes the native path for a computer without one.
    'Client/Mode/LoginMode.cpp':('d8bdacf8407ff771835f20f6079ff018d6a0af66795a745633fbf27b5e14dde6',(
        # Nothing calls the error report over UDP.
        (1691,1725,b''),
        # Nothing calls the login that reads a network adapter through NetBIOS.
        (b'#include <nb30.h>\n',b'\n'),(4250,4309,b''),
        (b'#include <iphlpapi.h>\n',b'#include <winsock2.h>\n'),
        (473,481,b''),
        (483,492,b''),
        (3085,3085,b''))),
    'Security/NProtectGameGuardMgr.cpp':('c383d0509811e78c9183e973aac7b91c968726cbbd30b2c547fc3c8fe0f0acf3',()),
    'UI/Window/WindowRetirement.cpp':('70fea7c58a7df22f27f2f8ca259787c8d0c975e4d68dc173775d4e193890bb19',()),
    'Contents/Configuration/OptionWriter.cpp':('41e1530b3d1175d1f21c3f865da41c8be7dfcc0d4d7d90d28d4ace55de3ab229',()),
    'Contents/Configuration/ScriptOptions.cpp':('fc3cbd7fc2a9b498cecf4ce3b7aecbc8fa79496f2fafc6cd65fa6555d572b52b',()),
    'Contents/Effects/Particles/CharacterParticleBundle.cpp':('7713a578c686e0d48efb7d630bdf6ffa4fe51f2c3ca3aa041c2116b5feeb78a9',()),
    'Contents/Effects/Particles/EZ2STREffectEx.cpp':('678ce57da05b48288a582a43e192bf77bcca1c9ad1f0a5416a04b591cdb3e7e0',()),
    'Contents/Effects/Skills/EvilsPawEffect.cpp':('b010052e80bb954bdf8f9e23be6ae6800c58b5cb123dbdfc47828c69d74db04c',()),
    'Contents/Skills/SkillLevelRegistry.cpp':('de68bda0b059b5eb481e4ce5d97154b4988ae7ed58864690c7498f194606cf89',()),
    'Contents/Actors/Resources/BodyResources.cpp':('e38d64f13d8250f5ad18b984ef0a2bda04a6d97113fec3e73d97d17f13e100f5',()),
    # The backend-independent frame reset and color blend only.
    'Render/DX7/RendererDX7Operations.cpp':('738bab4d3ef418d3291c5631570480794a1ae900484bddd67582e1ab8c571c83',(
        (1,2,b'#include "Render/Renderer.h"\n#include "Contents/Effects/Core/EffectLists.h"\n'),
        (3,6,b'#include "Render/Primitives/RenderCommandPool.h"\n#include "Render/Primitives/RenderPrimitivePool.h"\n'
             b'#include "Render/Primitives/RenderVertexPool.h"\n#include "Render/Primitives/RenderQueues.h"\n'),
        (7,11,b''),(15,30,b''),(42,464,b''),(478,508,b''))),
    'Resource/Json/JsonCppLoader.cpp':('37c153ebd5652f7e4b4a5609f6d03c2de1e4ed01f9f6daad6ca551e89dfb9660',(
        (9,22,b''),
        (b'  vsnprintf_s(',b'  _vsnprintf_s('),)),
    # Manager startup and shutdown only: process checks, patching and WinMain are desktop code.
    'Client/Application/Launcher.cpp':('46a464505f8d3a87652e55f068692c9a1a263a61e880e92682a22ae19decaece',(
        (1,1,b'#include "mode_startup.h"\n'),
        (43,43,b'#include "Client/Application/Launcher.h"\n'),
        *((line,line,b'') for line in (51,55,68,69,76,77,79)),
        (82,123,b''),(140,346,b''),(371,800,b''),(1072,1506,b''))),
    'Contents/Configuration/ConfigMgr.cpp':('258a7accf94abedb72bd8393d4595be42c02e99b762679284bf29a20f3e5fadc',(
        (b'#include "Contents/Configuration/ConfigMgr.h"\n',
         b'#include "mode_startup.h"\n#include "Contents/Configuration/ConfigMgr.h"\n'),)),
    # The native destructor calls libcurl even when the library never loaded.
    'Network/Http/CURLMgr.cpp':('d2e936f70c88b8680e79f4102d25f8cd049a185924f4da882b24e408c17a217d',(
        (b'  this->globalCleanup();\n',b'  if (this->m_enabled) this->globalCleanup();\n'),)),
    # The character sets only: the page has its own text input.
    'Client/Input/ImeInput.cpp':('977a65ec5b080151e7bd50610fa2d0d64fce3bc5992e0e2ba34e06bac9635bf2',((1,150,b'#include "mode_charset.h"\n#include "Utility/Text/LanguageCharset.h"\n'),(202,202,b''))),
    # The native build includes these headers before the units.
    'Contents/Effects/Primitives/EffectPrimitiveRendering.cpp':('9d6617b571c8f21b9f473e85d4af65e8d7f098ada503a3ef5e10eaaeabb43e48',((b'#include "Contents/Effects/Core/EffectTypes.h"\n',b'#include "Client/Mode/CGameMode.h"\n#include "Contents/Effects/Core/EffectTypes.h"\n#line 2\n'),)),
    'Contents/Effects/Primitives/EffectPrimitiveSlots.cpp':('92a8051abf98f0c98af05652579d41d330b8f14e41d32dda440c99dba2d154e9',((b'#include "UI/GameSettings/TalkType.h"\n',b'#include "Client/Mode/CGameMode.h"\n#include "UI/GameSettings/TalkType.h"\n#line 2\n'),)),
    'Contents/Effects/Primitives/EffectPrimitiveSweeps.cpp':('38935a7af7c2833ba774477307dab645fb013fd80bf76e01cf83a58282905937',((b'#include "Contents/Effects/Primitives/EffectPrimitiveMotionHelpers.h"\n',b'#include "Client/Mode/CGameMode.h"\n#include "Contents/Effects/Primitives/EffectPrimitiveMotionHelpers.h"\n#line 2\n'),)),
    'Network/TextEncoding.cpp':('dd057313cc0e76b85c10ca3b228a67f67dadd8034fa59e54fd2a80ab2fa9e7df',((b'#include "Network/Http/CURLMgr.h"\n',b'#include <oleauto.h>\n#include "Network/Http/CURLMgr.h"\n#line 2\n'),)),
    'UI/Edit/UIEditCtrl.cpp':('f833e8cad7af0fd5a278ad285f95b753c136363409cf7ce6e21dccb0cbdb1c06',()),
    'UI/Layout/SnapRectangle.cpp':('330cbf90b714fbc7678f449a37cf94fbe9b13c9a686c437e760519e5b91a92f7',()),
    # The resource key only: the content store opens files, so the archive file classes have no use here.
    'Archive/PakName.cpp':('de2f1ff3fd5e1d003909026b7f64b10f971a9c8866a7cf57b5aa8e2b5f617790',((1,1,b''),(65,130,b''))),
    # The random numbers only: the content store decodes archives, so no archive keys exist here.
    'Archive/PakAuxiliary.cpp':('03b7bdb6eab5e871f68437b223c5bf1f37dc1bb528672dcefc46c7a599ffaac0',((22,37,b''),(44,56,b''))),
    # The manager object only. Without its watch thread, IsProtected reports false.
    'Security/ThemidaMgr.cpp':('4515022a32bdc1e169433bce90fc3cf3f7c5a51e2cccf3742377f1d64690a489',(
        (17,35,b''),(95,123,b''),
        (b'#include "Security/ThemidaMgr.h"\n',b'#include "mode_startup.h"\n#include "Security/ThemidaMgr.h"\n'))),
    # Standard C++ requires the specialization to be declared before its first use.
    'UI/ProbabilityTable/UIProbabilityTable.cpp':('6a04a8a05263f8c483be87efb87e0605ae4066b4ad66d7d18769bd7427e8c8e0',(
        (103,103,b'template <> void CUIListBoxEx<ProbabilityTable::CUIItem, ProbabilityTable::CItemData>::SelectItem(CUIListItem* item);\n'),)),
    # The browser has no GDI or Winsock exports to compare, so the check counts as failed.
    'Contents/Schedule/CheckGDISchedule.cpp':('b94e851de800afcc23d71f0ec92ccb181e3d0adfe54de2a3b7186da57031ae63',(
        (29,38,b'  return false;\n'),
        (44,48,b''))),
    # Fades keep the native 10 ms volume steps. The handle holds the direction and the
    # thread identifier holds the time of the last step.
    'Contents/Sound/SoundMgr.cpp':('5377d434609e58c26fecba3631a3e45f4ff893011ce867877d36512db0615de1',(
        (b'#include <process.h>\n',b'#include <timeapi.h>\n'),
        (77,88,b'  this->fadeThread = reinterpret_cast<HANDLE>(1);\n  this->threadId = timeGetTime();\n  this->fadeExit = 259;\n'),
        (94,105,b'  this->fadeThread = nullptr;\n  this->threadId = timeGetTime();\n  this->fadeExit = 259;\n'),
        (288,290,b''),
        (370,409,b'''namespace web { void stepFade(); }
void web::stepFade() {
  CSoundMgr* sound = g_soundMgr;
  if (!sound || sound->fadeThread == INVALID_HANDLE_VALUE) {
    return;
  }
  const bool rising = sound->fadeThread != nullptr;
  const int steps = static_cast<int>((timeGetTime() - sound->threadId) / 10);
  const int distance = rising ? sound->targetVolume - sound->streamVolume : sound->streamVolume;
  if (steps == 0 && distance > 0) {
    return;
  }
  sound->threadId += static_cast<unsigned>(steps) * 10;
  if (steps < distance) {
    sound->SetVolume(sound->streamVolume + (rising ? steps : -steps));
    return;
  }
  if (distance > 0) {
    sound->SetVolume(sound->streamVolume + (rising ? distance : -distance));
  }
  sound->fadeThread = INVALID_HANDLE_VALUE;
  sound->fadeExit = 0;
}
'''))),
    # The worker has no other threads. Update runs one queued job, in the native order.
    'Utility/Async/NAsyncWorkMgr.cpp':('f52f8f3aef586143bd742f08041b75b0f1f7ce6186608c611b265208ccc2c728',(
        (b'''  for (std::uint32_t i = 1; i <= workers; ++i) {
    NAsyncWorkThread* worker = new (std::nothrow) NAsyncWorkThread(this->m_requests, this->m_responses);
    if (!worker) {
      return false;
    }

    if (!worker->m_registered) {
      delete worker;
      return false;
    }

    this->m_workers.push_back(worker);
  }
''',b'\n'*13),
        (b'void NAsyncWorkMgr::Update(std::uint32_t maximum) {\n',b'''void NAsyncWorkMgr::Update(std::uint32_t maximum) {
  if (NAsyncWorkPtr work = this->m_requests->Pop(); work.Get()) {
    const auto group = work.Get()->GroupKey();
    if (work.Get()->Execute()) {
      this->m_requests->PushFront(work);
    } else {
      this->m_responses->Push(work);
    }
    this->m_requests->Complete(group.first, group.second);
  }
'''),
        (b'''  for (auto worker = this->m_workers.begin(); worker != this->m_workers.end(); ++worker) {
    if (!(*worker)->Start()) {
      return false;
    }
  }
''',b'\n'*5),
        (b'''  for (auto worker = this->m_workers.begin(); worker != this->m_workers.end(); ++worker) {
    (*worker)->Stop();
  }
''',b'\n'*3))),
    'Utility/Async/NAsyncWorkQueue.cpp':('8ba7a6a13a8cf38e13c57686a585a33d74a17a7b867c9c6f278f7da482279a54',(
        (b'  this->m_semaphore = CreateSemaphoreA(nullptr, 0, 0x7FFFFFFF, "");\n  if (this->m_semaphore) {\n    this->m_enabled = true;\n  }\n',
         b'  this->m_enabled = true;\n\n\n\n'),
        (b'  if (this->m_semaphore) {\n    CloseHandle(this->m_semaphore);\n    this->m_semaphore = nullptr;\n  }\n',b'\n'*4),
        (b'ReleaseSemaphore(this->m_semaphore, 1, nullptr);',b'',3))),
    # There is no executable to hash: take the native path for an unreadable file.
    'Network/Packets/ExecutableDigestPacket.cpp':('fcd5899451e778edfc578659c8a77f733b5de4757aa7ef5ab415df169b0ca9a9',(
        (24,26,b'  FILE* file = nullptr;\n'),)),
    # Appended text gets the space left in the native 256-byte buffer.
    'Client/Mode/LoginModeNotices.cpp':('aed262fa77244110eadf5cfccf03caacba5b1ce3d6e51cdfead973336f691c45',(
        (b'sprintf(text + strlen(text), ',b'std::snprintf(text + strlen(text), sizeof(text) - strlen(text), ',2),)),
    # Another unit constructs these lists, so this owner must emit their setup.
    'UI/AdventureGuide/UIAdventureGuide.cpp':('ef54b12fd4acd8aa52350efb82df814f9316a2a018f55a9dea264a9fda76e12f',(
        (2399,2399,b'''}
template void CUIListBoxEx<AdventureGuide::CUIItemInfo, AdventureGuide::CItemData>::OnCreate(int, int);
template void CUIListBoxEx<AdventureGuide::CUIMonsterInfo, AdventureGuide::CMonsterData>::OnCreate(int, int);
template void CUIListBoxEx<AdventureGuide::CUIQuestInfo, AdventureGuide::CQuestInfo>::OnCreate(int, int);
template void CUIListBoxEx<AdventureGuide::CUITabInfo, Guide_Intro::Contents>::OnCreate(int, int);
'''),)),
    # Another unit calls this method, so this owner must emit it.
    'Contents/World/WorldProximity.cpp':('c7ebfd71465e334fa29b7523e9534efb089263cd933f2b565a8de01e27fa5829',(
        (b'inline void CWorld::AddPcPosForMove(',b'void CWorld::AddPcPosForMove('),)),
    # WebGL is the only driver. It takes the DX9 identity, whose queues and settings it follows.
    'Render/DeviceContext/DCSurface.cpp':('6e79f65d5467e898b2c7d6ac1acffd8940d238b2be5c12f5b24cb77b3e375bd1',(
        (b'#include "Render/DX7/RenderSystemDX7.h"\n',b'\n'),
        (b'#include "Render/DX9/RenderSystemDX9.h"\n',b'#include "mode_renderer.h"\n'),
        (b'CreateCompatibleDC(nullptr)',b'&this->m_bitmap'),
        (b'  ClearDirectDrawModes();\n',b'\n'),
        (b'    return "DirectX 9";\n',b'    return "WebGL 2";\n'),
        (b'''  int type = backend;
  if (type == RENDER_BACKEND_DEFAULT) {
    type = PreferredBackend();
  }

  CRenderSystemBase* renderSystem;
  switch (type) {
  case RENDER_BACKEND_DX7:
    renderSystem = new CRenderSystemDX7();
    break;
  case RENDER_BACKEND_DX9:
    renderSystem = new CRenderSystemDX9();
    break;
  default:
    return 0x80070057;
  }
''',b'  CRenderSystemBase* renderSystem = web::makeRenderSystem();\n'+b'\n'*15))),
    'Render/Device/RenderAdapter.cpp':('47f36c7031760cc254669b7d91df4bd075dd6637528ca582cbde5e72847c980c',(
        (20,27,b'''  if (backend != RENDER_BACKEND_DX9) {
    return {};
  }
  RenderAdapterInfo adapter = SelectedRenderAdapter();
  adapter.description = "WebGL 2";
  return {adapter};
'''),
        (51,55,b'  selected.backend = RENDER_BACKEND_DX9;\n'))),
    # The page decides the canvas size, so that is the only mode.
    'Render/Device/DisplayMode.cpp':('c2658aaae694378bcf2332bd9f073841e831f0632c152cb26e8394ea7f01c22b',(
        (5,5,b'#include <fmt/format.h>\n'),
        (b'#include "Client/Application/Registry.h"\n',b'#include "Render/DeviceContext/DCSurface.h"\n'),
        (34,41,b'''  if (backend != RENDER_BACKEND_DX9) {
    return {};
  }
  const unsigned width = GetRenderSystemHolder()->Width();
  const unsigned height = GetRenderSystemHolder()->Height();
  return {{width, height, 32, fmt::format("{} x {}", width, height)}};
'''),
        (44,57,b''))),
    'Render/DX7/RendererPresentationDX7.cpp':('1e16aef4ab2199e366696c149b159a82f1346710c8ded2f60d2bbb4d25fe5a11',(
        (b'#include "Render/DX7/DeviceOwnerDX7.h"\n',b'#include "Render/Renderer.h"\n'),
        (b'#include "Render/DX7/RendererDX7.h"\n',b'\n'),
        (8,71,b''),
        (b'  SetTextColor(context.Dc(), color);\n  TextOutA(context.Dc(), x, y,',b'  context.SetColor(color);\n  context.Draw(x, y,'))),
    'Contents/Configuration/ServiceOptions.cpp':('861375fbc15ccadd80fa82949592f6695086ef02d78e109dcacfca9222c5caa7',()),
    # Bitmap surfaces own plain memory. Their DC is the BitmapPixels itself, as in mode_text.cpp.
    'Render/DeviceContext/DCBitmap.cpp':('ea37f2134682cae042ea68df3f1761c48bebde6484d87486d021efbf5d817498',(
        (b'''  SelectObject(this->m_bitmap.dc, this->m_bitmap.previous);
  DeleteObject(this->m_bitmap.bitmap);
  DeleteDC(this->m_bitmap.dc);
''',b'  web::freeBitmap(this->m_bitmap.pixels);\n\n\n'),
        (b'#include "Render/DeviceContext/DCBitmap.h"\n',b'#include "mode_images.h"\n#include "Render/DeviceContext/DCBitmap.h"\n#line 2\n'))),
    'Render/Textures/BitmapPixels.cpp':('92b5f622c7b4e71c1c34c5bb80885b1c43d430e0402f527ca1c368e07ae21919',(
        (b'#include "Render/DeviceContext/DCBitmap.h"\n',b'#include "mode_images.h"\n#include "Render/DeviceContext/DCBitmap.h"\n#line 2\n'),
        (b': dc(CreateCompatibleDC(nullptr)), bitmap(nullptr)',b': dc(this), bitmap(nullptr)'),
        (b'  this->bitmap = CreateDIBSection(nullptr, &info, DIB_RGB_COLORS, reinterpret_cast<void**>(&this->pixels), nullptr, 0);\n'
         b'  if (!this->bitmap) {\n    this->pixels = nullptr;\n  }\n\n  this->previous = SelectObject(this->dc, this->bitmap);\n',
         b'  this->pixels = web::newBitmap(newWidth, newHeight);\n\n\n\n\n\n'),
        (b'  info.bmiHeader.biCompression = BI_RGB;\n',b'\n'),
        (b'    SelectObject(this->m_bitmap.dc, this->m_bitmap.previous);\n    DeleteObject(this->m_bitmap.bitmap);\n',
         b'    web::freeBitmap(this->m_bitmap.pixels);\n\n'))),
    'Contents/Events/ShowRankingScheduler.cpp':('d3af14cd4509c6634bfe09f817493cd265c5db87c5d888f7fcaf13565de5d3b9',()),
    # The bucket fill belongs to the MSVC hash table.
    'Contents/Tables/SimpleStringMgr.cpp':('64d0f3fcde1ce6a2ad936dcf842a782286138803023a656f31e52a4a67f4f654',(
        (b'using MessageBucket = MessageMap::_Unchecked_iterator;',b''),
        (152,158,b''))),
    # mode_format.cpp has FormatOwnedString. The secure scan reads at most the given number of bytes. Nothing calls the clipboard copy or the message
    # boxes with a second thread.
    'Utility/ClientUtility.cpp':('855bcf1dc773267ce7a1a605f7ba5f1582442f886e2cb980e875f5c12d5b129a',(
        (b'      std::strcpy(buffer, digits.c_str());\n',b'      web::copyText(buffer, count, digits.c_str());\n'),
        (b'#include <atlconv.h>\n',b'#include <oleauto.h>\n'),
        (b'_snprintf_s(digits, _TRUNCATE, "%I64d", value)',
         b'std::snprintf(digits, sizeof(digits), "%lld", static_cast<long long>(value))'),
        (b'_snprintf_s(digits, _TRUNCATE, "%d", value)',b'std::snprintf(digits, sizeof(digits), "%d", value)'),
        (b'    const int count = __stdio_common_vsscanf(_CRT_INTERNAL_LOCAL_SCANF_OPTIONS | _CRT_INTERNAL_SCANF_SECURECRT, text, bytes, format, nullptr, arguments);\n',
         b'    const int count = std::vsscanf(std::string(text, strnlen(text, bytes)).c_str(), format, arguments);\n'),
        (112,129,b''),(351,362,b''),(493,513,b''))),
    'Contents/Emblems/EmblemDataMgr.cpp':('c45d3eeecefc54dc7f25e97cb8e3a5b71a22ae3794ea538b7ade5ddba873cf85',(
        (b'  backends.push_back({RENDER_BACKEND_DX7, std::string("DirectX 7", "DirectX 7" + 9)});\n',b'\n'),
        (b'std::string("DirectX 9", "DirectX 9" + 9)',b'"WebGL 2"'))),
    # The page position of the canvas does not belong to the client.
    'Contents/Time/ClientTiming.cpp':('d093ebfb49e3a8601eaedab2c84f9a4683c1989990f30478f104c731cec4932d',((b'  RECT rect;\n  GetWindowRect(hWnd, &rect);\n',b'  const RECT rect{};\n\n'),)),
    'Render/Textures/BitmapTextureCache.cpp':('ce759a400b9478f0cebf5a548f703d5dc125cd9a5d75a9dd06676f0074856e1d',(
        (b'#include "Render/DeviceContext/DCBitmap.h"\n',b'#include "mode_images.h"\n#include "Render/DeviceContext/DCBitmap.h"\n#line 2\n'),
        (b'  this->m_bitmap.bitmap = CreateDIBSection(nullptr, &info, DIB_RGB_COLORS, reinterpret_cast<void**>(&this->m_bitmap.pixels), nullptr, 0);\n'
         b'  if (!this->m_bitmap.bitmap) {\n    this->m_bitmap.pixels = nullptr;\n  }\n\n'
         b'  this->m_bitmap.previous = SelectObject(this->m_bitmap.dc, this->m_bitmap.bitmap);\n',
         b'  this->m_bitmap.pixels = web::newBitmap(width, height);\n\n\n\n\n\n'),
        (b'  info.bmiHeader.biCompression = BI_RGB;\n',b'\n'))),
    'UI/Window/WindowRegistration.cpp':('b2205e84458d91afb222dfaa525187cfc15be986f38e0c8ce486bf998af3e4e7',()),
    'UI/Party/MiniPartyUsableArea.cpp':('1a180c5a9dbe4bedf0d164899a4c04679fd321fb127b33d801eca95cd6b822f0',()),
    'Resource/ResourceMgr.cpp':('30e7abe11373e9e8f89127cf8e4a283400cb50e91411a585b3d0dbb0f32dec81',(
        # The native build declares these beside the unit.
        (13,584,b'static int s_navigationBodyFrame, s_navigationAccessoryFrame0, s_navigationAccessoryFrame1, s_navigationAccessoryFrame2;\n'),
        (b'std::min(static_cast<unsigned>(limit)',b'std::min<std::size_t>(static_cast<unsigned>(limit)'))),
    'Contents/Actors/ActorComdatAnchors.cpp':('9c6ced239ef9483161151540e9384c8c257f5496adde8581c054d0ed8ea4dc49',()),
    'UI/Window/WindowBackground.cpp':('b06e8b26f94f0e531dad1fdf532b792a21a42691aeb88c60304c17513f8df13a',()),
}
# Explicit instances of library templates; clang emits what it uses.
LIBRARY_INSTANCE=re.compile(rb'^template (?!<)(?![^;{]*\bCUI)[^;{]*\bstd::[^;{]*;\n',re.M)
# x87 functions; compat/angles/ClientAngles.cpp defines the portable versions.
ASSEMBLY=re.compile(rb'^float \w+\(float \w+\) \{\n  __asm \{\n.*?^\}\n',re.M|re.S)
# Localized formats are only known at run time.
RUNTIME_FORMAT=re.compile(rb'\bfmt::format\((?!"|fmt::)((?:[^,;()]|\([^;()]*\))+),')


# Portable replacements, in platform/mode_login.cpp and platform/mode_windows.cpp.
PORTABLE={'UI/Window/UIWindowMgr.cpp':(b'LoadReplaySettings',b'LoadReplayReserved',b'LoadReplayWindows'),
          'UI/Dialogs/UIMessageBox.cpp':(b'LoadServerSelection',b'SaveServerSelection'),
          'Contents/Items/ItemLink.cpp':(b'GetLinkedItemId',b'ItemLinkNumberText'),**mode_navigation.PORTABLE}

# These units rely on headers that only the native build's forced includes name.
NATIVE_INCLUDES={'Client/Mode/GameModeHandlers.cpp', 'Client/Mode/GameModeNotices.cpp', 'Contents/Actors/ActorComdatAnchors.cpp',
                 'Contents/CashEmotion/CashEmotionMgr.cpp', 'Contents/Jobs/JobNames.cpp', 'Contents/Map/TownInfoMgr.cpp',
                 'Contents/Messenger/EquipmentProperties.cpp', 'Contents/Models/ModelNode.cpp', 'Contents/Tables/SimpleStringMgr.cpp',
                 'Contents/UserData/CharacterConfigSave.cpp', 'Render/Device/DisplayMode.cpp', 'Render/Primitives/UIRPData.cpp',
                 'Resource/Models/AnimatedModelResource.cpp', 'Resource/ResourceMgr.cpp', 'UI/Buttons/UITextButton.cpp',
                 'UI/Chat/UINewChatWnd.cpp', 'UI/Edit/UIEditCtrl.cpp', 'UI/Party/UISeekPartyListWnd.cpp',
                 'UI/Quest/UIQuestDisplay.cpp', 'UI/Shortcuts/UIShortCutWnd.cpp', 'UI/StylingShop/UIStylingShopWnd.cpp',
                 'UI/Window/UIImageTextButtonControl.cpp', 'UI/Window/UIWindowMgr.cpp', 'UI/Window/WindowOrdering.cpp'}


def without_extracts(unit,text):
    """Drop the definitions that a reviewed extract already provides, keeping line numbers."""
    ranges=[*mode_login.SOURCES.get(unit,(None,()))[1],*mode_session.SOURCES.get(unit,(None,()))[1],
            *(item for script in (mode_factory,mode_game,mode_language,mode_navigation,mode_resources,mode_windows)
              for item in script.RANGES.get(unit,()))]
    keys=[*mode_windows.SOURCES.get(unit,(None,''))[1].split(),*modes.extracted(unit)]
    names=PORTABLE.get(unit,())
    if not (ranges or keys or names): return text
    markers={(b'// GLOBAL: ' if key.startswith('gl_') else b'// FUNCTION: ')+key.encode() for key in keys}
    nodes=Parser(CPP).parse(text).root_node.named_children
    out=bytearray(text)
    externs=[]
    for previous,node in zip([None,*nodes],nodes):
        marked=previous is not None and previous.type=='comment' and previous.text.strip() in markers
        if marked: out[node.start_byte:node.end_byte]=re.sub(rb'[^\n]',b' ',node.text)
        line=node.start_point[0]+1
        if (node.type=='declaration' and previous is not None and previous.text.startswith(b'// GLOBAL: ')
                and any(first<=line<=last for first,last in ranges)
                and not node.text.startswith((b'static ',b'constexpr ',b'extern '))
                # Constants have internal linkage, but a pointer to const is not itself constant.
                and (not node.text.startswith(b'const ') or re.match(rb'const [\w:]+\*(?! *const\b)',node.text))):
            # Later code still uses the variable, so keep a declaration without its initializer.
            variable=node.child_by_field_name('declarator')
            if variable.type=='init_declarator': variable=variable.child_by_field_name('declarator')
            externs.append((node.start_byte,node.end_byte,b'extern '+text[node.start_byte:variable.end_byte]+b';'+
                            b'\n'*text.count(b'\n',variable.end_byte,node.end_byte)))
        if marked or node.type!='function_definition': continue
        head=node.text.split(b'{',1)[0]
        # Internal helpers stay: each unit needs its own copy.
        if head.startswith((b'static ',b'inline ',b'__forceinline ')): continue
        if (any(first<=line<=last for first,last in ranges)
                or 'Parent' in keys and head.startswith(b'UIWindow* UIWindow::Parent() const')
                or any(b'::'+name+b'(' in head for name in names)):
            out[node.start_byte:node.end_byte]=re.sub(rb'[^\n]',b' ',node.text)
    for start,end,declaration in reversed(externs): out[start:end]=declaration
    return bytes(out)


def adapt(unit):
    digest,edits=ADAPTED_UNITS[unit]
    path,text=source(unit,digest)
    text=without_extracts(unit,text)
    for old,new,*count in edits:
        if isinstance(old,int):
            # Inclusive native lines, valid under the digest. The line count is kept.
            lines=text.splitlines(keepends=True)
            added=count[0].splitlines(keepends=True)
            lines[old-1:new]=added+[b'\n']*(new-old+1-len(added))
            text=b''.join(lines)
            continue
        if text.count(old)!=(count[0] if count else 1): raise ValueError(f'Unexpected match count in {path}: {old.decode()}')
        text=text.replace(old,new)
    for pattern in (LIBRARY_COPY,LIBRARY_INSTANCE,ASSEMBLY):
        text=pattern.sub(lambda match:b'\n'*match[0].count(b'\n'),text)
    text=RUNTIME_FORMAT.sub(rb'fmt::format(fmt::runtime(\1),',text)
    text=re.sub(rb'\b(\d+)i64\b',rb'\1LL',text)
    # Native relative paths belong to the client's private directories.
    text=re.sub(rb'(?<![\w:])(?:std::)?fopen\(',b'web::openFile(',text)
    text=re.sub(rb'\bstd::ofstream (\w+)\((\w+)\)',rb'std::ofstream \1(web::writablePath(\2))',text)
    text=text.replace(b'throw std::exception(',b'throw std::runtime_error(')
    text=text.replace(b'const alignas(8) ',b'alignas(8) const ').replace(b'SourceArray._Elems',b'SourceArray.__elems_')
    # These helpers take array references: an unsized destination cannot compile.
    for name,bounded in ((b'sprintf',b'formatText'),(b'strcpy',b'copyText'),(b'strcat',b'appendText')):
        text=re.sub(rb'(?<![\w:.>])(?:std::)?'+name+rb'\(',b'web::'+bounded+b'(',text)
    (BUILD/'modes'/generated_name(unit)).write_bytes(
        b'#include "dialog_text.h"\n#include "mode_files.h"\n'+
        (b'#include "mode_images.h"\n#include "Render/Textures/BitmapPixels.h"\n' if b'web::fillTriangle' in text else b'')+
        (native_includes(unit) if unit in NATIVE_INCLUDES else b'')+b'#line 1 "'+path.encode()+b'"\n'+text)


def generated_name(unit):
    """Two native folders may hold a file of the same name, but objects share one directory."""
    folder,name=unit.rsplit('/',1)
    taken={path.rsplit('/',1)[1] for path in (*WINDOW_UNITS,*CRT_UNITS)}
    return folder.replace('/','_')+'_'+name if name in taken else name


def source(unit,digest):
    path='upstream/rodecomp/Source/'+unit
    data=(ROOT/path).read_bytes()
    if sha256(data).hexdigest()!=digest:
        raise ValueError(f'Review native window adaptations in {path}')
    return path,data


def dialogs():
    path,data=source('UI/Acceptance/UIChooseSellBuyWnd.cpp',
                     'e871f9017be9a73b2781bd228b2052fae88ba0f235ba1530df0a9fb28e60b4e1')
    lines=data.splitlines(keepends=True)

    def replace(first,last,expected,text=b''):
        # Keep the line count, so diagnostics still name the native line.
        if expected not in lines[first-1]:
            raise ValueError(f'Unexpected native code at {path}:{first}')
        added=text.splitlines(keepends=True)
        lines[first-1:last]=added+[b'\n']*(last-first+1-len(added))

    for i,line in enumerate(lines):
        if line.strip() in (b'#include <direct.h>',b'#include <io.h>',b'#include <mbctype.h>',
                            b'#include "Render/DeviceContext/DCSurface.h"'):
            lines[i]=b'\n'
    # Another unit calls this method, so this owner must emit it.
    replace(765,765,b'__forceinline UIBitmapButton* UIFrameWnd::AddNumberedButton',
            b'UIBitmapButton* UIFrameWnd::AddNumberedButton(int id, int x, int y, const char* name, const char* tooltip, bool prefix) {\n')
    replace(1766,1771,b'HGLOBAL memory',b'  if (copyGameCode(this->m_code.c_str())) {\n')
    replace(1772,1774,b'EmptyClipboard')
    # Item descriptions are read into a temporary; the viewer keeps its lines.
    replace(4077,4077,b'new char[size + 1]',b'      std::vector<char> storage(size + 1); char* text = storage.data();\n')
    replace(4085,4085,b"text[0] == '%'",b'      if (web::bookColor({text,size})) {\n')
    # Page zero would index before the first line.
    for number in (4122,4156):
        replace(number,number,b'this->m_page > this->m_pageCount',
                b'    if (this->m_page < 1 || this->m_page > this->m_pageCount) {\n')
        replace(number+1,number+1,b'this->m_page = 0;',b'      this->m_page = 1;\n')
    replace(4134,4136,b'new char[',b'''        const std::string text = g_serverLanguage->CharsetPrefix(true) + this->m_lines[line];
        this->m_viewer->SendMsg(nullptr, UM_SETTEXT, reinterpret_cast<std::intptr_t>(text.c_str()), 100, 0, 0);
''')
    # Whisper logs become browser downloads instead of files beside the client.
    replace(5121,5126,b'char path[2048]')
    replace(5136,5144,b'std::sprintf(path',b'''  name += ".txt";
  const char* path = "whisper.txt";
  if (this->m_chatHistory->SaveChatLog(path) && saveDialogChat(path, name)) {
    const std::string message = name + " was sent to the browser downloads.";
''')
    replace(6550,6561,b'_setmbcp',b'  const int width = web::nameWidth(name);\n')
    replace(9741,9741,b'new char[110]',b'  char title[136];\n')
    replace(10007,10008,b'sprintf_s(cursor',
            b'''  const int written = remaining > 0 ? std::snprintf(cursor, remaining, LookupMessage(MSI_EA_OBTAIN), item->quantity) : -1;
  if (written > 0 && written < remaining) {
''')
    # Another unit calls this method, so this owner must emit it.
    replace(10445,10445,b'inline int CSession::GetTraitStat',b'int CSession::GetTraitStat(int type) {\n')
    # Callers copy the result at once. Markers may make it longer than the input.
    replace(12260,12262,b'char* segmentBuffer',b'  static std::string result;\n  result.clear();\n')
    replace(12267,12267,b'marker != nullptr',b"    if (marker != nullptr && end - marker >= 3) {\n")
    replace(12271,12273,b'std::strcpy(segmentBuffer',b'      result += segment;\n')
    replace(12276,12276,b'return result;',b'  return result.data();\n')
    text=b''.join(lines)
    text,copies=re.subn(rb'const int error = strncpy_s\(\*cursor, \*remaining, (LookupMessage\(\w+\)), _TRUNCATE\);\n *if \([^\n]*\n[^\n]*\n[^\n]*\n[^\n]*\n *\}',
                        rb'web::appendSegment(*cursor, *remaining, \1);\n\n\n\n\n',text)
    if copies!=5: raise ValueError('Unexpected item name truncation')
    # These helpers take array references: an unsized destination cannot compile.
    for name,bounded in ((b'sprintf',b'sprintf_s'),(b'strcpy',b'web::copyText'),(b'strcat',b'web::appendText')):
        text=text.replace(b'std::'+name+b'(',bounded+b'(')
    (BUILD/'modes/UIChooseSellBuyWnd.cpp').write_bytes(
        b'#include "mode_dialogs.h"\n'+native_includes('UI/Acceptance/UIChooseSellBuyWnd.cpp')+b'#line 1 "'+path.encode()+b'"\n'+text)


def navigation():
    path,data=source('Contents/Navigation/NavigationRoute.cpp',
                     'f92bed38609e548f577fdd9a2178e58fbc5c54cb02c2ad41ec7b4b7dc915a9d0')
    size=b'static_cast<int>(bracketed.size())'
    if data.count(size)!=1: raise ValueError('Unexpected native route label conversion')
    # The native label buffer holds 100 characters, including its terminator.
    (BUILD/'modes/NavigationRoute.cpp').write_bytes(b'#line 1 "'+path.encode()+b'"\n'+
        data.replace(size,b'static_cast<int>(std::min<std::size_t>(bracketed.size(), 99))')
        # Another unit calls this method, so this owner must emit it.
        .replace(b'__forceinline NaviCell CNavigationManager::ParseCell(',b'NaviCell CNavigationManager::ParseCell('))


def generate():
    units=[*WINDOW_UNITS,'--crt',*CRT_UNITS,*(f'build/modes/{generated_name(unit)}' for unit in ADAPTED_UNITS),*SERIAL_UNITS,*C_UNITS]
    names=[unit.rsplit('/',1)[-1] for unit in units]
    repeated=sorted({name for name in names if names.count(name)>1})
    if repeated: raise ValueError(f'Units share an object name: {repeated}')
    _,data=source('UI/Lists/UIScrollBar.cpp','d591bc8f283dce9eb019beac45f4a2e161a0b89a0dfd33c73ff44864f10bf865')
    log=b'std::fopen(path, "w")'
    if data.count(log)!=1: raise ValueError('Unexpected chat log output')
    (BUILD/'modes/UIScrollBar.cpp').write_bytes(
        b'#include "mode_files.h"\n'+native_includes('UI/Lists/UIScrollBar.cpp')+b'#line 1\n'+data.replace(log,b'web::openFile(path, "w")'))
    _,data=source('UI/Items/UIItemWindows.cpp','8ce68b72377b166dc0a33510ecfe8d4ecfb100b4b1ae49e60c241a28752171ba')
    lines=data.splitlines(keepends=True)
    lines[3792:3794]=[b'  static thread_local char buffer[0x800];\n',b'\n']
    lines[3796]=b'  std::vsnprintf(buffer,sizeof(buffer),format,arguments);\n'
    for number in (5503,5619):
        lines[number-1]=lines[number-1].replace(b'std::max(',b'std::max<std::size_t>(')
    for number in (747,5628):
        lines[number-1]=lines[number-1].replace(b'FormatGroupedInteger(a,',b'FormatGroupedInteger(static_cast<int>(a),')
    (BUILD/'modes/UIItemWindows.cpp').write_bytes(b''.join(lines))
    dialogs()
    navigation()
    for unit in ADAPTED_UNITS: adapt(unit)
    # The compile step reads this file: the list is too long for a Windows command line.
    (BUILD/'modes/units.txt').write_text('\n'.join(units)+'\n',encoding='utf-8',newline='\n')


if __name__=='__main__': generate()
