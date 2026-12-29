#pragma once
#include <windows.h>
#include <shellapi.h>
#include <emscripten.h>

// The two native MB_OK calls occur after shutdown was requested. Report the
// category, not private provider diagnostics. There is no synchronous dismissal.
EM_JS(void, web_mode_notice, (int external), {
    Module['modeNotice'](external===1 ? 'external-navigation-denied' : external===2 ? 'native-error' : 'integrity-service-error');
});
// Only the local test page asks for the text.
EM_JS(void, web_mode_message, (const char* caption,const char* text), {
    const bytes=pointer => pointer ? HEAPU8.slice(pointer,HEAPU8.indexOf(0,pointer)) : new Uint8Array();
    Module['modeMessage']?.(bytes(caption),bytes(text));
});
int MessageBoxA(HWND, const char* text, const char* caption, unsigned) {
    web_mode_message(caption,text);
    // Startup uses "GameGuard Error : <code>", the modes "nProtect GameGuard".
    web_mode_notice(caption && std::strstr(caption,"GameGuard") ? 0 : 2);
    return 0;
}

// A quitting worker cannot open the desktop client's regional HTTP landing page.
int ShellExecuteA(HWND,const char*,const char*,const char*,const char*,int) {
    web_mode_notice(1);
    return 5; // SE_ERR_ACCESSDENIED
}
