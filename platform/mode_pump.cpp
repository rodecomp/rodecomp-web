#include "mode_edit.h"
#include "Client/Application/ApplicationMessages.h"
#include "Client/Application/ApplicationWindow.h"
#include "Client/Input/InputCharset.h"
#include "Client/Session/Session.h"
#include "Contents/Configuration/ServiceConfiguration.h"
#include "Contents/Configuration/ServiceEnums.h"
#include "Contents/Skills/AutomaticSkills.h"
#include "UI/Window/UIEnums.h"
#include "UI/Window/UIWindowMgr.h"
#include "UI/Window/WindowId.h"
#include <emscripten.h>

// Advances a volume fade that the desktop runs on its own thread.
namespace web { void stepFade(); }

namespace {
constexpr UINT WM_KEYUP=0x101, WM_SYSKEYDOWN=0x104;
// The native key and character cases, without the desktop window messages.
#include "Keys.inc"

struct Message { UINT kind; WPARAM key; LPARAM data; };
constexpr unsigned capacity=1024;
Message messages[capacity];
unsigned head=0,count=0;

bool post(Message message) {
    if (count==capacity) return false;
    messages[(head+count++)%capacity]=message;
    return true;
}
}

// Drop queued input when the page loses focus, so no stale key reaches a new screen.
extern "C" EMSCRIPTEN_KEEPALIVE void web_input_cancel() { head=count=0; }

// The key is the virtual key of the player's layout and the scan code is its hardware position, or 0.
extern "C" EMSCRIPTEN_KEEPALIVE int web_key(unsigned key,unsigned scan,int down,int repeat,int alt) {
    if (!key || key>255 || scan>511) return -1;
    const auto data=static_cast<LPARAM>(1u | (scan<<16) | (alt ? 1u<<29 : 0) | (repeat || !down ? 1u<<30 : 0) | (down ? 0 : 1u<<31));
    return post({down ? (alt ? WM_SYSKEYDOWN : WM_KEYDOWN) : WM_KEYUP,key,data}) ? 0 : -1;
}

// Committed UTF-8 text becomes one native character message per code-page character.
extern "C" EMSCRIPTEN_KEEPALIVE int web_text(const char* text) {
    const unsigned page=g_serverLanguage ? g_serverLanguage->codePage : g_textCodePage;
    const auto encoded=web::encodeText(page,text);
    if (!encoded || encoded->size()>capacity-count) return -1;
    for (size_t i=0;i<encoded->size();++i) {
        WPARAM value=static_cast<unsigned char>((*encoded)[i]);
        if (web::leadByte(page,static_cast<unsigned char>(value)) && i+1<encoded->size()) value|=static_cast<WPARAM>(static_cast<unsigned char>((*encoded)[++i]))<<8;
        post({WM_CHAR,value,1});
    }
    return 0;
}

// The part of the native window procedure that keys and characters reach. Plugins hook it to take them first.
LRESULT CALLBACK WindowProc(HWND,UINT message,WPARAM key,LPARAM data) { return dispatchKey(message,key,data); }

// The page moves its own window, so the native drag has no counterpart.
void PumpApplicationMessages() {
    web::stepFade();
    while (count) {
        const auto message=messages[head];
        head=(head+1)%capacity; --count;
        WindowProc(hWnd,message.kind,message.key,message.data);
    }
}
