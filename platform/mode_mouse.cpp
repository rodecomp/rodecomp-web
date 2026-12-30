#include "mode_startup.h"
#include "Client/Input/Mouse.h"
#include <emscripten.h>
#include <timeapi.h>
#include "Mouse.inc"

namespace {
struct Sample {int x,y; unsigned buttons; int wheel; bool move;};
Sample events[128];
unsigned head=0,count=0,lastButtons=0;
}
void CMouse::SetX(int value) { pendingX=x=value; }
void CMouse::SetY(int value) { pendingY=y=value; }
// Only the wheel arrives as a message, so that plugins can hook it. The page sends the rest as samples.
void CMouse::Message(HWND,UINT message,WPARAM keys,LPARAM) {
    if (message==WM_MOUSEWHEEL) pendingWheel=static_cast<std::int16_t>(keys>>16);
}
extern "C" EMSCRIPTEN_KEEPALIVE void web_mouse_cancel() {
    head=count=lastButtons=0;
    g_mouse.Reset();
    g_mouse.pendingWheel=g_mouse.wheel=0;
}
extern "C" EMSCRIPTEN_KEEPALIVE int web_mouse(int x,int y,unsigned buttons,int wheel) {
    const bool move=!wheel && buttons==lastButtons;
    // A frame takes one sample, so waiting moves would make the cursor trail the pointer.
    if (move && count) {
        auto& last=events[(head+count-1)%128];
        if (last.move) {last.x=x; last.y=y; return 0;}
    }
    if (count==128) {web_mouse_cancel();return -1;}
    events[(head+count++)%128]={x,y,buttons,wheel,move};
    lastButtons=buttons;
    return 0;
}
// Preserve button edges across frames, even if press and release arrive in one tick.
extern "C" EMSCRIPTEN_KEEPALIVE void web_mouse_next() {
    if (!count) return;
    const auto sample=events[head];
    head=(head+1)%128; --count;
    g_mouse.pendingX=sample.x; g_mouse.pendingY=sample.y;
    g_mouse.pendingButtons[0]=sample.buttons&1;
    g_mouse.pendingButtons[1]=(sample.buttons>>1)&1;
    if (sample.wheel) g_mouse.Message(nullptr,WM_MOUSEWHEEL,static_cast<WPARAM>(sample.wheel)<<16,0);
}
