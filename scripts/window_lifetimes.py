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
from structural import CPP, Parser
from window_units import C_UNITS, CRT_UNITS, SERIAL_UNITS, WINDOW_UNITS


# Complete units: source digest, then exact replacements that must each match once.
# Text written to fixed arrays is bounded in all of them.
ADAPTED_UNITS={
    'Contents/Actors/RenderObject.cpp':('29dabf958df8ee7a604609ff2f37d24e5af206b4d4b271aca8c2f2760e57f67c',()),
    'Contents/World/WorldViewMgr.cpp':('c61160be6738978ff39a0bbd0266d12a6717fc217fe4b56a4183bca648e52e67',()),
    'UI/Chat/UIChatRoomTitle.cpp':('ab59ac5456bae11f9b8bee8ee53c6f5ab15c924d110fd6da053bcacdefa8547b',()),
    'UI/Navigation/UINavigationWnd.cpp':('38a9b16e6403990453609fe2e7eabdfe49612725686b21e8c8d9d4174fc9a219',()),
    # This layout check describes the 32-bit Windows build only.
    'UI/Shortcuts/ShortcutCooldowns.cpp':('a0b940daafe1d1f10d87b76006f3c423de5d2fae2b519773d76b75465be4a0a0',(
        (b'  static_assert(offsetof(UIRoMapWnd, m_kafraBounds) == 0x218);',b''),)),
    'UI/Edit/UIEditBoxEx.cpp':('595bcca83bb2c302727055e79064b190b544f51f82e9df4a779fc38f41378751',(
        (b'std::clamp(this->scrollPosition + a,',b'std::clamp<int>(this->scrollPosition + a,'),)),
    'UI/Guild/UIGuildWnd.cpp':('d7a90f6b96ab8c93e1804e470508ae81924ff4d21757c753b72fbda6d6e6fb8f',(
        (b'request = {g_guildInfo.m_guildId, target.accountId',
         b'request = {static_cast<std::uint32_t>(g_guildInfo.m_guildId), target.accountId'),)),
    'UI/Achievement/UIAchWnd.cpp':('71347e2bd544cbbd6de1a56dba1c53b42d14ceee88e2d8b8c53e530659ba34e1',(
        (b'std::min(static_cast<unsigned>(viewer->geometry.height + first)',
         b'std::min<std::size_t>(static_cast<unsigned>(viewer->geometry.height + first)'),
        (b'std::min(static_cast<unsigned>(viewer->geometry.height / viewer->lineHeight',
         b'std::min<std::size_t>(static_cast<unsigned>(viewer->geometry.height / viewer->lineHeight'))),
    'UI/RuneSystem/UIRuneSystemWnd.cpp':('1471ccaf6fe024029dc5b403915750319cfae37b3e0a7f4434f6a3dbbeaa46ef',(
        (b'std::max(argument1 - this->visible, 0)',b'std::max<int>(argument1 - this->visible, 0)'),)),
    'Contents/Tables/ForbiddenWords.cpp':('1b7dc1765c95478b4af7c3787797f5c33584c9c7d1a11fc1b403b9903a238b52',(
        (b'#include <atlexcept.h>',b''),(b'#include <mbstring.h>',b''))),
    'Contents/Items/EnchantMgr.cpp':('3881dfa3501a6ff97ae3a7402d0ff419e46562587de89bef32bee72f8a9e2ecf',(
        (b'using TreeNodeEnchantRandomUpgradeInfo = std::_Tree_node<std::pair<int const, EnchantRandomUpgradeInfo>, void*>;',b''),
        (b'using AllocTreeNodeEnchantRandomUpgradeInfo = std::allocator<TreeNodeEnchantRandomUpgradeInfo>;',b''))),
    'Contents/CashEmotion/CashEmotionMgr.cpp':('e531b1902c903be521499f8608932c774bdd52271cb163dd81156c102382b5ec',()),
    'UI/CashEmotion/UICashEmotionWnd.cpp':('e8fd56fc3a58f35bafa4e8e768fac0bc60fba588268e4b4dd85af0021a9fd82d',()),
    'Utility/Cipher/Rijndael.cpp':('e5c968b973321c2a03f37357e160426847196977e2f93ebd281712948c839f71',()),
    'Utility/Math/ClientAngles.cpp':('2fa15020f6e8d4293dc9b674468bb2683e21951bd14e03f1695c5b93590a335c',()),
    'Contents/Skills/GraffiSkill.cpp':('629af3847fc44a6a32d4aa149887deda7e8695dd76843732396cc29cdb215e45',()),
    # In the native binary g_worldLighting is the middle of g_weatherEffect: the map's light also tints ground and models.
    'Resource/World/WorldResource.cpp':('5dd1389fe926790219bb8b135474449cf4d544d7ce518d629e8db828a664f524',(
        (b'#include "Client/Application/ErrorDialog.h"',b'#include "Client/Application/ErrorDialog.h"\n#include "Contents/Map/MapSkyMgr.h"'),
        (b'  SetLightColor(g_worldLighting.secondaryDiffuse, this->diffuse);',
         b'  SetLightColor(g_worldLighting.secondaryDiffuse, this->diffuse);\n'
         b'  for (int i = 0; i < 3; ++i) {\n'
         b'    g_weatherEffect.color[i] = g_worldLighting.diffuse[i];\n'
         b'    g_weatherEffect.targetColor[i] = g_worldLighting.secondaryDiffuse[i];\n'
         b'    g_weatherEffect.fog[i] = g_worldLighting.ambient[i];\n'
         b'  }'))),
    'Contents/Effects/Particles/Particle.cpp':('2a144659f6f17248acab9acc3d62d7fa65bb2855111f089cc0114f031e87f661',(
        (b'_splitpath(name.c_str(), nullptr, directory, nullptr, nullptr)',b'web::copyDirectory(directory, name)'),)),
    'Contents/Schedule/EmotionSchedule.cpp':('6226ba30c24f575bc6220e661c7d3e776e9c84f20ee1b9cd919b3d913c7fe637',()),
    'UI/CashShop/UICashShopWnd.cpp':('87ae8401b7cb94c41d6f305dc5cd97f975040a2a2b29e5599b80896a9a4f6858',(
        (b'_countof(tooltips)',b'std::size(tooltips)'),
        (b'reinterpret_cast<LPBYTE>(',b'reinterpret_cast<BYTE*>('))),
    # A server-supplied name must never be used as the format.
    'Client/Mode/GameModeHandlers.cpp':('dbcbcb19e68835b4a3c8c783b28c3fabd4e7a1d7d9894d5071f7a110bc3d9991',(
        (b'char* name = g_session.m_homunName;',b'auto& name = g_session.m_homunName;',2),
        (b'std::sprintf(name, packet->name);',b'web::copyText(name, sizeof(packet->name) + 1, packet->name);',2))),
    'Client/Mode/GameModePackets.cpp':('ee19a01ea0dd8a917691fea3382c99e34c1d0411caa933cad669c990b3f61587',(
        # A trailing lead byte must not step over the terminator.
        (b'if (IsDBCSLeadByte(*cursor)) {',b'if (IsDBCSLeadByte(*cursor) && cursor[1]) {'),
        (b'sprintf(reinterpret_cast<char *>(window->m_petName), packet->name);',
         b'web::copyText(reinterpret_cast<char *>(window->m_petName), sizeof(window->m_petName), packet->name);'),
        # Never sent: ITEM_INFO holds library strings, whose size differs here.
        (b'static_assert(sizeof(GuildStorageLogItem) == 0x100);',
         b'static_assert(offsetof(GuildStorageLogItem, logFlags) == sizeof(ITEM_INFO));'))),
    # The desktop unit includes ATL without using it.
    'Client/Mode/GameModeNotices.cpp':('2620188e43eda8a1947c7da47951d74ea6c60fb93360c43ff075a9714c044b63',(
        (b'#include <atlbase.h>\n',b'\n'),(b'#include <statreg.h>\n',b'\n'),
        (b'std::strcpy(reinterpret_cast<char*>(item.recordName)',
         b'std::strcpy(reinterpret_cast<char (&)[sizeof(item.recordName)]>(item.recordName)',2),
        (b'std::strcpy(reinterpret_cast<char*>(item.recordDate)',
         b'std::strcpy(reinterpret_cast<char (&)[sizeof(item.recordDate)]>(item.recordDate)',2))),
    # Virtual methods come from mode_game.py. Web addresses go through the page, which may refuse them.
    'Client/Mode/GameMode.cpp':('3e70ea6a57739c2d8e8a7df186a9bd18951fb4d1f9043f3973fc4714add037c3',(
        (b'#include "Client/Browser/WebBrowser.h"\n',b'#include <shellapi.h>\n'),
        # The native actor would use a model that never loaded when the content lacks its file.
        (b'if (std::strstr(jobName, ".gr2") != nullptr) {',
         b'bool ResourceExists(const char*, bool); if (std::strstr(jobName, ".gr2") != nullptr && ResourceExists((std::string("model\\\\3dmob\\\\") + jobName).c_str(), false)) {'),
        (b'std::sprintf(directory, "%s\\\\Chat", g_applicationDirectory);',
         b'std::snprintf(directory, 2048, "%s\\\\Chat", g_applicationDirectory);'),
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
    'Contents/Messenger/ClientMessenger.cpp':('cd480dafcdff71d91da4d482626597e0bc5f5c42382458af14c43dac5f722d6c',(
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
    'Contents/Skills/SkillActionInfo.cpp':('1710f45b50adc846eed044b6886cebcd580271252271a84659ede053efb66813',()),
    'Contents/Actors/Resources/RobeResources.cpp':('69aa1249cd10e7f6951f5b53306143434f75beca4be6cf5ee20ccbaed42f86de',()),
    'Contents/Navigation/NpcLocationRadius.cpp':('15f0faf1d6b9428dd6a11f50d9f63d19415a217b66739b64eac05fb011ad6bc9',()),
    'Contents/Pet/PetStrings.cpp':('c1886aa6e54ced23b6c3981938e302cdf958addb1e0a6c3ba01f72b64660a0c6',()),
    # The native decoders trust their input; mode_images.h rejects files that would leave it.
    'Resource/Bitmap/BitmapImage.cpp':('e24d136f4e02416704cd3ec54d195b41d1bb5e04dd1df8e1eb662dcbb0ae20ce',(
        (b'#include <windows.h>\n',b'#include "mode_images.h"\n'),
        (b'DecodeBitmap(const void* input, int, bool iconOnly) {',b'DecodeBitmap(const void* input, int size, bool iconOnly) {'),
        (b'  const auto* data = static_cast<const unsigned char*>(input);\n',
         b'  if (!web::validBitmap(input, size)) return false; const auto* data = static_cast<const unsigned char*>(input);\n'),
        (b'DecodeTga(const void* input, int) {',b'DecodeTga(const void* input, int size) {'),
        (b'  const auto* source = static_cast<const unsigned char*>(input);\n',
         b'  if (!web::validTga(input, size)) return false; const auto* source = static_cast<const unsigned char*>(input);\n'))),
    # The native function reads uninitialized pixels after a failed header.
    'Resource/Bitmap/BitmapImageJpeg.cpp':('90b9a1e582afb470f83e9fce125288e1599597be080e607d7f1de6268d34146c',(
        (b'      this->image.pixels = nullptr;\n      return false;\n    }\n  }\n',
         b'      this->image.pixels = nullptr;\n      ijlFree(&properties); return false;\n    }\n  } else { ijlFree(&properties); return false; }\n'),)),
    'Resource/Bitmap/BitmapImagePng.cpp':('bdae2553349b54668eed2212a5a259d7d52d2195b959a526ce107e39a570a7fd',(
        (b'  if (data) {\n',b'  if (data && bytes >= 8) {\n'),
        (b'    *_errno() = 22;\n    _invalid_parameter_noinfo();\n',b'    return false;\n\n'),
        (b'    static_cast<std::istream*>(png_get_io_ptr(png))->read(reinterpret_cast<char*>(output), bytes);\n',
         b'    if (!static_cast<std::istream*>(png_get_io_ptr(png))->read(reinterpret_cast<char*>(output), bytes)) png_error(png, "Truncated PNG");\n'),
        (b'  const unsigned colorType = png_get_color_type(png, info);\n',
         b'  if (static_cast<std::int64_t>(this->image.width) * this->image.height > 16777216) png_error(png, "PNG too large");'
         b' const unsigned colorType = png_get_color_type(png, info);\n'))),
    'Resource/Sprites/ImfLayerIndex.cpp':('20ea04e167de1fc34c15c1ce1d152c42e413ae2522101b986a6bb5120c610d6b',()),
    'Contents/Emblems/EmblemCacheRaw.cpp':('b8795d3c0b99e8e959bc8110c06027b7a3caec98e5cb6062f410bbd76abbdbb4',()),
    # A missing notice has no text, and the line table has a fixed size.
    'UI/Dialogs/UINoticeWnd.cpp':('0c4a3f84a4c2ef260e38972622d30487ec3114899f7959e290ea205d8ea0e153',(
        (b'  std::fseek(file, 0, SEEK_END);\n',b'  if (!file) return; std::fseek(file, 0, SEEK_END);\n'),
        (b'        if (end != 0) {\n',b'        if (end != 0 || lineCount >= 9999) {\n'))),
    'Contents/Messenger/EquipmentProperties.cpp':('6568b0d3aec5edd56e6e3e18f1279f30f124168376b4edeede72dfa2aa537344',(
        (b'#include "Render/Text/EmbedFont.h"\n',b'\n'),)),
    'Contents/Messenger/EquipmentPropertyStore.cpp':('b9b9a0e61b2298d82a5ef19cc375a10f576d2bf7bcb658444811aa632718af08',(
        (b'#include "Render/Text/EmbedFont.h"\n',b'\n'),)),
    # The rest of these units is already extracted.
    'Contents/Items/ItemLink.cpp':('94a867e2f007ca626cdde462054ed504507d777b5b12260072fc53e6569b4913',()),
    'Contents/Actors/GroundScope.cpp':('d11178c581a64fcbf95bab95917fe584b75ebd9dec8f3813e85d275edb7dd6e7',()),
    'Contents/Sprites/SpriteLayerDepth.cpp':('fc99c72d78bc8f78840bf04a0daccd3d341b9d64f1fb82aa9ce1d1e876b96723',()),
    'UI/Window/FrameFocus.cpp':('c68a17d90598a9ccca82124b33216023ce2cdf5cb6be0c62a90294dcdeece912',()),
    # Names are text, never formats, and may fill their packet field.
    'Network/Packets/ActorNamePacket.cpp':('587362b54da78064c32a78976f67833db51d93ec585491e703a20b6b6be37c7d',(
        (b'std::sprintf(g_session.petName, packet->name);',
         b'web::copyText(g_session.petName, sizeof(packet->name) + 1, packet->name);'),
        (b'window->nameEdit->SetText(packet->name);',b'window->nameEdit->SetText(g_session.petName);'))),
    # Every caller of the speech functions passes 256-byte buffers.
    'Contents/Monster/EnemyMonsterTalk.cpp':('83417ff06c1d81a03bad6762bda764eb3a58c047a8272645d0be7851b610fd9f',(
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
    'UI/Chat/UINewChatWnd.cpp':('3b14556557000c601f6b44ad5f47425c7ce772677932e9ae7d5a1e51c95c7805',()),
    'UI/Shortcuts/ShortcutPainting.cpp':('0b8bf0d43c508e4660b04e08be6f3c41f520bd7101aa94f03a871407e5e95851',()),
    'UI/Items/UISwapEquipmentWnd.cpp':('2be5896460becb06d1643335062a295aaa796b91be3281bd4c4e265d3504bc97',(
        (b'LookupMessage(MSI_EA5), item.DisplayName(0))',b'LookupMessage(MSI_EA5), item.DisplayName(0).c_str())'),)),
    # The worker has a single thread, so one buffer is enough.
    'File/MapName.cpp':('1d324990f8b5540f2944d98af314511e91a51b02451dd9e33b676271e337c903',(
        (b'reinterpret_cast<std::intptr_t>(GetCurrentThread())',b'0'),
        (b'_snprintf_s(output.data(), output.size(), _TRUNCATE, ',b'std::snprintf(output.data(), output.size(), '))),
    'Contents/Messenger/MessengerMember.cpp':('9c6ef8ec970e4aa3fea81bf21fd64b9cd530a6cd96dc76af533430897a8a711d',()),
    'Contents/Models/ModelKeyframes.cpp':('750c78aa0742f7e621bff6201786e3d6a456afe8e8484cba924a8da1b35a6a5c',()),
    'UI/Window/FrameTextCache.cpp':('52ad534b9cf6ab67ce2c6879bde3bbe2b9a8ae40ade8257cf688d2c3a5030766',()),
    'UI/Navigation/NavigationLink.cpp':('25e11c32c24a2e99ec02312c2f4508870226784193cd537ed1a6e4a83634864b',(
        (b'#include <atlbase.h>\n',b'\n'),(b'#include <statreg.h>\n',b'\n'))),
    # The rest of these units is already extracted by mode_login.py or mode_windows.py.
    'UI/Window/WindowOrdering.cpp':('743375931da1107d64fc95ccf679ff500b28f0f895528ff765ae7129e93b1b18',()),
    'UI/Window/WindowDialogs.cpp':('5749f597285ca9ac2828d8c75c32b6462a657c59725bddca060fa1e7e125be87',()),
    'UI/Window/WindowTitlebar.cpp':('0eef58827d78b86e28e712210caee1f8e64ac1cd56299325698cb22786d92a5a',()),
    'UI/Window/WindowAncestry.cpp':('707519448979647fac760204c92625d6f3af61749456610e99ac3ca7e31ab114',()),
    'UI/Window/InputFocus.cpp':('4b58e2b5f8df2af66812deb9570b12c88a2b813947a88c4e4929e37694637771',()),
    'UI/Text/TextLinkInfo.cpp':('cb0ba29f6cf62740091052fae1c42980741a28f097da8bf921c2cd47e98494ed',()),
    'UI/Text/UIStaticText.cpp':('3f40fa1f8d13f02cec93a9f6243dada3701a59803438809714cd2883147d3794',()),
    'UI/Lists/UIDropDownBox.cpp':('49c9b93b947516f59a54e2a9d4d24b3c82fde6b8702c763d91c4457aad75649a',()),
    # These GDI+ aliases have no readers.
    'UI/Buttons/UITextButton.cpp':('b94a1258bfe91dc60564ffef48f88a0a8d3f2e42787162ee61baf5661e6e600c',(
        (b'FontCache& fonts = g_fontCache;',b'',3),)),
    'Utility/Cipher/AES.cpp':('86618482771c853fcb2be03eae2acf0fd635d2342f78547d1bedbe8e4891800e',()),
    'UI/Window/UIWindow.cpp':('b003d75355c56d7659b575b6edd0ed5cd5e1c1ef993062574ac339c8778244a7',()),
    'UI/Window/UIFrameWnd.cpp':('bd2c555e96ddb729507b87bb61023a668ed449b770c74d8233b3e976b273ed94',(
        (b'#include <intrin.h>\n',b'\n'),)),
    # The trace log lives in the client directory; read back what was written there.
    'Contents/Actors/MercenaryAI.cpp':('e19d9b76673a2b07f16f8f19c1d06d87ca6b81065f60a4088887856f32499887',(
        (b'GetCurrentDirectoryA(sizeof(path), path);\n  char* data = std::strstr(path, "\\\\data");',
         b'std::strcpy(path, "TraceAI.txt");\n'),
        (b'  if (data) {\n    std::memcpy(path, path, data - path);\n  }\n  std::strcat(path, "\\\\TraceAI.txt");\n',b'\n\n\n\n'),
        (b'file.Open(path, 0, true, false)',b'file.Open(path, 0, false, false)'))),
    # Only the extracted login window uses the IME.
    'UI/Dialogs/UIMessageBox.cpp':('bd3bef849d67e0914e385196f065337f9bb5cb104469a7a78aa05912c5b7884b',(
        (b'#include <imm.h>\n',b'\n'),
        (b'std::strftime(text, 128,',b'std::strftime(text, sizeof(text),'),
        (b'char* const name = g_session.m_homunName;',b'auto& name = g_session.m_homunName;',2),
        (b'std::sprintf(name, g_session.GetJobName(',b'std::strcpy(name, g_session.GetJobName('),
        (b'std::sprintf(name, this->nameEdit->Text());',b'std::strcpy(name, this->nameEdit->Text());'))),
    'Client/Mode/ModeScreenshot.cpp':('a5f3531f224c47e31cfb8f568aa9001eab8073575d7a06c66268137553972a26',()),
    # Chat logs become browser downloads instead of files beside the client.
    'UI/Shortcuts/UIShortCutWnd.cpp':('616d333bb26121c08f49ee7f883bdcef4d0143b4631a664d6870a94004c71ec9',(
        (b'(std::min)(160u, this->fieldNames.size() * 16)',b'std::min<std::size_t>(160, this->fieldNames.size() * 16)'),
        (b'(*tab)->SaveChatLog(path)',b'(*tab)->SaveChatLog(path) && saveDialogChat(path, "Chat_" + name + ".txt")'),
        (b'->ChatBox()->SaveChatLog(path)',b'->ChatBox()->SaveChatLog(path) && saveDialogChat(path, "Chat_" + name + ".txt")'),
        (b'#include <direct.h>',b'#include "mode_dialogs.h"'))),
    'Contents/Emblems/GuildEmblemLookup.cpp':('1b1f20552d3daa8bfb0e874a3be3f755994e800878a5cf3e9131dbb1d652eb58',()),
    'Contents/Hotkeys/EmotionHotkeys.cpp':('2d69dfc4cfbcc46f88d7fdb9f7c998d57c5429447b2eb40faaf0960e2dc44565',()),
    # An actor whose Granny model is missing gets a placeholder sprite.
    'Contents/Sound/SoundMaker.cpp':('7dd517090ec6bd9bfdd28606e3e26b2e2bc4da1249f5f90f2bf474c31d8702d3',(
        (973,973,b'  void useGrannyPlaceholder(const char*, char (&)[128], char (&)[128]); useGrannyPlaceholder(g_session.GetJobName(job, -1), spriteName, actionName);\n'),)),
    # The browser cannot run the external archive extractor; zipped skins stay unprepared.
    'Contents/Skin/SkinInfo.cpp':('2bc36a50f402cde3597766bd9e61b3824860bedaf2ae924aae1e2f6734fd5be8',(
        (b'#include <process.h>',b''),
        (b'  _spawnl(_P_WAIT, "runzip.exe", "runzip.exe", arguments[0], arguments[1], arguments[2], arguments[3], nullptr);',b'  return;'))),
    'Contents/Skin/SkinMgr.cpp':('c0c2b46adc7b006f3cd94f85747c2589ffdcfba87f7f22a17b51bc8fa89521c6',()),
    'Contents/Skin/SkinCatalog.cpp':('d2b645e349285c2fa524f78d489b26caeb493ccdc7795691ed148fb5fff5bfad',()),
    'File/FileEnumeration.cpp':('e89e0c2e2a8d7ad14042c865562f3699e0a065adf6e8de36efe247b384627536',()),
    'File/FileCreation.cpp':('2e113dbeff127cf44285eef5bb8e66bddaf87126cde8de9b83b02ec23ae12d5e',(
        (b'#include <share.h>',b''),)),
    'Script/LuaFileOperations.cpp':('d491e0eb344829d1489a6337adc10079c8d0306ea3d5416538dbcd46f7872604',()),
    'Contents/Guild/GuildTip.cpp':('993fa17e1964a185875ec48e7b25d198b4dad2ce4e3c6a5422aab7eb0165d3d2',()),
    'Contents/Tables/TipOfTheDay.cpp':('83ffac38195e04dec3ead51154e99e3f32c258b276636243fc88f4002478c36a',()),
    'UI/Dialogs/UIEditctrlWnd.cpp':('e5ff1f79bfc8c34d2636548dae3a6f5c4180f9429d00438d702677d9fb6b659a',()),
    'UI/Navigation/UINavigationV4Wnd.cpp':('10c35148efc4093327c239420f712f24fa7bae046b8f38a1dfd05bb8f92e6196',()),
    'UI/StylingShop/UIStylingShopWnd.cpp':('e67a01413cf9970bf73700208935e673ab9604f8adacf6c48943b69bbda8cbdb',()),
    'Contents/Tables/MessageTable.cpp':('3d0a33251658a8bcea35c85322532ecae7a5604d0211ed9adbf1438639563085',(
        (b'#include <intrin.h>',b''),
        (b'using MessageBucket = MessageMap::_Unchecked_iterator;',b''),
        (b'''__declspec(noinline) void FillMessageBuckets(MessageBucket* first, MessageBucket* last, const MessageBucket& value) {
  for (; first != last; ++first) {
    *first = value;
  }
}''',b'\n\n\n\n'))),
    'Client/Session/SessionAchievements.cpp':('7e580ede21c299ce24fcb3adee91305169b02d883d907df356ee5f89442a006b',()),
    'Contents/Messenger/WhisperBlockMgr.cpp':('0e4e856e53ea8706a95d2865f85e8b66fca4fb745ff4082f58a6deaf63215bfa',(
        (b'#include "Contents/Messenger/WhisperBlockMgrTreeTypes.h"',b''),
        (b'struct MapStringIntDtor : std::map<std::string, int>::_Mybase {\n  ~MapStringIntDtor();\n};',b'\n\n'),
        (b'MapStringIntDtor::~MapStringIntDtor() {\n}',b'\n'),
        (b'struct TreeTempNodeAllocDtor : std::_Alloc_construct_ptr<AllocTreeNodeStringInt> {\n  ~TreeTempNodeAllocDtor();\n};',b'\n\n'),
        (b'TreeTempNodeAllocDtor::~TreeTempNodeAllocDtor() {\n}',b'\n'))),
    # Skill identifiers come from packets, so they must not index past the tables.
    'Contents/UserData/CharacterConfigSave.cpp':('e7462d2b8cf3092a31d253e3b3894de911692b58978edb19bd85a778bf9c011f',(
        (b'skillValues[key]',b'skillValues.at(key)'),
        (b'extendedSkillLevels[key - 10000u]',b'extendedSkillLevels.at(key - 10000u)'),
        (b'm_homunSkillLevels[index]',b'm_homunSkillLevels.at(index)'))),
    'Contents/Effects/Core/EffectMemoryMgr.cpp':('7081d68c57de652f69ab0dd98e4840aac3e9dbcbd38b0a45862c58bab7650794',()),
    'Contents/UserData/AccountLinkedUserDataMgr.cpp':('d91c44ad4ea663b32b5d314d8548da052266768efcd57bbe179b84a65d0a72f5',()),
    'Utility/Text/GroupedInteger.cpp':('e4ec712ad7152b7c9f08e529a896ee4c595ca7c00deb480a66c3c6bde4f91a75',(
        (b'_snprintf_s(digits, _TRUNCATE, "%I64d", value)',
         b'std::snprintf(digits, sizeof(digits), "%lld", static_cast<long long>(value))'),
        (b'_snprintf_s(digits, _TRUNCATE, "%d", value)',b'std::snprintf(digits, sizeof(digits), "%d", value)'))),
    'UI/Navigation/UIRoMapWnd.cpp':('edfdc24c1d384c96590d8ee96a95653d221720821aa5ccff12f41f83d6ddd071',()),
    # The browser heap has no compaction service.
    'Render/Textures/TextureCache.cpp':('46f88bd2c412b30e2c6c1c41934b93982312b3f959d8e2cbbd3aba503fed895b',(
        (b'  HeapCompact(GetProcessHeap(), 0);',b''),)),
    'Contents/Navigation/NavigationRequest.cpp':('a45e7497288e3b9a4d91c47aad9a28f7c8877796efb5f4dbff0a31295991bbcc',()),
    'Client/Mode/GameModeActorPick.cpp':('0d80633c23853a7f5c75e9fe35211f57ef4a7dc0cc8fef34bd0635bf66ac3ad7',(
        (b'#include "Client/Browser/WebBrowser.h"\n',b'\n'),)),
    'UI/Window/UIWindowMgr.cpp':('011c33b1cb3e56ba1b2b6125c4b4a839bcfa00d982caecf55b606410c74b8081',(
        (b'#include "Client/Browser/WebBrowser.h"\n',b'\n'),)),
    # Same queue as CRendererDX9::Submit(LightmappedPrimitive*, int).
    'Contents/Ground/GroundLighting.cpp':('76ca79bcd89e967c5bf926ab4aa6a9f37d4021b554da2ac1268a477743c95c7b',(
        (b'static_cast<CRendererDX9*>(g_renderer)->Submit(primitive, LIGHTMAPPED_QUEUE_FIRST);',
         b'if (g_renderer->fog.supported) primitive->ApplyDepthAlpha(); g_renderer->lightmappedFirst.push_back(primitive);'),)),
    'UI/Buttons/UIBmpRadioBtn.cpp':('45b363bb931b8ad9f8f08983d70d9fb123987f3d5158d1b608c1ba0591c91518',()),
    'UI/Replay/UISelectReplayDataWnd.cpp':('78de583afc43af5944826c1fe756745a2bda8979c58c0a3370c36388f0146fa1',()),
    'UI/Dialogs/UILocaleTextWnd.cpp':('244efb04f7bb292216ae706dc3d8b7d83bff298f83ab10b42823332f810918cb',()),
    # Only the Korean profile has an input codec. Startup stops for any other.
    'Contents/Configuration/ServiceConfiguration.cpp':('1df0364afabc6cb77593dde068e14ec003654ca980c407d61da33f9e0490315a',(
        (321,418,b'bool initializeServerLanguage();\nvoid InitializeLanguage() { initializeServerLanguage(); }\n'),)),
    'Resource/Bitmap/TextureNames.cpp':('ed67ea6dfe56e823dad3c5da86b928110c9a2093fc04d23f3ae02af6867cd3e2',()),
    'Utility/Text/TextTokens.cpp':('0c052475b28a061837e18685ce162ac05c39f9276d655439db5652a76ea0755f',()),
    # The worker has no executable protection, so it takes the native unprotected path.
    'Utility/Random/RandomBytes.cpp':('a4ce48acd246832333286f09e7b53b912fdb6ecddd9aa1ac8109f9ac5419ca2c',(
        (b'#include "Security/ThemidaMgr.h"\n',b'\n'),
        (b'  if (!CThemidaMgr::IsProtected()) {\n    return;\n  }\n',b'  return;\n\n\n'))),
    'UI/Login/UINewSelectCharWnd.cpp':('cc43048b0486e68f2263dce0ed60a905917e8ffc5ff6ef2672b1edb58b62eb92',()),
    # A page cannot read network adapters, so it takes the native path for a computer without one.
    'Client/Mode/LoginMode.cpp':('6b3c45b61d10452706c73d4e1be8f7a188222c3a5260feb272a1ce855d63f8af',(
        (b'#include <iphlpapi.h>\n',b'#include <winsock2.h>\n'),
        (452,460,b''),
        (462,471,b''),
        (2798,2798,b''))),
    'Security/NProtectGameGuardMgr.cpp':('35e912ac55cac799a12a1c3423374a603374e4ada1d52025acb17ced412f158e',()),
    'UI/Window/WindowRetirement.cpp':('8b3c8efd10891a2445d2380736d446a195fa829798e03670921ddecbcfa89de4',()),
    'Contents/Configuration/OptionWriter.cpp':('3d06f67216f46310f3314095450e4c698234836685b0d480b1dce78c64753109',()),
    'Contents/Configuration/ScriptOptions.cpp':('4cc1e6930e5ef30b3c6facad886ade415308c79271ee017a5e0e1f2ff4835c29',()),
    'Contents/Effects/Particles/CharacterParticleBundle.cpp':('bfde7554e7862b277098e2129125208945fa292b355a82353aae0032f026976e',()),
    'Contents/Effects/Particles/EZ2STREffectEx.cpp':('b0f5565fe643c3d9df57bd0f71eaba7c97f791ade3114b608c75918bf95b74c0',()),
    'Contents/Effects/Skills/EvilsPawEffect.cpp':('59dcbc3ddb977c555e90f770ee47824959e4622cf328fa752352e2d2a65d9987',()),
    'Contents/Skills/SkillLevelRegistry.cpp':('ac576c6c70480b8deb77d40056a52542e23c712e1d40848013390454ff13c466',()),
    'Contents/Actors/Resources/BodyResources.cpp':('053f39107f7af4ac28827ab717b5d9383eba933fac37fb9ff090811893fc8ef1',()),
    # The secure scan reads at most the given number of bytes.
    'Utility/Text/GuidParse.cpp':('63d53832dc01b66b583e952db22c4d6979bf4dace1e7c5ea1f5547de64a7f9a9',(
        (b'    const int count = __stdio_common_vsscanf(_CRT_INTERNAL_LOCAL_SCANF_OPTIONS | _CRT_INTERNAL_SCANF_SECURECRT, text, bytes, format, nullptr, arguments);\n',
         b'    const int count = std::vsscanf(std::string(text, strnlen(text, bytes)).c_str(), format, arguments);\n'),)),
    # The backend-independent color blend only.
    'Render/DX7/RendererDX7Operations.cpp':('231a968a70400e928a27749feb2eb67840b320b8523b36af1b29ca83ee2907af',(
        (1,1,b'#include "Render/Renderer.h"\n'),(3,16,b''),(22,367,b''),(380,411,b''))),
    'Resource/Json/JsonCppLoader.cpp':('704aa257fdb99fea4551907a37eeb63d03179e7d24e56b623a2f3467891050e3',(
        (b'  vsnprintf_s(',b'  _vsnprintf_s('),)),
    # Manager startup and shutdown only: process checks, patching and WinMain are desktop code.
    'Client/Application/Launcher.cpp':('4e6392eb11e1bd4f70338dd495ba6eafbbb7f2e8d3cc4122f6e197afaccda68f',(
        (1,1,b'#include "mode_startup.h"\n'),
        *((line,line,b'') for line in (49,59,63,78,80,93,94,96,98,101,102,103,104,105)),
        (111,152,b''),(169,376,b''),(400,773,b''),(1043,1501,b''))),
    'Contents/Configuration/ConfigMgr.cpp':('e837119f94f5665e8267ea4bff6f61c6257e10e38dda3273eca5c9bbef9c950e',(
        (b'#include "Contents/Configuration/ConfigMgr.h"\n',
         b'#include "mode_startup.h"\n#include "Contents/Configuration/ConfigMgr.h"\n'),)),
    # The native destructor calls libcurl even when the library never loaded.
    'Network/Http/CURLMgr.cpp':('1b5300ef05fa521a6e83d5e4976b34cbf8c1dc923de5249b54f436520160a299',(
        (b'  this->globalCleanup();\n',b'  if (this->m_enabled) this->globalCleanup();\n'),)),
    # The random fill only: the content store decodes archives, so no archive keys exist here.
    'Archive/PakAuxiliary.cpp':('3ce13317c880904f32e145da3f7123a14bd55c8c6b971aa901fba23f197b2bab',((33,44,b''),)),
    # The manager object only. Without its watch thread, IsProtected reports false.
    'Security/ThemidaMgr.cpp':('cbd93bce22b01f3075793cc7c6a34bc033f087b258450f4578854409b7bf3db9',(
        (23,42,b''),(104,132,b''),
        (b'#include "Security/ThemidaMgr.h"\n',b'#include "mode_startup.h"\n#include "Security/ThemidaMgr.h"\n'))),
    # Standard C++ requires the specialization to be declared before its first use.
    'UI/ProbabilityTable/UIProbabilityTable.cpp':('27ffe529d3fca4a6d18d4fa54be2830e5f2cb2e51a14042d065b4754820e3839',(
        (113,113,b'template <> void CUIListBoxEx<ProbabilityTable::CUIItem, ProbabilityTable::CItemData>::SelectItem(CUIListItem* item);\n'),)),
    # The browser has no GDI or Winsock exports to compare, so the check counts as failed.
    'Contents/Schedule/CheckGDISchedule.cpp':('12cde8485773135937e760ad7ea9c0973a45e04f5140aa7ba44f4813e9ab2d9b',(
        (b'#include "Network/Connection/ConnectionRuntime.h"\n',b'\n'),
        (27,42,b''))),
    # Fades keep the native 10 ms volume steps. The handle holds the direction and the
    # thread identifier holds the time of the last step.
    'Contents/Sound/SoundMgr.cpp':('3c9ff09219d9bad53ea3f87ecfd9e36fd3119f5b0fc46cb46c1bdadd0acbf787',(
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
    'Utility/Async/NAsyncWorkMgr.cpp':('8ddeb0ca60abf046cdf27de394ff611a68c29398d927552ff490dcbd37c2482d',(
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
    'Network/Packets/ExecutableDigestPacket.cpp':('a7d9fe2ce76aed074f3c86eaebd0c056ae7248e79d149ee6a561e0516e2d2c5d',(
        (36,38,b'  FILE* file = nullptr;\n'),)),
    # Appended text gets the space left in the native 256-byte buffer.
    'Client/Mode/LoginModeNotices.cpp':('772005848bd5d6024248dc638dbb1a03da3f8c7a2670c5d184e83d04d92f7c09',(
        (b'sprintf(text + strlen(text), ',b'std::snprintf(text + strlen(text), sizeof(text) - strlen(text), ',2),)),
    # Another unit constructs these lists, so this owner must emit their setup.
    'UI/AdventureGuide/UIAdventureGuide.cpp':('0631c12b3ef48e345a4c8ce5032abf1f719e582cea1f7788631d7f7b435d18c5',(
        (1945,1945,b'''}
template void CUIListBoxEx<AdventureGuide::CUIItemInfo, AdventureGuide::CItemData>::OnCreate(int, int);
template void CUIListBoxEx<AdventureGuide::CUIMonsterInfo, AdventureGuide::CMonsterData>::OnCreate(int, int);
template void CUIListBoxEx<AdventureGuide::CUIQuestInfo, AdventureGuide::CQuestInfo>::OnCreate(int, int);
template void CUIListBoxEx<AdventureGuide::CUITabInfo, Guide_Intro::Contents>::OnCreate(int, int);
'''),)),
    # Another unit calls this method, so this owner must emit it.
    'Contents/World/WorldProximity.cpp':('c147a820653260b5277574913a84c994d61e3646d14a87b56e66348c0175f42f',(
        (b'__forceinline void CWorld::AddPcPosUnindexed(',b'void CWorld::AddPcPosUnindexed('),)),
    # WebGL is the only driver. It takes the DX9 identity, whose queues and settings it follows.
    'Render/DeviceContext/DCSurface.cpp':('6290b5b2e3879d384098e2ef368e79bb15b7fc690780f1fb0b500b6f02cbb27f',(
        (b'#include "Render/DX7/RenderSystemDX7.h"\n',b'\n'),
        (b'#include "Render/DX9/RenderSystemDX9.h"\n',b'#include "mode_renderer.h"\n'),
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
    'Render/Device/RenderBackends.cpp':('b3dd6805d3beffb0280843f96cee68c56915d9a35c803b5f9c2893d31adf96f6',(
        (b'  backends.push_back({RENDER_BACKEND_DX7, "DirectX 7"});\n',b'\n'),
        (b'"DirectX 9"',b'"WebGL 2"'))),
    'Render/Device/RenderAdapter.cpp':('91837422a35f1bf308eebc1823d7c82ae7d3e14f6c6aa4a68c1cc8ee850c7da1',(
        (b'#include "Render/DX9/DeviceOwnerDX9.h"\n#include "Render/DX9/RenderSystemDX9.h"\n',b'\n\n'),
        (b'#include <atlbase.h>\n',b'\n'),
        (27,34,b'''  if (backend != RENDER_BACKEND_DX9) {
    return {};
  }
  RenderAdapter adapter = SelectedRenderAdapter();
  adapter.description = "WebGL 2";
  return {adapter};
'''),
        (60,64,b'  selected.backend = RENDER_BACKEND_DX9;\n'),
        (80,130,b''))),
    # The page decides the canvas size, so that is the only mode.
    'Render/Device/DisplayMode.cpp':('aa089aa765315aac4018c74f67db857ab27d5b0b4541349001ddd915901f180e',(
        (b'#include "Client/Application/Registry.h"\n',b'#include "Render/DeviceContext/DCSurface.h"\n'),
        (b'#include <atlbase.h>\n#include <d3d9.h>\n',b'\n\n'),
        (22,29,b'''  if (backend != RENDER_BACKEND_DX9) {
    return {};
  }
  const unsigned width = GetRenderSystemHolder()->Width();
  const unsigned height = GetRenderSystemHolder()->Height();
  return {{width, height, 32, fmt::format("{} x {}", width, height)}};
'''),
        (32,81,b''))),
    'Render/DX9/RendererFrameDX9.cpp':('c1501d953960ac23dfdd28b9868434c05fd34d6a7f0940a873c5debbb5565e9f',(
        (b'#include "Render/DX9/DeviceOwnerDX9.h"\n',b'\n'),
        (b'#include "Security/ThemidaMgr.h"\n',b'\n'),
        (24,57,b''))),
    'Render/DX7/RendererPresentationDX7.cpp':('310bdf7b7e536595f5e8a64b792595134672a2648da0a430ccb586f6c6051b3b',(
        (b'#include "Render/DX7/DeviceOwnerDX7.h"\n',b'#include "Render/Renderer.h"\n'),
        (b'#include "Render/DX7/RendererDX7.h"\n',b'\n'),
        (b'#include <timeapi.h>\n',b'\n'),
        (12,75,b''),
        (b'  SetTextColor(context.Dc(), color);\n  TextOutA(context.Dc(), x, y,',b'  context.SetColor(color);\n  context.Draw(x, y,'))),
    # The DC of a worker surface is its BitmapPixels, as in mode_text.cpp.
    'UI/Window/WindowBorder.cpp':('0cdb7664e8ae1371ac769a25122376482c27c80648e0e8e76facd3dc42dc06ee',(
        (b'''    HRGN region = CreatePolygonRgn(points, 3, WINDING);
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
    # A canvas is always 32-bit, and its page position does not belong to the client.
    'Contents/Configuration/ServiceOptions.cpp':('4d9dd6a39d7b0c84c380ee6295f03732207e85afb952e07ed2eecc76695c56e5',(
        (b'''  OSVERSIONINFOA version = {};
  version.dwOSVersionInfoSize = sizeof(version);
  GetVersionExA(&version);

  if (version.dwMajorVersion >= 6 && version.dwMinorVersion >= 2) {
    g_configuredBitsPerPixel = 32;
  }
''',b'  g_configuredBitsPerPixel = 32;\n\n\n\n\n\n\n'),
        (b'  RECT rect;\n  GetWindowRect(hWnd, &rect);\n',b'  const RECT rect{};\n\n'))),
    # Bitmap surfaces own plain memory. Their DC is the BitmapPixels itself, as in mode_text.cpp.
    'Render/DeviceContext/DCBitmap.cpp':('7cc2f1193e4e34041dc6f1592fae6cd4cccbdfbc094fa5ed33715d4a265c53dd',(
        (b'CreateCompatibleDC(nullptr)',b'&this->m_bitmap'),
        (b'''  SelectObject(this->m_bitmap.dc, this->m_bitmap.previous);
  DeleteObject(this->m_bitmap.bitmap);
  DeleteDC(this->m_bitmap.dc);
''',b'  delete[] this->m_bitmap.pixels;\n\n\n'))),
    'Render/Textures/BitmapPixels.cpp':('d8c66c92bc7001edb0514be59fe978d0e4ea57f66888f0e5ed67b1c7c9dc11e7',(
        (b'#include "Render/Textures/BitmapPixels.h"\n',b'#include "Render/Textures/BitmapPixels.h"\n#include "mode_images.h"\n#line 5\n'),
        (b': dc(CreateCompatibleDC(nullptr)), bitmap(nullptr)',b': dc(this), bitmap(nullptr)'),
        (b'  this->bitmap = CreateDIBSection(nullptr, &info, DIB_RGB_COLORS, reinterpret_cast<void**>(&this->pixels), nullptr, 0);\n'
         b'  if (!this->bitmap) {\n    this->pixels = nullptr;\n  }\n\n  this->previous = SelectObject(this->dc, this->bitmap);\n',
         b'  this->pixels = web::newBitmap(newWidth, newHeight);\n\n\n\n\n\n'),
        (b'  this->m_bitmap.bitmap = CreateDIBSection(nullptr, &info, DIB_RGB_COLORS, reinterpret_cast<void**>(&this->m_bitmap.pixels), nullptr, 0);\n'
         b'  if (!this->m_bitmap.bitmap) {\n    this->m_bitmap.pixels = nullptr;\n  }\n\n'
         b'  this->m_bitmap.previous = SelectObject(this->m_bitmap.dc, this->m_bitmap.bitmap);\n',
         b'  this->m_bitmap.pixels = web::newBitmap(width, height);\n\n\n\n\n\n'),
        (b'  info.bmiHeader.biCompression = BI_RGB;\n',b'\n',2),
        (b'    SelectObject(this->m_bitmap.dc, this->m_bitmap.previous);\n    DeleteObject(this->m_bitmap.bitmap);\n',
         b'    delete[] this->m_bitmap.pixels;\n\n'))),
    # Another unit calls this constructor, so this owner must emit it.
    'UI/Party/MiniPartyPlacement.cpp':('8013a0fee3f48973d801e8a771313f4516c7773ba8121cf258bd54da27580287',(
        (b'__forceinline CMiniPartyWndSortArea::CMiniPartyWndSortArea(',b'CMiniPartyWndSortArea::CMiniPartyWndSortArea('),)),
    # Another unit calls this method, so this owner must emit it.
    'Contents/Navigation/NavigationSource.cpp':('c2e2852dd0baf02c45f0cbcae99829afc937f2a9315df6ee4427e3f947c70919',(
        (b'__forceinline NaviCell CNavigationManager::ParseCell(',b'NaviCell CNavigationManager::ParseCell('),)),
    'Contents/Events/ShowRankingScheduler.cpp':('a705bf965d5199840c488b008cefaab5d12e56cf04aeaff61c559c2efbef09eb',(
        (b'#include <crtdbg.h>\n',b'\n'),)),
    'File/DirectoryRemoval.cpp':('98584a783b7c31df6587c1a807fabfcd366bef94dcb3928ca33888866f651b44',()),
}
# Out-of-line copies of MSVC library templates. The generic versions do the same work.
LIBRARY_COPY=re.compile(rb'^template <>(?:\n| )(?:template <>(?:\n| ))?(?:// [^\n]*\n)*[^{};]*\b(?:std|_Mybase)::[^{};]*\{\n.*?^\}\n',re.M|re.S)


LIBRARY_INSTANCE=re.compile(rb'^template __declspec\(noinline\) [^\n]*\bstd::_[^\n]*;\n',re.M)
# x87 functions; compat/angles/ClientAngles.cpp defines the portable versions.
ASSEMBLY=re.compile(rb'^float \w+\(float \w+\) \{\n  __asm \{\n.*?^\}\n',re.M|re.S)
# Localized formats are only known at run time.
RUNTIME_FORMAT=re.compile(rb'\bfmt::format\((?!"|fmt::)((?:[^,;()]|\([^;()]*\))+),')


# Portable replacements, in platform/mode_login.cpp and platform/mode_windows.cpp.
PORTABLE={'UI/Window/UIWindowMgr.cpp':(b'LoadReplaySettings',b'LoadReplayReserved',b'LoadReplayWindows'),
          'UI/Dialogs/UIMessageBox.cpp':(b'LoadServerSelection',b'SaveServerSelection'),
          'Contents/Items/ItemLink.cpp':(b'ItemLinkMessageId',b'ItemLinkNumberText'),**mode_navigation.PORTABLE}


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
        b'#line 1 "'+path.encode()+b'"\n'+text)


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
                     '9f0a42cb01d69ae1376bc5a2b482a64a68fa6cc3ad9b1fbfb3e164083ae2807a')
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
    replace(1798,1803,b'HGLOBAL memory',b'  if (copyGameCode(this->m_code.c_str())) {\n')
    replace(1804,1806,b'EmptyClipboard')
    # Item descriptions are read into a temporary; the viewer keeps its lines.
    replace(3922,3922,b'new char[size + 1]',b'      std::vector<char> storage(size + 1); char* text = storage.data();\n')
    replace(3930,3930,b"text[0] == '%'",b'      if (web::bookColor({text,size})) {\n')
    # Page zero would index before the first line.
    for number in (3967,4001):
        replace(number,number,b'this->m_page > this->m_pageCount',
                b'    if (this->m_page < 1 || this->m_page > this->m_pageCount) {\n')
        replace(number+1,number+1,b'this->m_page = 0;',b'      this->m_page = 1;\n')
    replace(3979,3981,b'new char[',b'''        const std::string text = g_serverLanguage->Prefix(true) + this->m_lines[line];
        this->m_viewer->SendMsg(nullptr, UM_SETTEXT, reinterpret_cast<std::intptr_t>(text.c_str()), 100, 0, 0);
''')
    # Whisper logs become browser downloads instead of files beside the client.
    replace(4967,4972,b'char path[2048]')
    replace(4982,4990,b'std::sprintf(path',b'''  name += ".txt";
  const char* path = "whisper.txt";
  if (this->m_chatHistory->SaveChatLog(path) && saveDialogChat(path, name)) {
    const std::string message = name + " was sent to the browser downloads.";
''')
    replace(6400,6411,b'_setmbcp',b'  const int width = web::nameWidth(name);\n')
    replace(9521,9521,b'new char[110]',b'  char title[136];\n')
    replace(9788,9789,b'sprintf_s(cursor',
            b'''  const int written = remaining > 0 ? std::snprintf(cursor, remaining, LookupMessage(MSI_EA_OBTAIN), item->quantity) : -1;
  if (written > 0 && written < remaining) {
''')
    # Another unit calls this method, so this owner must emit it.
    replace(10199,10199,b'inline int CSession::GetTraitStat',b'int CSession::GetTraitStat(int type) {\n')
    # Callers copy the result at once. Markers may make it longer than the input.
    replace(12108,12110,b'char* segmentBuffer',b'  static std::string result;\n  result.clear();\n')
    replace(12115,12115,b'marker != nullptr',b"    if (marker != nullptr && end - marker >= 3) {\n")
    replace(12119,12121,b'std::strcpy(segmentBuffer',b'      result += segment;\n')
    replace(12124,12124,b'return result;',b'  return result.data();\n')
    replace(12191,12196,b'strncpy_s(cursor',b'  web::appendSegment(cursor, remaining, text);\n')
    text=b''.join(lines)
    # These helpers take array references: an unsized destination cannot compile.
    for name,bounded in ((b'sprintf',b'sprintf_s'),(b'strcpy',b'web::copyText'),(b'strcat',b'web::appendText')):
        text=text.replace(b'std::'+name+b'(',bounded+b'(')
    (BUILD/'modes/UIChooseSellBuyWnd.cpp').write_bytes(
        b'#include "mode_dialogs.h"\n#line 1 "'+path.encode()+b'"\n'+text)


def navigation():
    path,data=source('Contents/Navigation/NavigationRoute.cpp',
                     'a2d217a687588c9f8ea6af1236a0c7737a6c79dac06127da68ed5284b159d3ea')
    size=b'static_cast<int>(bracketed.size())'
    if data.count(size)!=1: raise ValueError('Unexpected native route label conversion')
    # The native label buffer holds 100 characters, including its terminator.
    (BUILD/'modes/NavigationRoute.cpp').write_bytes(b'#line 1 "'+path.encode()+b'"\n'+
        data.replace(size,b'static_cast<int>(std::min<std::size_t>(bracketed.size(), 99))'))


def generate():
    units=[*WINDOW_UNITS,'--crt',*CRT_UNITS,*(f'build/modes/{generated_name(unit)}' for unit in ADAPTED_UNITS),*SERIAL_UNITS,*C_UNITS]
    names=[unit.rsplit('/',1)[-1] for unit in units]
    repeated=sorted({name for name in names if names.count(name)>1})
    if repeated: raise ValueError(f'Units share an object name: {repeated}')
    _,data=source('UI/Lists/UIScrollBar.cpp','7bd9c8941cffcc0b0f9b66f77948e6bf845865d545de98c26eed9611c8c33ecf')
    # The three unused GDI+ aliases have no readers. TextContext owns shaping.
    alias=b'FontCache& fonts = g_fontCache;'
    if data.count(alias)!=3: raise ValueError('Unexpected scrollbar font aliases')
    log=b'std::fopen(path, "w")'
    if data.count(log)!=1: raise ValueError('Unexpected chat log output')
    (BUILD/'modes/UIScrollBar.cpp').write_bytes(
        b'#include "mode_files.h"\n#line 1\n'+data.replace(alias,b'').replace(log,b'web::openFile(path, "w")'))
    _,data=source('UI/Items/UIItemWindows.cpp','74b41324d0971be453c2bcee9505459420209beda017c1c4797db0be859b546c')
    lines=data.splitlines(keepends=True)
    lines[4176:4178]=[b'  static thread_local char buffer[0x800];\n',b'\n']
    lines[4180]=b'  std::vsnprintf(buffer,sizeof(buffer),format,arguments);\n'
    for number in (5886,6002):
        lines[number-1]=lines[number-1].replace(b'std::max(',b'std::max<std::size_t>(')
    (BUILD/'modes/UIItemWindows.cpp').write_bytes(b''.join(lines))
    dialogs()
    navigation()
    for unit in ADAPTED_UNITS: adapt(unit)
    # The compile step reads this file: the list is too long for a Windows command line.
    (BUILD/'modes/units.txt').write_text('\n'.join(units)+'\n',encoding='utf-8',newline='\n')


if __name__=='__main__': generate()
