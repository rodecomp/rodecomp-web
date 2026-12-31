#include "mode_edit.h"
#include "mode_charset.h"
#include "Client/Input/InputCharset.h"
#include "Client/Input/LanguageTC.h"
#include "Render/Text/TextContext.h"
#include "Utility/Text/LanguageCharset.h"
#include "Network/TextEncoding.h"
#include "Utility/Text/TextTokens.h"
#include "Contents/Configuration/ServiceConfiguration.h"
#include "Contents/Configuration/ServiceEnums.h"
#include "File/ResourcePath.h"
#include "Resource/ResourceMgr.h"
#include "UI/Window/UIEnums.h"
#include "UI/Window/UIWindowMgr.h"
#include "UI/Chat/UINewChatWnd.h"
#include "UI/Lists/UIMemberListBox.h"
#include "UI/Macro/UICaptchaPreviewWnd.h"
#include "UI/Macro/UIMacroDetectorWnd.h"
#include "UI/Text/UIRoundBoxTooltipWnd.h"
#include <emscripten.h>

EM_JS(void,cancelEditorComposition,(),{ Module['cancelEditorComposition'](); });
#include "UI/Window/WindowId.h"
#include "UI/Macro/UIMacroDetectorWnd.h"
#include <array>
#include <memory>

constexpr int VK_OEM_1=0xba, VK_OEM_MINUS=0xbd, VK_OEM_2=0xbf;
unsigned InlineCharset(const char* marker);
// The browser's language as Windows numbers it, for those with a folder of their own in the client. Otherwise English.
EM_JS(unsigned,GetUserDefaultLangID,(),{
    return ({it:16,pt:22,tr:31,de:7})[(navigator.language ?? "").slice(0,2).toLowerCase()] ?? 9;
});

EM_ASYNC_JS(int,copySelectionText,(const char* text),{
    return await Module['clipboard'](false,UTF8ToString(text)) ? 1 : 0;
});
EM_ASYNC_JS(char*,readSelectionText,(),{
    const value=await Module['clipboard'](true);
    if (typeof value!=='string' || value.length===0 || value.length>16384 || value.includes(String.fromCharCode(0))) return 0;
    const length=lengthBytesUTF8(value)+1;
    const result=_malloc(length);
    if (result) stringToUTF8(value,result,length);
    return result;
});

static bool copySelection(CLanguage& input) {
    int begin,end;
    input.SelectionRange(begin,end);
    if (begin<0 || end<=begin || static_cast<size_t>(end)>input.text.size() || end-begin>16384) return false;
    if (input.password) return copySelectionText(std::string(end-begin,'*').c_str());
    return copySelectionText(ToUtf8(input.text.substr(begin,end-begin),input.codePage).c_str());
}
void CLanguage::CopySelection() { copySelection(*this); }
void CLanguage::Paste() {
    auto* focus=g_windowMgr.GetFocusWindow();
    if (!focus || g_windowMgr.macroDetectorEditWnd==focus || g_windowMgr.LookupWindow(WID_NEWMAKECHARWND) ||
        g_windowMgr.LookupWindow(WID_CHANGENAMEWND)) return;
    std::unique_ptr<char,decltype(&std::free)> data(readSelectionText(),std::free);
    if (!data || focus!=g_windowMgr.GetFocusWindow()) return;
    if (const auto value=web::encodeText(codePage,data.get())) Insert(value->c_str());
}
// The browser owns the candidate list. Only native composition boundaries
// are consumed here; committed text arrives separately from the DOM editor.
LRESULT CLanguage::Message(HWND,UINT message,WPARAM,LPARAM,std::uint8_t& handled) {
    constexpr UINT startComposition=0x010d, endComposition=0x010e;
    handled=1;
    switch (message) {
    case startComposition:
        StartComposition();
        DeleteSelection();
        break;
    case endComposition:
        EndComposition();
        candidate.clear();
        compositionCursor=0;
        break;
    default:
        handled=0;
    }
    return 0;
}
void CLanguage::RefreshComposition() {
    candidate=composition;
    if (!password) SuggestChatCommand((text+candidate).c_str());
}
#include "Language.inc"
