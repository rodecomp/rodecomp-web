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
// Windows calls that only plugins make.
constexpr DWORD STILL_ACTIVE=259;
constexpr int HANGUL_CHARSET=129;
inline BOOL QueryPerformanceCounter(LARGE_INTEGER* output) {
    output->QuadPart=static_cast<LONGLONG>(emscripten_get_now()*1000); // In QueryPerformanceFrequency's microseconds.
    return TRUE;
}
// Every plugin is part of the client, so there is no other module to find, and no environment. Only the renderer
// answers, for the frame rate (GetProcAddress in mode_guards.cpp).
inline HMODULE GetModuleHandleA(const char* name) { return name && !std::strcmp(name,"RendererCore.dll") ? LoadLibraryA(name) : nullptr; }
inline HMODULE GetModuleHandleW(const wchar_t*) { return nullptr; }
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
