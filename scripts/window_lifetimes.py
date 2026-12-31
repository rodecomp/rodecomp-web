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
    'UI/CashShop/UIMileageWnd.cpp':('57f330b08b99fd6af9e9e45e66e387c91545269fdf18340acd07dd6d0604e766',((b'std::max(3600 - c, 0)',b'std::max<int>(3600 - c, 0)'),)),
    'UI/Text/UITextViewer.cpp':('150051a573f964ac9bdf1a98c7f863d94396f949c0c87a8d2f68685ccb67e5c8',((b'std::min(static_cast<unsigned>(limit)',b'std::min<std::size_t>(static_cast<unsigned>(limit)'),)),
    'UI/Lists/UIListBox.cpp':('e82a1b6380650a9ac3fff8f850f4948e960969a146bb2e3d1499d17f4ae65202',(
        (b'    std::strcpy(copy, lines[index].c_str());\n',b'    web::copyText(copy, length + 1, lines[index].c_str());\n'),
        (b'    std::strcpy(line, lines[index].c_str());\n',b'    web::copyText(line, length + 1, lines[index].c_str());\n'),
        (b'    if (line[length - 2] == ',b'    if (length > 1 && line[length - 2] == '),
        (b'    std::sprintf(buffer, "%s%s", prefix, line);\n',b'    std::snprintf(buffer, std::strlen(line) + std::strlen(prefix) + 1, "%s%s", prefix, line);\n'),
       (b'std::min(static_cast<unsigned>(limit)',b'std::min<std::size_t>(static_cast<unsigned>(limit)'),)),
    'UI/Lists/UIChatHisBox.cpp':('b896e61f8c848a06a187bd75d0dc2fa408f85a86cac57024e9c72039572a3cbc',((b'std::min(\n',b'std::min<std::size_t>(\n',2),)),
    # A header declares this function for all units.
    'UI/Items/UIChangeMaterialWnd.cpp':('a017ec52811bbbf5afa4d3b9bd305378384891d8866a974043d629fdb76fb116',((b'static std::string ItemDisplayName(int id) {',b'std::string ItemDisplayName(int id) {'),)),
    # platform/mode_connection.cpp closes the connection.
    'Client/Session/SessionState.cpp':('27469c62215a8fc8586040b03d2ac211eaab5509d455376be3a3de4fc9b8cffa',(
        (b'#include "Client/Session/Session.h"\n',b'#include "Client/Session/Session.h"\n#include <xtimec.h>\n#line 2\n'),(897,909,b''))),
    'Contents/Effects/Skills/CloudKillEffect.cpp':('21b342e39cca213bc93be3ae21c23e871a13568597d3ca8b1cc8c60acd6fba3c',((b'using AllocListSpriteNode = std::allocator<std::_List_node<CSpriteParticle*, void*>>;\n',b'\n'),)),
    'Contents/Navigation/WorldNavigation.cpp':('030fe3a7a35cb747d75536b7303c309e5f0b58a4e2c6ffdd625864ec1fc86451',()),
    'UI/Window/UIImageTextButtonControl.cpp':('049a9a7c67f0dd84a789e8c20782cc66a1457d36047b5d50c31df614a703495b',()),
    'UI/Quest/UIQuestDisplay.cpp':('a5d3f72c5be47d43b1d9f05c7507ab339f38dd7756e15f1adea1063f41cadd48',()),
    'UI/Party/UISeekPartyListWnd.cpp':('f0633021a72559d13ac5fb23b759cf48e393ad8360668024b4347b18115bc83e',()),
    'Render/Primitives/UIRPData.cpp':('7d99b22cd070009a356297f04871c168feed0761531bfe7bfc5ed7cd0b3b05d3',()),
    'Contents/Models/ModelNode.cpp':('a40b6cfb1e8a91b4a35cfb70a3256350b1b085e5a26e88fb86bef1cdddaf77bc',()),
    'Contents/Map/TownInfoMgr.cpp':('20614b3af060a2521bf1d036d2f07cd463fca83d506d9bbeddfe5c0d4a321b39',()),
    'Contents/Items/ClientItemLists.cpp':('7e326f69556a2fed010bf4a1a9d3085688c83cbd302219f93da1d51adb201530',()),
    'Contents/Quest/RenewQuestMgr.cpp':('b52c187adaaf10ad56497b959eeecb6f9af1341683cd28e1275724699e25778e',()),
    'Contents/Party/PartyBookingMgr.cpp':('652aa436446b9bf9d905747f2746f9153fb8fe8eeabdb0ffba7d05163c2a6c30',()),
    'Contents/Map/MapSkyMgr.cpp':('03a8ca08d330d8e4af15a48ff3d132b364153926d5b8464f5c5e42df5fa841a4',()),
    'Contents/Jobs/JobNames.cpp':('7b599b0459f54e232d53015a32a95693d88d1144d4ce3dd10752ba2d0764ed3d',()),
    'Contents/Guild/GuildInfo.cpp':('0a2c415b93604f82d66aac6d83f052273b678a6da313cbab7d47fcef81a124d8',()),
    'Contents/RuneSystem/RuneSystem.cpp':('9d05548bc968cf8bca514838ab66fcfd0c68bd74265d47f64280b05a213b87e1',()),
    'Contents/Repute/ReputeMgr.cpp':('6b1fa110346413a1fd32d016b1f600dbc4b692d0197c983f7ca63954a01c4fa7',()),
    'Contents/Events/CheckAttendanceMgr.cpp':('a9b26032f2ab57cca9010cf567ccfd971e5f55e9b1f0e76f218b846cd600c321',()),
    'Contents/Effects/Core/EffectLists.cpp':('ab1966edbe1a23022cd7c642e15b029bff8e5e17d6dbdd99c96209d09474cef2',()),
    'UI/GameSettings/GameSettingsUI.cpp':('21f2dc8eed0516f63948a5a975b288485ffc4791d18fa76d515f3ab4358fce2b',()),
    'Resource/Models/AnimatedModelResource.cpp':('2357f53ca94bb1feebc4e7e05cef0bedf26d4f5e2613726d960cdc3604988737',()),
    'UI/Window/UIControl.cpp':('569290a56186f8b349ad7b0e6ca538feace3bd8caf70b8a0f5c35c846f00b80a',()),
    'UI/Window/FrameSkin.cpp':('e6ea76f52b85a0d21676b71efec8978f50a674b07bdb27a75ac14dbf0ac41127',()),
    'UI/Cooldowns/CooldownOwner.cpp':('4ecb26401a9403b9e2dbf12691941031fdd29dfb2de875087eca8abfee4f3a2a',()),
    'Contents/Effects/EffectResourceSwitcher.cpp':('c70b3b32b8d92b4dd1ea5dd0bc4e3eb18128d35eae0cf0a9244b86f4b152286c',()),
    'Contents/Messenger/UIDragMiniPartyWnd.cpp':('b59e6ae5148351ba52ce38402343fc37a87f625b60bef662e243d680723852a8',()),
    'UI/Window/UIRegisterMgr.cpp':('e4c20527e30588c0a4e52afdc5e52e72b219f0b0f59df7522f18db6140b3c63e',()),
    'UI/GameSettings/UIHotkeyGuideWnd.cpp':('4a4966947657f715cf3b060e6f658f93164cd8f52138315f3b13f932582d53f2',()),
    'Contents/CashEmotion/CashEmotionActions.cpp':('ea77b54c3709c5fc3dfed31f82bd0b1be087b460ccd48a0916e37b40c47873a4',()),
    'UI/Chat/UIChatRoomTitle.cpp':('461fbd29b991b0d4a0219809c9c6be8be4cb07f27d0bb3b8c6ea112f95e9fdcd',()),
    'UI/Navigation/UINavigationWnd.cpp':('6030feb3fbd91073ef3aae318447787f201aa8e9932c511df00d542cceac505e',()),
    # This layout check describes the 32-bit Windows build only.
    'UI/Shortcuts/ShortcutCooldowns.cpp':('54f0f193417a037467a3286f7077ad81da42ff05e35ce826e45ed0497c62b7c7',(
        (b'  static_assert(offsetof(UIRoMapWnd, m_kafraBounds) == 0x218);',b''),)),
    'UI/Edit/UIEditBoxEx.cpp':('f78e630a5239366377e89c03ea54c672a0623fb9f9ecd2c8e65d6efa7ef1da80',(
        (b'std::clamp(this->scrollPosition + a,',b'std::clamp<int>(this->scrollPosition + a,'),)),
    'UI/Guild/UIGuildWnd.cpp':('a5b816d01dec5f802b062e29c75f90cbe5c60013279600c2733990c5ca4043d6',(
        (b'request = {g_guildInfo.m_guildId, target.accountId',
         b'request = {static_cast<std::uint32_t>(g_guildInfo.m_guildId), target.accountId'),)),
    'UI/Achievement/UIAchWnd.cpp':('5a9588fcca3cd73223842d0ff51cfd9905af679c7552ed84ba71d937faeab37e',(
        (b'std::min(static_cast<unsigned>(viewer->geometry.height + first)',
         b'std::min<std::size_t>(static_cast<unsigned>(viewer->geometry.height + first)'),
        (b'std::min(static_cast<unsigned>(viewer->geometry.height / viewer->lineHeight',
         b'std::min<std::size_t>(static_cast<unsigned>(viewer->geometry.height / viewer->lineHeight'))),
    'UI/RuneSystem/UIRuneSystemWnd.cpp':('6be9b22046f9218c3b0cabf1f4e4b8f1538226b6f600d879fbea052b69827c98',(
        (b'std::max(argument1 - this->visible, 0)',b'std::max<int>(argument1 - this->visible, 0)'),)),
    'Contents/Tables/ForbiddenWords.cpp':('258708c9791d74ef02abb21c0278d3af35ad7718648cbb8f02c917a5072fcb25',(
        (b'#include <atlexcept.h>',b''),(b'#include <mbstring.h>',b''))),
    'Contents/Items/EnchantMgr.cpp':('33b62905234b2e81ed4ef9ec0217d998f11bf59396e6a811bb5e9dfff1b378c2',(
        (b'using TreeNodeEnchantRandomUpgradeInfo = std::_Tree_node<std::pair<int const, EnchantRandomUpgradeInfo>, void*>;',b''),
        (b'using AllocTreeNodeEnchantRandomUpgradeInfo = std::allocator<TreeNodeEnchantRandomUpgradeInfo>;',b''))),
    'Contents/CashEmotion/CashEmotionMgr.cpp':('1af15e3ea10f1329c09cca4f1ccd596563780f7741b50de89db545d742738648',()),
    'UI/CashEmotion/UICashEmotionWnd.cpp':('5e05296d06d38b01118b172df2ac1b008f3138df208fbd92d00c7feeadedadf3',()),
    'Utility/Cipher/Rijndael.cpp':('193eeeffa05dc741f54726d38cd77d89f6b54f67ec2959e130dbc320b36f16a1',()),
    'Utility/Math/ClientAngles.cpp':('b93a9aa88cf9ea0f0f1d5498dfca1f710cae9671ad88d996027d5d7aa84e6376',()),
    'Contents/Skills/GraffiSkill.cpp':('b6b3156158e65807296c71cfb1b8fd33ad92583ffcc66c508fc077665661195c',()),
    'Resource/World/WorldResource.cpp':('7a6a1c082e60c123fd71578b2aa2b4ae9d618f78a5c159cd76477347283e6e93',()),
    'Contents/Effects/Particles/Particle.cpp':('480256a464476fefa136f9ceaf1ed4d7391d347d5d076fbc368fe17fa1dff96a',(
        (b'_splitpath(name.c_str(), nullptr, directory, nullptr, nullptr)',b'web::copyDirectory(directory, name)'),)),
    'Contents/Schedule/EmotionSchedule.cpp':('18d71f2068b89750912d9b70fb9dee953d7ca6cd7fba8fcaf99ebe1bcae9ea59',()),
    'UI/CashShop/UICashShopWnd.cpp':('566007b4f8c49d1151f526c6dbd0fcc85ac89b49e976545e368473d321a08603',(
        (b'_countof(tooltips)',b'std::size(tooltips)'),
        (b'reinterpret_cast<LPBYTE>(',b'reinterpret_cast<BYTE*>('))),
    # A server-supplied name must never be used as the format.
    'Client/Mode/GameModeHandlers.cpp':('365dac5767ac9247c87fb16646539c014d8c5089253362a69535d6e38ed329c4',(
        (b'char* name = g_session.m_homunName;',b'auto& name = g_session.m_homunName;',2),
        (b'std::sprintf(name, packet->name);',b'web::copyText(name, sizeof(packet->name) + 1, packet->name);',2))),
    'Client/Mode/GameModePackets.cpp':('bbec5785378bb3781ae5ff9c6821c1974485abb93fe69d0a9a2b004a613389a2',(
        (b'    g_forbiddenWords.Mask(name, &(std::string&)std::string(""));\n',b'    std::string replacement; g_forbiddenWords.Mask(name, &replacement);\n',2),
        # A trailing lead byte must not step over the terminator.
        (b'if (IsDBCSLeadByte(*cursor)) {',b'if (IsDBCSLeadByte(*cursor) && cursor[1]) {'),
        (b'sprintf(reinterpret_cast<char *>(window->m_petName), packet->name);',
         b'web::copyText(reinterpret_cast<char *>(window->m_petName), sizeof(window->m_petName), packet->name);'))),
    # The desktop unit includes ATL without using it.
    'Client/Mode/GameModeNotices.cpp':('beec4a0978487b4754889bc1b9259cff6b5790633252c14c34dab80847ee2e21',(
        (b'#include <atlbase.h>\n',b'\n'),(b'#include <statreg.h>\n',b'\n'),
        (b'std::strcpy(reinterpret_cast<char*>(item.recordName)',
         b'std::strcpy(reinterpret_cast<char (&)[sizeof(item.recordName)]>(item.recordName)',2),
        (b'std::strcpy(reinterpret_cast<char*>(item.recordDate)',
         b'std::strcpy(reinterpret_cast<char (&)[sizeof(item.recordDate)]>(item.recordDate)',2))),
    # Virtual methods come from mode_game.py. Web addresses go through the page, which may refuse them.
    'Client/Mode/GameMode.cpp':('4fff9638c70f8617030eb3b6e2d603a7cc7372421bc116393923bfaf7d371171',(
        # Only the extracted message handler uses these copies.
        (1730,1774,b''),
        # The log lives in the client directory; read back what was written there.
        (11341,11348,b'  int size = 0;\n  web::copyText(path, name);\n'),
        (11351,11351,b'  if (file.Open(path, 0, false, false)) {\n'),
        (b'#include "Client/Browser/WebBrowser.h"\n',b'#include <shellapi.h>\n'),
        # The native actor would use a model that never loaded when the content lacks its file.
        (b'if (std::strstr(jobName, ".gr2") != nullptr) {',
         b'bool ResourceExists(const char*, bool); if (std::strstr(jobName, ".gr2") != nullptr && ResourceExists((std::string("model\\\\3dmob\\\\") + jobName).c_str(), false)) {'),
        (b'std::sprintf(directory, "%s\\\\Chat", g_applicationDirectory);',
         b'std::snprintf(directory, 2048, "%s\\\\Chat", g_applicationDirectory);',2),
        # Nothing calls this registration of the installation folder.
        (8089,8101,b''),
        (b'''      GetCurrentDirectoryA(sizeof(path), path);
      char* data = std::strstr(path, "\\\\data");
      if (data) {
        std::memcpy(path, path, data - path);
      }
      std::strcat(path, "\\\\TraceAI.txt");
''',b'      std::strcpy(path, "TraceAI.txt");\n\n\n\n\n\n'),
        (b'''    CWebBrowser* browser = g_windowMgr.activeBrowser;
    if (browser) {
      browser->ShowAuxiliary(browser->auxiliaryVisible == 0);
    }
''',b'\n\n\n\n'),
        (b'''    CWebBrowser* browser = g_windowMgr.EnsureSpecialBrowser(g_renderer->viewport.width, g_renderer->viewport.height);
    if (browser) {
      browser->Navigate(parts[0].c_str());
    }
''',b'    ShellExecuteA(hWnd, "open", parts[0].c_str(), nullptr, nullptr, SW_SHOWNORMAL);\n\n\n\n'))),
    # Browsers cannot install the remote EOT fonts; the text service picks its own.
    'Contents/Messenger/ClientMessenger.cpp':('9a362de1bac9ce1f47582a5fca7daa5f370fb68ec785b6ecbf39926d82d0830d',(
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
    'Contents/Skills/SkillActionInfo.cpp':('4f63950fabb6f86f03add5afed36f824e34ec5ecf430ed8d5a672709090293ba',()),
    'Contents/Actors/Resources/RobeResources.cpp':('34e252fe3be5af6179a9f4487166e12fb37daf6e9b13f0090e1294f09fc33408',()),
    'Contents/Navigation/NpcLocationRadius.cpp':('15f0faf1d6b9428dd6a11f50d9f63d19415a217b66739b64eac05fb011ad6bc9',()),
    'Contents/Pet/PetStrings.cpp':('c1886aa6e54ced23b6c3981938e302cdf958addb1e0a6c3ba01f72b64660a0c6',()),
    # The native decoders trust their input; mode_images.h rejects files that would leave it.
    'Resource/Bitmap/BitmapImage.cpp':('49ae5e03b220daaf32b48f23ba183c8e72e755773901106355711dfce8d74477',(
        (b'#include <windows.h>\n',b'#include "mode_images.h"\n'),
        (b'DecodeBitmap(const void* input, int, bool iconOnly) {',b'DecodeBitmap(const void* input, int size, bool iconOnly) {'),
        (b'  const auto* data = static_cast<const unsigned char*>(input);\n',
         b'  if (!web::validBitmap(input, size)) return false; const auto* data = static_cast<const unsigned char*>(input);\n'),
        (b'DecodeTga(const void* input, int) {',b'DecodeTga(const void* input, int size) {'),
        (b'  const auto* source = static_cast<const unsigned char*>(input);\n',
         b'  if (!web::validTga(input, size)) return false; const auto* source = static_cast<const unsigned char*>(input);\n'))),
    # The native function reads uninitialized pixels after a failed header.
    'Resource/Bitmap/BitmapImageJpeg.cpp':('6f93b29d4cb38d202801a97e4525fc8272c11db7b7164ab8c78cc8b94bc7ff0d',(
        (b'      this->image.pixels = nullptr;\n      return false;\n    }\n  }\n',
         b'      this->image.pixels = nullptr;\n      ijlFree(&properties); return false;\n    }\n  } else { ijlFree(&properties); return false; }\n'),)),
    'Resource/Bitmap/BitmapImagePng.cpp':('8033ee38ef54b34de88737d05f2a2aa43d55302da704225261f5a3300bd3175b',(
        (b'  if (data) {\n',b'  if (data && bytes >= 8) {\n'),
        (b'    *_errno() = 22;\n    _invalid_parameter_noinfo();\n',b'    return false;\n\n'),
        (b'    static_cast<std::istream*>(png_get_io_ptr(png))->read(reinterpret_cast<char*>(output), bytes);\n',
         b'    if (!static_cast<std::istream*>(png_get_io_ptr(png))->read(reinterpret_cast<char*>(output), bytes)) png_error(png, "Truncated PNG");\n'),
        (b'  const unsigned colorType = png_get_color_type(png, info);\n',
         b'  if (static_cast<std::int64_t>(this->image.width) * this->image.height > 16777216) png_error(png, "PNG too large");'
         b' const unsigned colorType = png_get_color_type(png, info);\n'))),
    'Resource/Sprites/ImfLayerIndex.cpp':('4bf5d3a57ee560bbfd4ab0f5c41656b81b6ae09e3de5ac9d11205105b537e360',()),
    'Contents/Emblems/EmblemCacheRaw.cpp':('efd6e57cd7e328a48a9b13e947287e2cc515b9c9d68c2d594e7d17496c562e0b',()),
    # A missing notice has no text, and the line table has a fixed size.
    'UI/Dialogs/UINoticeWnd.cpp':('746ff0ad13c61b98960555ca9416243c7c68405f227d19288b001db9a9e7a47f',(
        (b'  std::fseek(file, 0, SEEK_END);\n',b'  if (!file) return; std::fseek(file, 0, SEEK_END);\n'),
        (b'      if (end != 0) {\n',b'      if (end != 0 || lineCount >= 9999) {\n'))),
    'Contents/Messenger/EquipmentProperties.cpp':('a99b6acb0c6e96a1cdc13dcb607e783663e7969c831b6215b3f4a5680df08215',(
        (b'#include "Render/Text/EmbedFont.h"\n',b'\n'),)),
    'Contents/Messenger/EquipmentPropertyStore.cpp':('f6c8f33a0b7ec57ea81504238576c872a390c0d56b45f4908b3836266c568231',(
        (b'#include "Render/Text/EmbedFont.h"\n',b'\n'),)),
    # The rest of these units is already extracted.
    'Contents/Items/ItemLink.cpp':('ce2b6decd8a6a14d300dd52ba2e0a7051b7d13a4614c707547c7f40c3fb80217',()),
    'Contents/Actors/GroundScope.cpp':('a182c9450565ea63d6fa986c280fde91426c97226a42d52d055a0fbff23a7658',()),
    'Contents/Sprites/SpriteLayerDepth.cpp':('927c74b218ec3aeb77e61b76d3f95fd3712a26deffd3d497125fd9976aaca95e',()),
    'UI/Window/FrameFocus.cpp':('33df431849e915371762c58eaa2bb9f4fb51381184e95fe7bda3a44c7038ff07',()),
    # Names are text, never formats, and may fill their packet field.
    'Network/Packets/ActorNamePacket.cpp':('587362b54da78064c32a78976f67833db51d93ec585491e703a20b6b6be37c7d',(
        (b'std::sprintf(g_session.petName, packet->name);',
         b'web::copyText(g_session.petName, sizeof(packet->name) + 1, packet->name);'),
        (b'window->nameEdit->SetText(packet->name);',b'window->nameEdit->SetText(g_session.petName);'))),
    # Every caller of the speech functions passes 256-byte buffers.
    'Contents/Monster/EnemyMonsterTalk.cpp':('016b6a0a50bdf52236581aa12c07be02cd4ed1c1508c18701fe5d3bfcb30d622',(
        (b'std::sprintf(text, "");',b"*text = '\\0';"),
        (b'std::sprintf(line, talks[std::rand() % count]);',b'std::strcpy(line, talks[std::rand() % count]);'))),
    'Contents/Pet/PetTalk.cpp':('0d72d39a9ce84d394914463bc5600b541ee1c6a97d0a29a8a70cab083f82d103',(
        (b'std::strcpy(text, talks[std::rand() % count]);',b'web::copyText(text, 256, talks[std::rand() % count]);'),)),
    # The input text may start one byte into its buffer.
    'Contents/Monster/MonsterSpeech.cpp':('97d69add4dd0781e94e28254479175223f96f251facf4cc3b254445c104da89e',(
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
    'UI/Chat/UINewChatWnd.cpp':('a52cc75c4e58aa9d0ec406ae1b21cb0e07ceb37e7672296ab0b818374c4ce7b3',()),
    'UI/Shortcuts/ShortcutPainting.cpp':('a9a7bfe938e04763a90e38ed99faad82b4f7f9586dd65a9d1b8da3f71f731840',()),
    'UI/Items/UISwapEquipmentWnd.cpp':('018d6bc7bd325dd12cab3dd955eb644053b607986615b3493d9c02ce7136437d',(
        (b'LookupMessage(MSI_EA5), item.DisplayName(0))',b'LookupMessage(MSI_EA5), item.DisplayName(0).c_str())'),)),
    # The worker has a single thread, so one buffer is enough.
    'File/MapName.cpp':('1d324990f8b5540f2944d98af314511e91a51b02451dd9e33b676271e337c903',(
        (b'reinterpret_cast<std::intptr_t>(GetCurrentThread())',b'0'),
        (b'_snprintf_s(output.data(), output.size(), _TRUNCATE, ',b'std::snprintf(output.data(), output.size(), '))),
    'Contents/Messenger/MessengerMember.cpp':('ea82a6af3a65c2eb54caafb757b97f9c46c837f157c701df90cc97f2c5c81475',()),
    'Contents/Models/ModelKeyframes.cpp':('401804ff55e7c940ad8a0190248aa7539f12f9ceb793fd1d0870f97ce2a2282b',()),
    'UI/Window/FrameTextCache.cpp':('0470e39ee8d6ddbc20b265e9352b35f60fd7657fb0c18a8fd1fd7e9a5e16a391',()),
    'UI/Navigation/NavigationLink.cpp':('c1b66900f430502c0dc0c4df023a3e97148604094a36b575ec22b9e8b1ea6b95',(
        (b'#include <atlbase.h>\n',b'\n'),(b'#include <statreg.h>\n',b'\n'))),
    # The rest of these units is already extracted by mode_login.py or mode_windows.py.
    'UI/Window/WindowOrdering.cpp':('2307cc2370396694e98a6548fd34edb5cc88c38696df222aba7daac687db313b',()),
    'UI/Window/WindowTitlebar.cpp':('d288e31723cbde98215834f20fb3ce1a6f98015ffff0f99908d330787acf7e01',()),
    'UI/Window/InputFocus.cpp':('a03a7931a4772006867031fa23c344b6b301312ff3280ed594eff0fcb1b327b4',()),
    'UI/Text/UIStaticText.cpp':('ecf7c80bdbdc5bf1472274504bca413f5a7dc2e1de81c4c5c439ab3148af0b58',()),
    'UI/Lists/UIDropDownBox.cpp':('e1da454546bd64a25c53d601f6d1a98e4016b517b8e9794bfab328527206ad6d',()),
    'UI/Buttons/UITextButton.cpp':('66e848deab3048147a07128165b82872b80cb37ed3b1ce437dabbc24f7256ec8',(
        (3542,3542,b'  const int end = static_cast<int>(std::min<std::size_t>(\n'),
        (3062,3062,b'  const int end = static_cast<int>(std::min<std::size_t>(static_cast<unsigned>(limit), this->lines.size()));\n'),
        (b'std::min(static_cast<unsigned>(this->geometry.height / this->lineHeight',b'std::min<std::size_t>(static_cast<unsigned>(this->geometry.height / this->lineHeight',5),)),
    'Utility/Cipher/AES.cpp':('b5c747483c59bb83d71d4ffbd7237f230707423c4d4609abfe95134451baa3ed',()),
    # The DC of a worker surface is its BitmapPixels, as in mode_text.cpp.
    'UI/Window/UIWindow.cpp':('029b8ca0ec98481480b370157bb51fbeacb685a9388740a18ab586f5212ca71b',(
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
    'UI/Window/UIFrameWnd.cpp':('6083c40678e2aed9c931ea11659eb853e60183765ae58bf2f4f47887c7cd8730',()),
    # The trace log lives in the client directory; read back what was written there.
    'Contents/Actors/MercenaryAI.cpp':('bf4f2e81e89063ce32fcf646025a82e43da686258582f09e3f22eec7c46b11f0',(
        (b'GetCurrentDirectoryA(sizeof(path), path);\n  char* data = std::strstr(path, "\\\\data");',
         b'std::strcpy(path, "TraceAI.txt");\n'),
        (b'  if (data) {\n    std::memcpy(path, path, data - path);\n  }\n  std::strcat(path, "\\\\TraceAI.txt");\n',b'\n\n\n\n'),
        (b'file.Open(path, 0, true, false)',b'file.Open(path, 0, false, false)'))),
    # Only the extracted login window uses the IME.
    'UI/Dialogs/UIMessageBox.cpp':('0864287b9229188cd9f97a5865a48857631ad95b665e45f9a9ce5856162be561',(
        (b'#include <intrin.h>\n',b'\n'),
        (b'#include <imm.h>\n',b'\n'),
        (b'std::strftime(text, 128,',b'std::strftime(text, sizeof(text),'),
        (b'char* const name = g_session.m_homunName;',b'auto& name = g_session.m_homunName;',2),
        (b'std::sprintf(name, g_session.GetJobName(',b'std::strcpy(name, g_session.GetJobName('),
        (b'std::sprintf(name, this->nameEdit->Text());',b'std::strcpy(name, this->nameEdit->Text());'))),
    'Client/Mode/ModeScreenshot.cpp':('d82c7b0b95c891d075f917314f7ef65b9a8941628dbf76638ac2aced011e5308',()),
    # Chat logs become browser downloads instead of files beside the client.
    'UI/Shortcuts/UIShortCutWnd.cpp':('ae4d1a7019d441358fbe58fabacbe7b622bcc351eeda06b5c181944f3431a3ca',(
        (b'(std::min)(160u, this->fieldNames.size() * 16)',b'std::min<std::size_t>(160, this->fieldNames.size() * 16)'),
        (b'(*tab)->SaveChatLog(path)',b'(*tab)->SaveChatLog(path) && saveDialogChat(path, "Chat_" + name + ".txt")'),
        (b'->ChatBox()->SaveChatLog(path)',b'->ChatBox()->SaveChatLog(path) && saveDialogChat(path, "Chat_" + name + ".txt")'),
        (b'#include <direct.h>',b'#include "mode_dialogs.h"'))),
    'Contents/Emblems/GuildEmblemLookup.cpp':('6288a9811cb3bee002eb7c5dd944b3c3b7fd7af2b68223c982d2f7156662efc0',()),
    'Contents/Hotkeys/EmotionHotkeys.cpp':('3444f3a572ccf0222d4503725ac0901ec10fbf0f73b1899ebd4dea7416cea2a8',()),
    # An actor whose Granny model is missing gets a placeholder sprite.
    'Contents/Sound/SoundMaker.cpp':('a34736e4f3685e04a2e60bbf982805558853e7ed6a2cef1b9ac3eded93fa2d72',(
        (1099,1099,b'  void useGrannyPlaceholder(const char*, char (&)[128], char (&)[128]); useGrannyPlaceholder(g_session.GetJobName(job, -1), spriteName, actionName);\n'),)),
    # The browser cannot run the external archive extractor; zipped skins stay unprepared.
    'Contents/Skin/SkinInfo.cpp':('29a4a93bc7d9ba4853fd1e3e77434067ef37ec568fcddceaa91ce8022c602241',(
        (b'#include <process.h>',b''),
        (b'  _spawnl(_P_WAIT, "runzip.exe", "runzip.exe", arguments[0], arguments[1], arguments[2], arguments[3], nullptr);',b'  return;'))),
    'Contents/Skin/SkinMgr.cpp':('1d249e39ae452536da7430dc97b3b2b8096edb7ad6a1d379ef1f5e2d9035f562',()),
    'Contents/Skin/SkinCatalog.cpp':('d2b645e349285c2fa524f78d489b26caeb493ccdc7795691ed148fb5fff5bfad',()),
    'Script/LuaFileOperations.cpp':('3963f617850673cf7a9fe4d0512082fb36973551df701c001a04c0632685605c',()),
    'Contents/Guild/GuildTip.cpp':('4f406c1584d135f53b41b1e00bcf3c17e374f508726f63fa091e30275cb9e147',()),
    'Contents/Tables/TipOfTheDay.cpp':('3447efa66ead95f012008ba82f3641c5f01bc7ad85357c2dd432be19ef47ca55',()),
    'UI/Dialogs/UIEditctrlWnd.cpp':('60d044eed71ffd01fdb08c6c844216679fdd1a1110c2ebf6161435bfbe43224b',()),
    'UI/Navigation/UINavigationV4Wnd.cpp':('1911c363397173ef3e46a3b262e24427d9bdde0ca328dadd6f825f996da87757',()),
    'UI/StylingShop/UIStylingShopWnd.cpp':('e49ba001453a3d66c9afbe74cd0d2bdec70efafb0fbe52aef8e3df748400b61c',()),
    'Contents/Tables/MessageTable.cpp':('f3ea6bdc8bd1d8b4dfe02dc8ab3deff4072fe0b3a2e65e3488ea8a97cd02dc69',(
        (b'#include <intrin.h>',b''),
        (b'using MessageBucket = MessageMap::_Unchecked_iterator;',b''),
        (b'void FillMessageBuckets(MessageBucket* first, MessageBucket* last, const MessageBucket& value);',b''))),
    'Client/Session/SessionAchievements.cpp':('f8532acee40d1d6f952d883dda3a6dabe232d4625f385afa289b6e673916380d',()),
    'Contents/UserData/CharacterConfigSave.cpp':('f33f01f7f4485ffc2a0d0368719aa6934db52f006582dc4e8e76ba5cd5f1715a',()),
    'Contents/Effects/Core/EffectMemoryMgr.cpp':('11a405e63fed0757c112e5e3ae175f2fc4e0e9bd7e65ee0465c026717db4e5cc',()),
    'Contents/UserData/AccountLinkedUserDataMgr.cpp':('b0dff2e0795c65bcd97523dbcfded93bbfbb425171ebc1f50e0ec1cbfde6436b',()),
    # The browser heap has no compaction service.
    'Render/Textures/TextureCache.cpp':('d2249c37ece4f25f5eb51c58ee175a455e581ffbfe22258f7433f8dbc43f0063',(
        (b'  HeapCompact(GetProcessHeap(), 0);',b''),)),
    'Client/Mode/GameModeActorPick.cpp':('7dc2c7478b3716e1c5f78b1cb9abe76a903f5bca107fb8ceebdf2db5f8778530',(
        (b'#include "Client/Browser/WebBrowser.h"\n',b'\n'),)),
    # No embedded browser can be created here, so none may ever be registered.
    'UI/Window/UIWindowMgr.cpp':('a193643389fe40721e2d05a31b21cd3320b302ee4cc6de7c798e3fa047594f38',(
        (1501,1506,b''),
        (b'#include "Client/Browser/WebBrowser.h"\n',b'\n'),
        (b'  PollBrowserWindows(this->browsers);\n',b'  if (!this->browsers.empty()) throw std::runtime_error("Unsupported embedded browser");\n'),
        (1004,1012,b'  if (!this->browsers.empty() || this->specialBrowser) throw std::runtime_error("Unsupported embedded browser");\n'),
        (8276,8310,b''))),
    # Same queue as CRendererDX9::Submit(LightmappedPrimitive*, int).
    'Contents/Ground/GroundLighting.cpp':('f58a3cf149af235f24000d24bc8cc3874bbd912dc5154fe355e9851e11b3aba6',(
        (b'static_cast<CRendererDX9*>(g_renderer)->Submit(primitive, LIGHTMAPPED_QUEUE_FIRST);',
         b'if (g_renderer->fog.supported) primitive->ApplyDepthAlpha(); g_renderer->lightmappedFirst.push_back(primitive);'),)),
    'UI/Buttons/UIBmpRadioBtn.cpp':('9ef059b9dd14661948053cd96f42db0c03387fd31b18cf784b65f78406dcb8a6',()),
    'UI/Replay/UISelectReplayDataWnd.cpp':('64042e8617d6c5470b93a5ef6a8a499d76dc93a50d3856cdd1618197633fdeb1',()),
    'UI/Dialogs/UILocaleTextWnd.cpp':('f956d1bcb6cdf8bc9ea43aab2a3fcedd8cc364eb2dd433add5d4bb080704d6f2',()),
    # Only the Korean profile has an input codec. Startup stops for any other.
    'Contents/Configuration/ServiceConfiguration.cpp':('310c72927a90820a022cd688ed7892caabc46abba1ec926cf21910f31c302dda',(
        (328,425,b'bool initializeServerLanguage();\nvoid InitializeLanguage() { initializeServerLanguage(); }\n'),)),
    'Resource/Bitmap/TextureNames.cpp':('a45e63822a0eed29c8d96c8287666554c96587744c1836eb2f632a370def34f0',()),
    'Utility/Text/TextTokens.cpp':('3f66e6b4362f64dc19e4f1b3dcf3c6dee90ddf772bffa0260264313a1b3da35e',()),
    # The worker has no executable protection, so it takes the native unprotected path.
    'Utility/Random/RandomBytes.cpp':('316cb500ef7a069fb861e6d55d32d16d545029b6405d71b1a48d07ffc2c211c4',(
        (b'#include "Security/ThemidaMgr.h"\n',b'\n'),
        (b'  if (!CThemidaMgr::IsProtected()) {\n    return;\n  }\n',b'  return;\n\n\n'))),
    'UI/Login/UINewSelectCharWnd.cpp':('beb7625c7d894043a92481ecd89eaa5b5422c695048e5612157a9b9e718a78d9',()),
    # A page cannot read network adapters, so it takes the native path for a computer without one.
    'Client/Mode/LoginMode.cpp':('86d7e777ed5a5ea6c695036279e1b19512d7fd2d37caba2828c3f51352e87446',(
        # Nothing calls the error report over UDP.
        (1733,1767,b''),
        # Nothing calls the login that reads a network adapter through NetBIOS.
        (b'#include <nb30.h>\n',b'\n'),(4292,4351,b''),
        (b'#include <iphlpapi.h>\n',b'#include <winsock2.h>\n'),
        (515,523,b''),
        (525,534,b''),
        (3127,3127,b''))),
    'Security/NProtectGameGuardMgr.cpp':('ed1c332abfb5921441d9e51374840805ce13a98c57ebb058588f972adf7c36ab',()),
    'UI/Window/WindowRetirement.cpp':('1f6ee0dae66d27f04c33fe28ebc8651a68a5ceabb42b3029e772749e243b62d7',()),
    'Contents/Configuration/OptionWriter.cpp':('3d06f67216f46310f3314095450e4c698234836685b0d480b1dce78c64753109',()),
    'Contents/Configuration/ScriptOptions.cpp':('4cc1e6930e5ef30b3c6facad886ade415308c79271ee017a5e0e1f2ff4835c29',()),
    'Contents/Effects/Particles/CharacterParticleBundle.cpp':('ff890e4eceffabd252fec36380733ca9818a7400b71426bd40c85646e01022e6',()),
    'Contents/Effects/Particles/EZ2STREffectEx.cpp':('bea512cfccfa2dfa3dd2c893587d1e8a71b3729134d7f942f7f16a8fdb43021d',()),
    'Contents/Effects/Skills/EvilsPawEffect.cpp':('20113b018c355b3f0c5884f724b5d32522799b0997ce73c3b6c03dc7a8ee0132',()),
    'Contents/Skills/SkillLevelRegistry.cpp':('ac576c6c70480b8deb77d40056a52542e23c712e1d40848013390454ff13c466',()),
    'Contents/Actors/Resources/BodyResources.cpp':('ea3cbc4affc7e2191a873c9e645c72b4e92d82205b4718821a21dc83819d1094',()),
    # The backend-independent frame reset and color blend only.
    'Render/DX7/RendererDX7Operations.cpp':('974ffe1675c5614c129c263ab5d8d247f49998bf0c09cea661418475c81c0381',(
        (1,1,b'#include "Render/Renderer.h"\n'),
        (4,8,b'#include "Render/Primitives/RenderCommandPool.h"\n#include "Render/Primitives/RenderPrimitivePool.h"\n'
             b'#include "Render/Primitives/RenderVertexPool.h"\n#include "Render/Primitives/RenderQueues.h"\n'),
        (10,11,b''),(14,17,b''),(23,38,b''),(50,472,b''),(486,516,b''))),
    'Resource/Json/JsonCppLoader.cpp':('4430ec2cf968e1ff75e7fa55d1ecccafa5188b9e523142361e675a5c9df4bdf4',(
        (14,27,b''),
        (b'  vsnprintf_s(',b'  _vsnprintf_s('),)),
    # Manager startup and shutdown only: process checks, patching and WinMain are desktop code.
    'Client/Application/Launcher.cpp':('0170f05cdff0d16f5181f0b98ae89dddabc3bbe1d2ffd0dc9ca5ee4a63a3d6e1',(
        (1,1,b'#include "mode_startup.h"\n'),
        *((line,line,b'') for line in (49,59,63,78,80,93,94,96,98,101,102,103,104,105)),
        (111,152,b''),(169,375,b''),(400,829,b''),(1101,1535,b''))),
    'Contents/Configuration/ConfigMgr.cpp':('258a7accf94abedb72bd8393d4595be42c02e99b762679284bf29a20f3e5fadc',(
        (b'#include "Contents/Configuration/ConfigMgr.h"\n',
         b'#include "mode_startup.h"\n#include "Contents/Configuration/ConfigMgr.h"\n'),)),
    # The native destructor calls libcurl even when the library never loaded.
    'Network/Http/CURLMgr.cpp':('59136bc92e29a07d754000fd5dd83fdad17510c2d3ac7fadec228f9783444b39',(
        (b'  this->globalCleanup();\n',b'  if (this->m_enabled) this->globalCleanup();\n'),)),
    # The character sets only: the page has its own text input.
    'Client/Input/ImeInput.cpp':('e2ca2abcfd990a44962e1bac3175fac400f8661961f46befea7bcbbf4973e6da',((1,155,b'#include "mode_charset.h"\n#include "Utility/Text/LanguageCharset.h"\n'),(207,207,b''))),
    # The resource key only: the content store opens files, so the archive file classes have no use here.
    'Archive/PakName.cpp':('f8477963b8cff1ee852c583c089d84fb0f79b165ceddeb581abaa167a291d412',((1,2,b''),(69,134,b''))),
    # The random numbers only: the content store decodes archives, so no archive keys exist here.
    'Archive/PakAuxiliary.cpp':('536f5078d9bd85f2a85ebebd080d37ea71068c205db107db806f1a72ca864d6b',((25,40,b''),(47,59,b''))),
    # The manager object only. Without its watch thread, IsProtected reports false.
    'Security/ThemidaMgr.cpp':('d8289152ed5bed3557f7e885b125dade1e551a26d892ca14ad5f24261d69894d',(
        (22,40,b''),(100,128,b''),
        (b'#include "Security/ThemidaMgr.h"\n',b'#include "mode_startup.h"\n#include "Security/ThemidaMgr.h"\n'))),
    # Standard C++ requires the specialization to be declared before its first use.
    'UI/ProbabilityTable/UIProbabilityTable.cpp':('0bb38b959dacd7f50a3872e60ed0f6aa2bda638e85f9d93b0fb4d5104fa37321',(
        (115,115,b'template <> void CUIListBoxEx<ProbabilityTable::CUIItem, ProbabilityTable::CItemData>::SelectItem(CUIListItem* item);\n'),)),
    # The browser has no GDI or Winsock exports to compare, so the check counts as failed.
    'Contents/Schedule/CheckGDISchedule.cpp':('7ad83b67a411f9053b282bcfb6694162ee75e90eddbca50050719b950329af2d',(
        (b'#include "Network/Connection/ConnectionRuntime.h"\n',b'\n'),
        (32,41,b'  return false;\n'),
        (47,51,b''))),
    # Fades keep the native 10 ms volume steps. The handle holds the direction and the
    # thread identifier holds the time of the last step.
    'Contents/Sound/SoundMgr.cpp':('46974084aa18e9d85cf24fdfa739f919efa3390a7fd0e61fa922979e7ca097cc',(
        (b'#include <process.h>\n',b'#include <timeapi.h>\n'),
        (80,91,b'  this->fadeThread = reinterpret_cast<HANDLE>(1);\n  this->threadId = timeGetTime();\n  this->fadeExit = 259;\n'),
        (97,108,b'  this->fadeThread = nullptr;\n  this->threadId = timeGetTime();\n  this->fadeExit = 259;\n'),
        (291,293,b''),
        (373,412,b'''namespace web { void stepFade(); }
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
    'Utility/Async/NAsyncWorkMgr.cpp':('039d78822320ab149a80391bf8f024abeb78e142dd02a0026c11bd148692bd1c',(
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
    'Utility/Async/NAsyncWorkQueue.cpp':('c02dc62e6022a796cde310f5c1e2a78b745fadd14b3dc1f1e7c1aa58db148413',(
        (b'  this->m_semaphore = CreateSemaphoreA(nullptr, 0, 0x7FFFFFFF, "");\n  if (this->m_semaphore) {\n    this->m_enabled = true;\n  }\n',
         b'  this->m_enabled = true;\n\n\n\n'),
        (b'  if (this->m_semaphore) {\n    CloseHandle(this->m_semaphore);\n    this->m_semaphore = nullptr;\n  }\n',b'\n'*4),
        (b'ReleaseSemaphore(this->m_semaphore, 1, nullptr);',b'',3))),
    # There is no executable to hash: take the native path for an unreadable file.
    'Network/Packets/ExecutableDigestPacket.cpp':('c5294eac93f84d39ac08920f0bc262da020433218972f430a12f66074352d9fb',(
        (30,32,b'  FILE* file = nullptr;\n'),)),
    # Appended text gets the space left in the native 256-byte buffer.
    'Client/Mode/LoginModeNotices.cpp':('6af0dd388d655bef0d757645e6dc1f8a21f4f57dc66a27b35228ef1bce97e91b',(
        (b'sprintf(text + strlen(text), ',b'std::snprintf(text + strlen(text), sizeof(text) - strlen(text), ',2),)),
    # Another unit constructs these lists, so this owner must emit their setup.
    'UI/AdventureGuide/UIAdventureGuide.cpp':('08cc8709ae1fa000afea41d0b3d0aec4f85df82fedbaa62a8463f6267c5d1520',(
        (2411,2411,b'''}
template void CUIListBoxEx<AdventureGuide::CUIItemInfo, AdventureGuide::CItemData>::OnCreate(int, int);
template void CUIListBoxEx<AdventureGuide::CUIMonsterInfo, AdventureGuide::CMonsterData>::OnCreate(int, int);
template void CUIListBoxEx<AdventureGuide::CUIQuestInfo, AdventureGuide::CQuestInfo>::OnCreate(int, int);
template void CUIListBoxEx<AdventureGuide::CUITabInfo, Guide_Intro::Contents>::OnCreate(int, int);
'''),)),
    # Another unit calls this method, so this owner must emit it.
    'Contents/World/WorldProximity.cpp':('4b3f4a861c7a7c83e6fa7599062fa1bf116116a57596544a70432169e9ac9af8',(
        (b'inline void CWorld::AddPcPosUnindexed(',b'void CWorld::AddPcPosUnindexed('),)),
    # WebGL is the only driver. It takes the DX9 identity, whose queues and settings it follows.
    'Render/DeviceContext/DCSurface.cpp':('1d713915f6a104854c33f0bf0400939adb69590e7dcf12c96bfcbc50c6e1ff5e',(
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
    'Render/Device/RenderAdapter.cpp':('f1c9601365f6dc0e1febb90a830eade07e2c4602a2f04757eecf5a0793a62ec7',(
        (b'#include "Render/DX9/DeviceOwnerDX9.h"\n#include "Render/DX9/RenderSystemDX9.h"\n',b'\n\n'),
        (26,33,b'''  if (backend != RENDER_BACKEND_DX9) {
    return {};
  }
  RenderAdapterInfo adapter = SelectedRenderAdapter();
  adapter.description = "WebGL 2";
  return {adapter};
'''),
        (57,61,b'  selected.backend = RENDER_BACKEND_DX9;\n'))),
    # The page decides the canvas size, so that is the only mode.
    'Render/Device/DisplayMode.cpp':('b094820ed2c1df7acff00c8ad076489bbf6e7f6e08ae75cf2a7ddf67d51ce7b2',(
        (b'#include "Client/Application/Registry.h"\n',b'#include "Render/DeviceContext/DCSurface.h"\n'),
        (37,44,b'''  if (backend != RENDER_BACKEND_DX9) {
    return {};
  }
  const unsigned width = GetRenderSystemHolder()->Width();
  const unsigned height = GetRenderSystemHolder()->Height();
  return {{width, height, 32, fmt::format("{} x {}", width, height)}};
'''),
        (47,60,b''))),
    'Render/DX7/RendererPresentationDX7.cpp':('2b2675a865caa25c2db1d942874bf7949ec536c35543e87feb16a838ca042edf',(
        (b'#include "Render/DX7/DeviceOwnerDX7.h"\n',b'#include "Render/Renderer.h"\n'),
        (b'#include "Render/DX7/RendererDX7.h"\n',b'\n'),
        (b'#include <timeapi.h>\n',b'\n'),
        (14,77,b''),
        (b'  SetTextColor(context.Dc(), color);\n  TextOutA(context.Dc(), x, y,',b'  context.SetColor(color);\n  context.Draw(x, y,'))),
    'Contents/Configuration/ServiceOptions.cpp':('03d6d9bcb81405c76682ae2720de8549fee0cf10dba5f1d790abd8e7a5f69a4c',()),
    # Bitmap surfaces own plain memory. Their DC is the BitmapPixels itself, as in mode_text.cpp.
    'Render/DeviceContext/DCBitmap.cpp':('3bedf15f8d9d86f4c84f3027afcf3d9fcef54083d1e194fa14fd9eff90ccd0a4',(
        (b'''  SelectObject(this->m_bitmap.dc, this->m_bitmap.previous);
  DeleteObject(this->m_bitmap.bitmap);
  DeleteDC(this->m_bitmap.dc);
''',b'  delete[] this->m_bitmap.pixels;\n\n\n'),)),
    'Render/Textures/BitmapPixels.cpp':('3be7d937037c8a31acdb4904ddc46615ed2f8e99f6123772ca38122657ec35a6',(
        (b'#include "Render/Textures/BitmapPixels.h"\n',b'#include "Render/Textures/BitmapPixels.h"\n#include "mode_images.h"\n#line 5\n'),
        (b': dc(CreateCompatibleDC(nullptr)), bitmap(nullptr)',b': dc(this), bitmap(nullptr)'),
        (b'  this->bitmap = CreateDIBSection(nullptr, &info, DIB_RGB_COLORS, reinterpret_cast<void**>(&this->pixels), nullptr, 0);\n'
         b'  if (!this->bitmap) {\n    this->pixels = nullptr;\n  }\n\n  this->previous = SelectObject(this->dc, this->bitmap);\n',
         b'  this->pixels = web::newBitmap(newWidth, newHeight);\n\n\n\n\n\n'),
        (b'  info.bmiHeader.biCompression = BI_RGB;\n',b'\n'),
        (b'    SelectObject(this->m_bitmap.dc, this->m_bitmap.previous);\n    DeleteObject(this->m_bitmap.bitmap);\n',
         b'    delete[] this->m_bitmap.pixels;\n\n'))),
    'Contents/Events/ShowRankingScheduler.cpp':('864285198e2acbd180d442ae208378a349e7413745b6cce94e977b0927e7d5ca',(
        (b'#include <crtdbg.h>\n',b'\n'),)),
    # The bucket fill belongs to the MSVC hash table.
    'Contents/Tables/SimpleStringMgr.cpp':('0ab2a460b0739c8924383c9026d71bb6bf53ed12594b341498734a9366841a44',(
        (b'using MessageBucket = MessageMap::_Unchecked_iterator;',b''),
        (156,162,b''))),
    # mode_format.cpp has FormatOwnedString. The secure scan reads at most the given number of bytes. Nothing calls the clipboard copy or the message
    # boxes with a second thread.
    'Utility/ClientUtility.cpp':('ff9f7eb8724bb135bc9ac45e05b3f606121e2b3277c40f19ffc981c450fd7fbf',(
        (b'      std::strcpy(buffer, digits.c_str());\n',b'      web::copyText(buffer, count, digits.c_str());\n'),
        (b'#include <atlconv.h>\n',b'#include <oleauto.h>\n'),(b'#include <share.h>\n',b'\n'),
        (b'_snprintf_s(digits, _TRUNCATE, "%I64d", value)',
         b'std::snprintf(digits, sizeof(digits), "%lld", static_cast<long long>(value))'),
        (b'_snprintf_s(digits, _TRUNCATE, "%d", value)',b'std::snprintf(digits, sizeof(digits), "%d", value)'),
        (b'    const int count = __stdio_common_vsscanf(_CRT_INTERNAL_LOCAL_SCANF_OPTIONS | _CRT_INTERNAL_SCANF_SECURECRT, text, bytes, format, nullptr, arguments);\n',
         b'    const int count = std::vsscanf(std::string(text, strnlen(text, bytes)).c_str(), format, arguments);\n'),
        (134,151,b''),(373,384,b''),(515,535,b''))),
    'Contents/Emblems/EmblemDataMgr.cpp':('ef7128212b457a2f27025d639427b73274645c88129cd1c955ca67a3fff6a35d',(
        (b'  backends.push_back({RENDER_BACKEND_DX7, "DirectX 7"});\n',b'\n'),
        (b'"DirectX 9"',b'"WebGL 2"'))),
    # The page position of the canvas does not belong to the client.
    'Contents/Time/ClientTiming.cpp':('5d728bced7fcc2b5b61095b1606ea856faf67b9c284ce3c783ca8cfd9ee8f3cb',((b'  RECT rect;\n  GetWindowRect(hWnd, &rect);\n',b'  const RECT rect{};\n\n'),)),
    'Render/Textures/BitmapTextureCache.cpp':('93192f5f37ab93969af5e39e6752b0b8047a8482ef2f7b4e38614027bf51b112',(
        (b'#include "Render/Textures/BitmapPixels.h"\n',b'#include "Render/Textures/BitmapPixels.h"\n#include "mode_images.h"\n#line 3\n'),
        (b'  this->m_bitmap.bitmap = CreateDIBSection(nullptr, &info, DIB_RGB_COLORS, reinterpret_cast<void**>(&this->m_bitmap.pixels), nullptr, 0);\n'
         b'  if (!this->m_bitmap.bitmap) {\n    this->m_bitmap.pixels = nullptr;\n  }\n\n'
         b'  this->m_bitmap.previous = SelectObject(this->m_bitmap.dc, this->m_bitmap.bitmap);\n',
         b'  this->m_bitmap.pixels = web::newBitmap(width, height);\n\n\n\n\n\n'),
        (b'  info.bmiHeader.biCompression = BI_RGB;\n',b'\n'))),
    'UI/Window/WindowRegistration.cpp':('4da019afe155a007686b387d83a314e9eaa5eac91bec00cb6e564a2fabc8c965',()),
    'UI/Party/MiniPartyUsableArea.cpp':('c8c6019c436897b09d5de97ff70bdd7606ddfecaedecb2da821863808ed6b538',()),
    'UI/Shortcuts/ShortcutDrop.cpp':('d61397f796fc8aea93cd561cf23fc46a619d5e1f422b0bda98cb44d56e963541',()),
    'Resource/ResourceMgr.cpp':('20f7c4cebdd4e53c194aae6d1963f0ce83a3f05f2fdc613f44bc677c4fa2d8fa',(
        # The native build declares these beside the unit.
        (20,591,b'static int s_navigationBodyFrame, s_navigationAccessoryFrame0, s_navigationAccessoryFrame1, s_navigationAccessoryFrame2;\n'),
        (b'std::min(static_cast<unsigned>(limit)',b'std::min<std::size_t>(static_cast<unsigned>(limit)'))),
    'Contents/Actors/ActorComdatAnchors.cpp':('9c6ced239ef9483161151540e9384c8c257f5496adde8581c054d0ed8ea4dc49',()),
    'UI/Window/WindowBackground.cpp':('f22eb8d59e07758089307c0eee38e4e9ae5dcd8cd9702467162de02ea830f259',()),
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
          'Contents/Items/ItemLink.cpp':(b'ItemLinkMessageId',b'ItemLinkNumberText'),**mode_navigation.PORTABLE}

# These units rely on headers that only the native build's forced includes name.
NATIVE_INCLUDES={'Client/Mode/GameModeHandlers.cpp', 'Client/Mode/GameModeNotices.cpp', 'Contents/Actors/ActorComdatAnchors.cpp',
                 'Contents/CashEmotion/CashEmotionMgr.cpp', 'Contents/Items/ClientItemLists.cpp', 'Contents/Jobs/JobNames.cpp',
                 'Contents/Map/TownInfoMgr.cpp', 'Contents/Messenger/EquipmentProperties.cpp', 'Contents/Models/ModelNode.cpp',
                 'Contents/UserData/CharacterConfigSave.cpp', 'Render/Primitives/UIRPData.cpp',
                 'Resource/Models/AnimatedModelResource.cpp', 'Resource/ResourceMgr.cpp', 'UI/Buttons/UITextButton.cpp',
                 'UI/Chat/UINewChatWnd.cpp', 'UI/Party/UISeekPartyListWnd.cpp', 'UI/Quest/UIQuestDisplay.cpp',
                 'UI/Shortcuts/ShortcutDrop.cpp', 'UI/Window/UIImageTextButtonControl.cpp', 'UI/Window/UIWindowMgr.cpp',
                 'UI/Window/WindowOrdering.cpp'}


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
                     'a1c2ea14327e62317e2112b9bf0bc4c7005c164f61e1d8d2a4e474fb37e9fa7e')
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
    replace(822,822,b'__forceinline UIBitmapButton* UIFrameWnd::AddNumberedButton',
            b'UIBitmapButton* UIFrameWnd::AddNumberedButton(int id, int x, int y, const char* name, const char* tooltip, bool prefix) {\n')
    replace(1823,1828,b'HGLOBAL memory',b'  if (copyGameCode(this->m_code.c_str())) {\n')
    replace(1829,1831,b'EmptyClipboard')
    # Item descriptions are read into a temporary; the viewer keeps its lines.
    replace(4134,4134,b'new char[size + 1]',b'      std::vector<char> storage(size + 1); char* text = storage.data();\n')
    replace(4142,4142,b"text[0] == '%'",b'      if (web::bookColor({text,size})) {\n')
    # Page zero would index before the first line.
    for number in (4179,4213):
        replace(number,number,b'this->m_page > this->m_pageCount',
                b'    if (this->m_page < 1 || this->m_page > this->m_pageCount) {\n')
        replace(number+1,number+1,b'this->m_page = 0;',b'      this->m_page = 1;\n')
    replace(4191,4193,b'new char[',b'''        const std::string text = g_serverLanguage->Prefix(true) + this->m_lines[line];
        this->m_viewer->SendMsg(nullptr, UM_SETTEXT, reinterpret_cast<std::intptr_t>(text.c_str()), 100, 0, 0);
''')
    # Whisper logs become browser downloads instead of files beside the client.
    replace(5178,5183,b'char path[2048]')
    replace(5193,5201,b'std::sprintf(path',b'''  name += ".txt";
  const char* path = "whisper.txt";
  if (this->m_chatHistory->SaveChatLog(path) && saveDialogChat(path, name)) {
    const std::string message = name + " was sent to the browser downloads.";
''')
    replace(6607,6618,b'_setmbcp',b'  const int width = web::nameWidth(name);\n')
    replace(9798,9798,b'new char[110]',b'  char title[136];\n')
    replace(10064,10065,b'sprintf_s(cursor',
            b'''  const int written = remaining > 0 ? std::snprintf(cursor, remaining, LookupMessage(MSI_EA_OBTAIN), item->quantity) : -1;
  if (written > 0 && written < remaining) {
''')
    # Another unit calls this method, so this owner must emit it.
    replace(10502,10502,b'inline int CSession::GetTraitStat',b'int CSession::GetTraitStat(int type) {\n')
    # Callers copy the result at once. Markers may make it longer than the input.
    replace(12317,12319,b'char* segmentBuffer',b'  static std::string result;\n  result.clear();\n')
    replace(12324,12324,b'marker != nullptr',b"    if (marker != nullptr && end - marker >= 3) {\n")
    replace(12328,12330,b'std::strcpy(segmentBuffer',b'      result += segment;\n')
    replace(12333,12333,b'return result;',b'  return result.data();\n')
    text=b''.join(lines)
    text,copies=re.subn(rb'const int error = strncpy_s\(\*cursor, \*remaining, (LookupMessage\(\w+\)), _TRUNCATE\);\n *if \([^\n]*\n[^\n]*\n[^\n]*\n[^\n]*\n *\}',
                        rb'web::appendSegment(*cursor, *remaining, \1);\n\n\n\n\n',text)
    if copies!=5: raise ValueError('Unexpected item name truncation')
    # These helpers take array references: an unsized destination cannot compile.
    for name,bounded in ((b'sprintf',b'sprintf_s'),(b'strcpy',b'web::copyText'),(b'strcat',b'web::appendText')):
        text=text.replace(b'std::'+name+b'(',bounded+b'(')
    (BUILD/'modes/UIChooseSellBuyWnd.cpp').write_bytes(
        b'#include "mode_dialogs.h"\n#line 1 "'+path.encode()+b'"\n'+text)


def navigation():
    path,data=source('Contents/Navigation/NavigationRoute.cpp',
                     '64f475b2c84ddbe6d9f0bc4b6960ca818f5caf9521a21d89f1106e64c1f50d3c')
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
    _,data=source('UI/Lists/UIScrollBar.cpp','ca1b22ea599f3ca42e9f7cc55051cbddf275143392359ac41e38eac52c9efbf2')
    log=b'std::fopen(path, "w")'
    if data.count(log)!=1: raise ValueError('Unexpected chat log output')
    (BUILD/'modes/UIScrollBar.cpp').write_bytes(
        b'#include "mode_files.h"\n#line 1\n'+data.replace(log,b'web::openFile(path, "w")'))
    _,data=source('UI/Items/UIItemWindows.cpp','9d48a1eeca786ba129bf7748fba124f3d71852f45cfbeeb7f2017760f6c6ca26')
    lines=data.splitlines(keepends=True)
    lines[3848:3850]=[b'  static thread_local char buffer[0x800];\n',b'\n']
    lines[3852]=b'  std::vsnprintf(buffer,sizeof(buffer),format,arguments);\n'
    for number in (5559,5675):
        lines[number-1]=lines[number-1].replace(b'std::max(',b'std::max<std::size_t>(')
    for number in (803,5684):
        lines[number-1]=lines[number-1].replace(b'FormatGroupedInteger(a,',b'FormatGroupedInteger(static_cast<int>(a),')
    (BUILD/'modes/UIItemWindows.cpp').write_bytes(b''.join(lines))
    dialogs()
    navigation()
    for unit in ADAPTED_UNITS: adapt(unit)
    # The compile step reads this file: the list is too long for a Windows command line.
    (BUILD/'modes/units.txt').write_text('\n'.join(units)+'\n',encoding='utf-8',newline='\n')


if __name__=='__main__': generate()
