#pragma once
#include "window_crt.h"
#include "mode_multibyte.h"

constexpr int WM_KEYDOWN=0x100, WM_CHAR=0x102, WM_IME_COMPOSITION=0x10f;
constexpr int VK_BACK=8, VK_TAB=9, VK_RETURN=13, VK_ESCAPE=27, VK_SHIFT=16, VK_END=35, VK_HOME=36, VK_LEFT=37, VK_UP=38, VK_RIGHT=39,
              VK_DOWN=40, VK_INSERT=45, VK_DELETE=46;
constexpr int VK_CONTROL=17, VK_MENU=18, VK_CAPITAL=20, VK_SPACE=32, VK_NUMLOCK=144, VK_PRIOR=33, VK_NEXT=34, VK_SNAPSHOT=44, VK_SCROLL=145,
              VK_OEM_COMMA=188, VK_OEM_PERIOD=190, VK_PROCESSKEY=229;
constexpr int VK_F1=112, VK_F2=113, VK_F3=114, VK_F4=115, VK_F5=116, VK_F6=117, VK_F7=118, VK_F8=119, VK_F9=120,
              VK_F10=121, VK_F11=122, VK_F12=123;
extern "C" int workerModifier(int key);
inline short GetKeyState(int key) {
    // The keys native code asks about. The host tracks exactly these; 1 is the left mouse button.
    if ((key<VK_SHIFT || key>VK_MENU) && key!=VK_CAPITAL && key!=VK_TAB && key!=1) throw std::invalid_argument("Unsupported key state");
    return workerModifier(key) ? -32768 : 0;
}
// Plugins ask for any key.
inline short GetAsyncKeyState(int key) {return workerModifier(key) ? -32768 : 0;}
constexpr BYTE HIBYTE(unsigned value) {return static_cast<BYTE>(value>>8);}
