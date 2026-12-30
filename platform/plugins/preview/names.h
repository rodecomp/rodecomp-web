// Included before each source of the desktop manager's preview scenes (scripts/preview_scenes.py): the Windows
// names they use that compat/include does not have. A plugin's DLL is one of the plugins linked into this
// client, and the environment holds what the page chose for the scene.
#pragma once
#include <windows.h>
#include <cstdint>
#include <emscripten.h>
#include "RoPlugin.h"

class CRenderSystemBase;

using ULONGLONG=std::uint64_t;
using ULONG64=std::uint64_t;
using SHORT=short;
inline ULONGLONG GetTickCount64() { return static_cast<ULONGLONG>(emscripten_get_now()); }
inline int GdiFlush() { return 1; }
extern "C" int web_text(const char* text);
inline BOOL MessageBeep(UINT) { return TRUE; }
#ifndef MB_ICONWARNING
#define MB_ICONWARNING 0x30u
#endif
#ifndef MB_ICONERROR
#define MB_ICONERROR 0x10u
#endif
#ifndef MB_ICONQUESTION
#define MB_ICONQUESTION 0x20u
#endif
#ifndef MB_ICONINFORMATION
#define MB_ICONINFORMATION 0x40u
#endif
#define MB_ICONHAND MB_ICONERROR
#define MB_ICONEXCLAMATION MB_ICONWARNING
#define MB_ICONASTERISK MB_ICONINFORMATION
#ifndef MB_ICONMASK
#define MB_ICONMASK 0xF0u
#endif

namespace preview {
DWORD Variable(const char* name,char* value,DWORD size);
// "Name.dll" or "Name": not null while that plugin is loaded.
HMODULE Module(const char* name);
HMODULE Module(const wchar_t* name);
void* Function(HMODULE module,const char* name);
std::uint64_t FileSize(const char* name);
DWORD FileAttributes(const char* name);
// Draws the game at this size, stretched over the same canvas.
bool Resize(CRenderSystemBase& system,int width,int height);
// There are no system functions to hook. The scenes only use them to keep a PC's files and dialogs untouched.
template<class Detour,class Original> bool SystemHook(const RoHostApi*,const char*,const char*,Detour,Original&,const char*) { return true; }
}
#define GetEnvironmentVariableA preview::Variable
#define GetModuleHandleA preview::Module
#define GetModuleHandleW preview::Module
#define GetProcAddress preview::Function
#define GetFileAttributesA preview::FileAttributes
#ifndef INVALID_FILE_ATTRIBUTES
#define INVALID_FILE_ATTRIBUTES 0xffffffffu
#endif

#ifndef WM_LBUTTONDOWN
#define WM_LBUTTONDOWN 0x0201
#endif
#ifndef WM_LBUTTONUP
#define WM_LBUTTONUP 0x0202
#endif
#ifndef WM_KEYUP
#define WM_KEYUP 0x0101
#endif
#ifndef WM_MOUSEMOVE
#define WM_MOUSEMOVE 0x0200
#endif
#ifndef WM_RBUTTONDOWN
#define WM_RBUTTONDOWN 0x0204
#endif
#ifndef WM_RBUTTONUP
#define WM_RBUTTONUP 0x0205
#endif
#ifndef WM_CAPTURECHANGED
#define WM_CAPTURECHANGED 0x0215
#endif
#ifndef WM_MOUSELEAVE
#define WM_MOUSELEAVE 0x02A3
#endif
#ifndef IDOK
#define IDOK 1
#endif
