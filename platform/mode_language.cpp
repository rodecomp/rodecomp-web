#include "mode_edit.h"
#include "Client/Input/InputCharset.h"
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
#include "path_encoding.h"
#include <memory>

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

static bool copySelection(CLanguageBase& input) {
    int begin,end;
    input.SelectionRange(begin,end);
    if (begin<0 || end<=begin || static_cast<size_t>(end)>input.text.size() || end-begin>16384) return false;
    if (input.password) return copySelectionText(std::string(end-begin,'*').c_str());
    const auto selected=std::string_view(input.text).substr(begin,end-begin);
    if (input.codePage==949) {
        auto value=platform::cp949_to_utf8(selected);
        return value && copySelectionText(value->c_str());
    }
    if (input.codePage!=65001 && !std::all_of(selected.begin(),selected.end(),[](unsigned char c){return c<128;})) return false;
    return platform::utf8_to_utf16(selected) && copySelectionText(std::string(selected).c_str());
}
void CLanguageBase::CopySelection() { copySelection(*this); }
void CLanguageBase::Paste() {
    auto* focus=g_windowMgr.GetHoverWindow();
    if (!focus || g_windowMgr.macroDetectorEditWnd==focus || g_windowMgr.LookupWindow(WID_NEWMAKECHARWND) ||
        g_windowMgr.LookupWindow(WID_CHANGENAMEWND)) return;
    std::unique_ptr<char,decltype(&std::free)> data(readSelectionText(),std::free);
    if (!data || focus!=g_windowMgr.GetHoverWindow()) return;
    if (codePage==949) {
        auto value=platform::utf8_to_cp949(data.get());
        if (value) Insert(value->c_str());
    } else if (codePage==65001 || std::all_of(data.get(),data.get()+std::strlen(data.get()),[](unsigned char c){return c<128;})) {
        Insert(data.get());
    }
}
// The browser owns the candidate list. Only native composition boundaries
// are consumed here; committed text arrives separately from the DOM editor.
LRESULT CLanguageBase::Message(HWND,UINT message,WPARAM,LPARAM,std::uint8_t& handled) {
    constexpr UINT startComposition=0x010d, endComposition=0x010e;
    handled=1;
    switch (message) {
    case startComposition:
        ResetState();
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
void CLanguageBase::RefreshComposition() {
    candidate=composition;
    if (!password) SuggestChatCommand((text+candidate).c_str());
}
#include "Language.inc"
