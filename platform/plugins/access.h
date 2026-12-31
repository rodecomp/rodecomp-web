// Included before every plugin source, like the desktop SDK's RoPluginAccess.h: library headers
// first, untouched, then every member of the game's and the plugin's classes public.
#pragma once
#include <algorithm>
#include <any>
#include <array>
#include <atomic>
#include <bit>
#include <chrono>
#include <cmath>
#include <deque>
#include <format>
#include <forward_list>
#include <fstream>
#include <functional>
#include <iterator>
#include <list>
#include <map>
#include <memory>
#include <mutex>
#include <optional>
#include <random>
#include <regex>
#include <set>
#include <span>
#include <sstream>
#include <string>
#include <string_view>
#include <tuple>
#include <unordered_map>
#include <unordered_set>
#include <vector>
#include <windows.h>
#include <timeapi.h>
#include <fmt/format.h>
#include <fmt/xchar.h>
#include <jsoncons/json.hpp>
#include <strings.h>
#include "mode_startup.h"
#include "mode_files.h"
#include "mode_images.h"
inline int _wfopen_s(std::FILE** file,const wchar_t* path,const wchar_t* mode) { return (*file=_wfopen(path,mode)) ? 0 : ENOENT; }
inline int _strnicmp(const char* left,const char* right,size_t count) { return strncasecmp(left,right,count); }
template<size_t N,class... Args> int swprintf_s(wchar_t (&out)[N],const wchar_t* format,Args... args) { return swprintf(out,N,format,args...); }
template<class... Args> int swprintf_s(wchar_t* out,size_t capacity,const wchar_t* format,Args... args) { return swprintf(out,capacity,format,args...); }
template<class... Args> int _snwprintf_s(wchar_t* out,size_t capacity,size_t,const wchar_t* format,Args... args) { return swprintf(out,capacity,format,args...); }
// Windows calls that only plugins make.
constexpr DWORD STILL_ACTIVE=259;
constexpr int HANGUL_CHARSET=129;
inline BOOL QueryPerformanceCounter(LARGE_INTEGER* output) {
    output->QuadPart=static_cast<LONGLONG>(emscripten_get_now()*1000); // In QueryPerformanceFrequency's microseconds.
    return TRUE;
}
using ULONGLONG=std::uint64_t;
inline ULONGLONG GetTickCount64() { return static_cast<ULONGLONG>(emscripten_get_now()); }
// Plugins find each other by the names of their DLLs, "Name.dll", while the other one is on (host.cpp). The renderer
// answers for the frame rate (GetProcAddress in mode_guards.cpp). There are no other modules, and no environment.
HMODULE webPluginModule(const char* name);
INT (*webPluginFunction(HMODULE module,const char* name))();
inline HMODULE GetModuleHandleA(const char* name) { return !name ? nullptr : !std::strcmp(name,"RendererCore.dll") ? LoadLibraryA(name) : webPluginModule(name); }
inline HMODULE GetModuleHandleW(const wchar_t* name) { return name ? GetModuleHandleA(ATL::CW2AEX<>(name,CP_UTF8)) : nullptr; }
#define GetProcAddress webPluginFunction
// A plugin's settings file, beside its DLL: host.cpp writes it from the page's choices, and changes last until the page closes.
constexpr DWORD GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS=4, GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT=2, MOVEFILE_REPLACE_EXISTING=1;
BOOL GetModuleHandleExW(DWORD flags,const wchar_t* address,HMODULE* module);
DWORD GetModuleFileNameW(HMODULE module,wchar_t* path,DWORD capacity);
BOOL MoveFileExW(const wchar_t* from,const wchar_t* to,DWORD flags);
BOOL DeleteFileW(const wchar_t* path);
// Files inside a plugin's DLL, which the page loads with it.
struct IMAGE_DOS_HEADER { int unused; };
using HRSRC=void*;
using HGLOBAL=void*;
#define MAKEINTRESOURCEW(id) (reinterpret_cast<const wchar_t*>(static_cast<std::uintptr_t>(id)))
HRSRC FindResourceW(HMODULE module,const wchar_t* id,const wchar_t* type);
DWORD SizeofResource(HMODULE module,HRSRC resource);
inline HGLOBAL LoadResource(HMODULE,HRSRC resource) { return resource; }
void* LockResource(HGLOBAL resource);
#ifndef _countof
#define _countof(array) std::size(array)
#endif
// Maps load their models before they are shown here, so there is no loading thread to wait for (mode_startup.h).
constexpr DWORD WAIT_OBJECT_0=0;
inline int localtime_s(std::tm* output,const std::time_t* time) { return localtime_r(time,output) ? 0 : EINVAL; }
inline int fopen_s(std::FILE** file,const char* path,const char* mode) { return (*file=web::openFile(path,mode)) ? 0 : ENOENT; }
struct FILETIME { DWORD dwLowDateTime,dwHighDateTime; };
inline void GetSystemTimeAsFileTime(FILETIME* output) { // In 100 ns since 1601.
    using namespace std::chrono;
    const auto ticks=static_cast<std::uint64_t>(duration_cast<microseconds>(system_clock::now().time_since_epoch()).count())*10+116444736000000000u;
    *output={static_cast<DWORD>(ticks),static_cast<DWORD>(ticks>>32)};
}
inline DWORD GetEnvironmentVariableW(const wchar_t*,wchar_t*,DWORD) { return 0; }
template<size_t N> int _strlwr_s(char (&text)[N]) { for (char& c:text) { if (!c) return 0; if (c>='A' && c<='Z') c+=32; } return EINVAL; }
inline DWORD GetEnvironmentVariableA(const char*,char*,DWORD) { return 0; }
// The native form follows each text buffer with its size, which the plugins' formats already limit.
template<class... Args> int sscanf_s(const char* text,const char* format,Args... args) {
    const auto pointer=[](auto value) {
        if constexpr (std::is_pointer_v<decltype(value)>) return std::tuple(value);
        else return std::tuple<>();
    };
    return std::apply([&](auto... kept) { return std::sscanf(text,format,kept...); },std::tuple_cat(pointer(args)...));
}
// The client's text is CP949, where the second byte of a character can look like a letter.
inline const char* StrStrIA(const char* text,const char* pattern) {
    if (!text || !pattern || !*pattern) return nullptr;
    const size_t count=std::strlen(pattern);
    for (;*text;text+=static_cast<unsigned char>(*text)>0x80 && text[1] ? 2 : 1)
        if (!strncasecmp(text,pattern,count)) return text;
    return nullptr;
}
#define private public
#define protected public
