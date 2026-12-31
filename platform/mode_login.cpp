#include "mode_platform.h"
#include "mode_guards.h"
#include "UI/Buttons/UITextButton.h"
#include "UI/Text/ColoredText.h"

#include "Client/Application/ApplicationMessages.h"
#include "Client/Mode/CLoginMode.h"
#include "Client/Mode/CGameMode.h"
#include "Client/Mode/ModeMessage.h"
#include "Client/Mode/ModeMgr.h"
#include "Client/Application/ApplicationWindow.h"
#include "Client/Application/Timer.h"
#include "Client/Input/Mouse.h"
#include "Contents/Configuration/ServiceConfiguration.h"
#include "Contents/Configuration/ServiceEnums.h"
#include "Contents/Sound/SoundMgr.h"
#include "Contents/Tables/MessageTable.h"
#include "Network/Connection/Connection.h"
#include "Render/RenderSystemBase.h"
#include "Render/Renderer.h"
#include "Render/Textures/Texture.h"
#include <algorithm>
#include "Resource/Bitmap/BitmapResource.h"
#include "Resource/Bitmap/TextureNames.h"
#include "Resource/ResourceMgr.h"
#include "Resource/MSGSTRINGID.h"
#include "UI/Dialogs/UIWaitWnd.h"
#include "UI/Text/UITransBalloonText.h"
#include "UI/Window/UIEnums.h"
#include "UI/Window/UIWindowMgr.h"
#include "UI/Window/WindowId.h"
#include <cstring>
#include <timeapi.h>

#include "Client/Mode/ModeFade.cpp"
#include "Render/Drawing/ActionSpriteDrawing.cpp"
#include <d3d9types.h>
#include "Client/Session/Session.h"
#include "Client/Session/SessionOptionId.h"
#include "Render/DeviceContext/RenderSystemHolder.h"
#include "UI/Party/MiniPartyGrid.h"
#include "UI/Party/MiniPartyWndAreaMgr.h"
#include "UI/Shortcuts/UIShortCutWnd.h"
#include "UI/Skill/UISkillDescribeWnd.h"
#include "UI/Text/UIRoundBoxTooltipWnd.h"
#include "Client/Application/Launcher.h"
#include "Client/Stove/StoveMgr.h"
#include "Contents/Actors/ActorEnums.h"
#include "Contents/Actors/MousePointer.h"
#include "Resource/Sprites/ActionResource.h"
#include "Resource/Sprites/SpriteResource.h"
#include "Contents/Schedule/TimeScheduler.h"
#include "Contents/Async/AsyncWorkMgr.h"
#include "Contents/Configuration/ServiceOptions.h"
#include "Contents/Guild/GuildInfo.h"
#include "Contents/EntryQueue/EntryQueueMgr.h"
#include "Utility/Hash/GGHashMgr.h"
#include "UI/GameSettings/TalkType.h"
#include "UI/Items/UIItemStoreComboBox.h"
#include "UI/Login/UIPasswordWnd.h"
#include "UI/Login/UINewSelectCharWnd.h"
#include "UI/Login/UISelCharForUServerWnd.h"
#include "UI/Login/UISelectServerWnd.h"
#include "UI/Dialogs/UIMenuWnd.h"
#include "UI/Login/UISecondPasswordEditWnd.h"
#include "Security/NProtectGameGuardMgr.h"
#include "Security/ReassemblyPacketMgr.h"
#include "Client/Stove/StovePCSDK.h"
#include "Network/Packets/PacketId.h"
#include "Archive/PakRegistry.h"
#include "Client/Input/InputCharset.h"
#include "Contents/Actors/Pc.h"
#include "Contents/World/World.h"
#include "Resource/World/TerrainResource.h"
#include "Contents/Messenger/MessengerWindows.h"
#include "Contents/Messenger/EquipmentProperties.h"
#include "UI/Gauges/UIPcGage.h"
#include "Contents/Actors/PlayerNameDictionary.h"
#include "Contents/CashEmotion/CashEmotionMgr.h"
#include "Contents/Emblems/EmblemDataMgr.h"
#include "Contents/Events/CheckAttendanceMgr.h"
#include "Contents/Guild/GuildMgr.h"
#include "Contents/Jobs/JobInheritance.h"
#include "Contents/Jobs/JobId.h"
#include "Script/LuaScript.h"
#include "Contents/Quest/RenewQuestMgr.h"
#include "Contents/Rodex/RodexMailStore.h"
#include "Contents/RuneSystem/RuneSystem.h"
#include "Contents/Tables/TipOfTheDay.h"
#include "Contents/UserData/AccountLinkedUserDataMgr.h"
#include "Contents/UserData/CharacterLinkedUserDataMgr.h"
#include "UI/Edit/UIEditCtrl.h"
#include "UI/Lists/UIListBox.h"
#include "Utility/Cipher/EncryptedName.h"
#include "Utility/Cipher/CryptName.h"
#include "Utility/Cipher/Obfuscate.h"
#include "Utility/Cipher/AES.h"
#include "Utility/Cipher/Rijndael.h"
#include "Utility/Random/RandomBytes.h"
#include "Utility/Text/FormatString.h"
#include "UI/Replay/UISelectReplayDataWnd.h"
#include "UI/Replay/UIReplayListBox.h"
#include <random>
#include <stdexcept>
#include <emscripten.h>

#include "mode_settings.h"
#include "Client/Application/Registry.h"

CInstantVar& ModeSessionOptions() { return g_session.m_options; }
#include "Utility/Math/AffineMatrix.h"
#include <cmath>
#include "UI/Chat/UISubChatHisWnd.h"
#include "UI/Chat/UISubChatMiniWnd.h"
#include "UI/Chat/UINewChatWnd.h"
#include "UI/Chat/UIWhisperWnd.h"
#include "UI/Text/TextWrapping.h"
#include "UI/Cooldowns/CooldownOwner.h"
#include "Contents/Events/RouletteMgr.h"
#include "Contents/Map/MapSkyMgr.h"
#include "Render/Textures/TextureCache.h"
#include "Render/Primitives/TextureQuad.h"
#include "Render/Textures/Surface.h"
#include "Render/DeviceContext/DeviceContext.h"
#include "UI/CashShop/UICashShopWnd.h"
#include "UI/Chat/UIChatRoomMakeWnd.h"
#include "UI/Chat/UIChatRoomWnd.h"
#include "UI/Clan/UIClanWnd.h"
#include "UI/Dialogs/UIEditctrlWnd.h"
#include "UI/Dialogs/UILoadingWnd.h"
#include "UI/Dialogs/UIMessageBox.h"
#include "UI/Dialogs/UIProhibitListWnd.h"
#include "UI/Dialogs/UIRPImageWnd2.h"
#include "UI/Dialogs/UITipboxWnd.h"
#include "UI/Events/UIRoulletteWnd.h"
#include "UI/Guild/UIGuildWnd.h"
#include "UI/Guild/UIGuild_Storage_Log.h"
#include "UI/Items/UICollectionSystemWnd.h"
#include "UI/Items/UIItemStoreWnd.h"
#include "UI/Lists/UIDropDownBox.h"
#include "UI/Login/UILoginOTPWnd.h"
#include "UI/Login/UILoginWnd.h"
#include "UI/Login/UIWaitDBSaveWnd.h"
#include "UI/Macro/UICaptchaPreviewWnd.h"
#include "UI/Macro/UICaptchaRegisterWnd.h"
#include "UI/Macro/UIMacroBlackListCheckWnd.h"
#include "UI/Macro/UIMacroDetectorWnd.h"
#include "UI/Macro/UIMacroUserInfoWnd.h"
#include "UI/Navigation/UIMemorialDunWnd.h"
#include "UI/Navigation/UIMiniMapWnd.h"
#include "UI/Navigation/UINavigationV4Wnd.h"
#include "UI/Navigation/UIRoMapWnd.h"
#include "UI/Quest/UIQuestDisplay.h"
#include "UI/Shop/UIBank_NewWnd.h"
#include "UI/Skill/UINewSkillListWnd.h"
#include "UI/Skill/UISkillListWnd.h"
#include "UI/Status/UIHomunInfoWnd.h"
#include "UI/Status/UIMerInfoWnd.h"
#include "UI/Status/UIPetInfoWnd.h"
#include "Contents/Skin/SkinMgr.h"
#include "Resource/Bitmap/SkinPalette.h"
#include "UI/Dialogs/MessageBoxType.h"
#include "UI/Buttons/UIBitmapButton.h"
#include "UI/Buttons/UIStaticBitmap.h"
#include "UI/Buttons/UITextButton.h"
#include "UI/Text/UITextViewer.h"
#include "mode_countdown.h"
#include "UI/Layout/SnapMgr.h"
#include "UI/Window/InputFocus.h"
constexpr int SW_SHOWNORMAL=1;
extern int ShellExecuteA(HWND,const char*,const char*,const char*,const char*,int);
extern "C" void web_mouse_next();
#include "Render/DeviceContext/DCBitmap.h"
#include "Render/Primitives/RenderPrimitive.h"
#include "Render/Primitives/RenderQueues.h"
#include "Client/Mode/ModeDragState.h"
#include "Client/Mode/GameModeEnums.h"
#include "UI/Text/TextMarkup.h"
#include "UI/Navigation/NavigationLink.h"
#include "mode_label.h"
#include "Render/Text/TextContext.h"
#include "Contents/Hotkeys/HotkeyInfo.h"
#include "UI/Party/UIMiniPartyWnd.h"
#include "UI/Login/UIChangeNameWnd.h"
constexpr int VK_SHIFT=0x10;
#include "UI/Chat/UIChatRoomTitle.h"
#include "UI/Shop/UIMerchantShopTitle.h"
#include "UI/Buttons/UIItemTagButton.h"
#include "Client/Input/InputCharset.h"
#include "mode_markup.h"
#include "Utility/Text/TextTokens.h"
#include "Network/TextEncoding.h"
unsigned TextContext::FindCharsetMarker(const char* text,unsigned bytes) {
    return g_inlineCharset && text ? web::charsetMarker({text,bytes}) : bytes;
}
#include "UI/Buttons/UICheckBox.h"
#include "UI/Lists/UITabControl.h"
#include "UI/Buttons/ButtonState.h"
#include "UI/Text/UIStaticText.h"
#include "UI/Buttons/UIBmpRadioBtn.h"
#include "UI/Buttons/UIBmpTextButton.h"
#include "UI/Gauges/UIBarGraph.h"
#include "UI/Lists/ScrollBarState.h"
#include "UI/Lists/UIScrollBarVariants.h"
#include "UI/Edit/UIItemTagCtrl.h"
#include "UI/Rodex/UIRodexComposeWnd.h"
#include "UI/Text/UIStaticText_LF.h"
#include "UI/Navigation/UIListBoxNavi.h"
#include "UI/Lists/UIScrollBar.h"
#include <memory>
#include "UI/Buttons/UISlotBmpButton.h"
#include "UI/Buttons/UIStaticBitmap.h"
#include "UI/Login/FuncDrawWNDChar.h"
#include "Utility/Timestamp.h"
#include "Contents/Sprites/SpriteRidingOffset.h"
#include "Contents/Async/AsyncWorkMgr.h"
#include "Contents/Actors/Pc.h"
#include "Contents/UserData/AccountLinkedUserDataMgr.h"
#include "Network/Packets/PacketLengths.h"
#include "Network/Packets/PacketId.h"
#include "Script/LuaScript.h"
EM_JS(int,loadLoginIndex,(const char* key,int total,int fallback),{
    const bytes=Module['uiSettings'].read('fe',UTF8ToString(key));
    if (!bytes) return fallback;
    const slot=new DataView(bytes.buffer,bytes.byteOffset,4).getUint32(0,true);
    return slot<total ? slot : 0;
});
EM_JS(void,saveLoginIndex,(const char* key,int slot),{
    const store=Module['uiSettings'];
    const bytes=new Uint8Array(4);
    new DataView(bytes.buffer).setUint32(0,slot,true);
    if (!store.write('fe',UTF8ToString(key),bytes)) throw Error('Login preference storage unavailable');
    store.flush();
});
#include "UI/Login/UIEmailAddressWnd.h"
#include <fmt/format.h>
#include "UI/Lists/UIComboBox.h"
#include "UI/Lists/UIComboBoxWnd.h"
#include "UI/Lists/UIListBoxID.h"
#include "UI/Lists/UIComboBoxEx.h"
#include "UI/Lists/UIListBoxEx.h"
#include "UI/Navigation/UIScrollBarNavi.h"
void UISelectServerWnd::LoadServerSelection(const char* key) {
    m_selectedServer=loadLoginIndex(key,INT_MAX,g_serviceType);
}
void UISelectServerWnd::SaveServerSelection(const char* key) {
    m_selectedServer=m_serverList->selected;
    saveLoginIndex(key,m_selectedServer);
}
#include "UI/Text/UITransBalloonText.h"
#include "Contents/Map/MapSkyMgr.h"
#include "UI/Dialogs/UINpcEditDialogWnd.h"
#include "UI/Dialogs/UIRPImageWnd.h"
#include "Contents/Tables/ForbiddenWords.h"
#include "Client/Replay/Replay.h"
#include "Client/Replay/ReplayEvent.h"
#include "Network/Packets/ZoneEnterPacket.h"
#include "Contents/Items/ItemInfo.h"
#include "LoginFrame.inc"
#include "mode_messages.h"

#include "Contents/Tables/TipBoxTitles.h"
#include "mode_wrap.h"

static void wrapNative(const char* text,std::vector<std::string>& lines,int width,bool rich,bool cr) {
    if (!text) return;
    web::wrapLines(text,lines,width,rich,cr,g_inlineCharset!=0,[](std::string_view tail) {
        return g_serverLanguage->NextChar(tail.data(),int(tail.size()))-tail.data();
    },[](int id) {
        ITEM_INFO item;
        item.SetItemId(id);
        char name[260]={};
        int capacity=sizeof(name);
        item.GetIdDisplayName(name,capacity,0);
        name[sizeof(name)-1]=0;
        return std::string(name);
    });
}
void AppendLine(std::vector<std::string>& lines,const char* text) {lines.emplace_back(text);}
int ParseItemIdTag(const char* text,const char* end,int& length,int& itemId) {
    return web::itemToken({text,size_t(end-text)},length,itemId);
}
void WrapPlainText(const char* text,std::vector<std::string>& lines,int width) {
    wrapNative(text,lines,width,false,false);
}
void WrapRichText(const char* text,std::vector<std::string>& lines,int width,bool cr) {
    wrapNative(text,lines,width,true,cr);
}

std::string UIItemTagCtrl::ItemLinkNumberText(int value) {
    return GetNavigationLinkParser()->EncodeNavigationNumber(value);
}
bool CTagMgr::HasUnownedItemLink(std::string text) {
    const bool valid=web::validItemLinks(text,[this](std::string_view payload) {
        const int id=GetLinkedItemId(std::string(payload));
        if (id<0) return false;
        if (payload.starts_with("00000T")) return g_itemTagOwner && id<=g_itemTagOwner->maxTipId;
        return g_session.LookupClientItem(id,0).itemIndex>0 || g_session.IsWearingItem(id) || g_session.HasCartItemId(id);
    });
    if (!valid) g_windowMgr.SendNotice(UIM_PUSHINTOCHATHISTORY,
        reinterpret_cast<std::intptr_t>(LookupMessage(MSI_MSG_IS_ILLEGAL_TAG_MSG)),0xff,0,0,0);
    return !valid;
}

std::string CTagMgr::FormatMessageArguments(std::string value,int messageId) {
    const auto comma=value.find(',');
    const auto args=comma==value.npos ? std::string_view{} : std::string_view(value).substr(comma+1);
    return web::formatMessage(LookupMessage(messageId),args,LookupMessage);
}

std::string CTagMgr::ExpandMessages(std::string text) {
    std::string result=text;
    for (unsigned depth=0;depth<64;++depth) {
        const auto begin=result.find("<MSG>");
        if (begin==result.npos) return result;
        const auto end=result.find("</MSG>",begin+5);
        if (end==result.npos) return text;
        auto value=result.substr(begin+5,end-begin-5);
        const int id=value.starts_with("MSI_") ? FindMessageId(value.substr(0,value.find(',')).c_str()) : web::messageNumber(value);
        auto message=FormatMessageArguments(std::move(value),id);
        if (result.size()-(end+6-begin)+message.size()>65536) return text;
        result.replace(begin,end+6-begin,message);
    }
    return result.find("<MSG>")==result.npos ? result : text;
}
