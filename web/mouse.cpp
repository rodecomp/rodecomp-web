#include "runtime.h"
#include "Client/Input/Mouse.h"
#include <emscripten.h>

extern "C" void web_mouse_next();
extern "C" EMSCRIPTEN_KEEPALIVE int viewer_mouse_step() {
    web_mouse_next();
    g_mouse.Update();
    if (g_mouse.buttons[0]!=MOUSE_BUTTON_HELD || (!g_mouse.deltaX && !g_mouse.deltaY)) return 0;
    return web_enqueue_event(1,g_mouse.deltaX,g_mouse.deltaY);
}
