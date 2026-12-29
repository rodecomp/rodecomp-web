#pragma once
#if !defined(__EMSCRIPTEN__) || !defined(__wasm32__)
#error Browser compatibility headers require Emscripten wasm32
#endif
#include <cstdint>
#include <cstddef>
#include <mutex>

#define CALLBACK
#define WINAPI
#ifndef __forceinline
#define __forceinline inline __attribute__((always_inline))
#endif
using __time32_t = std::int32_t;
using HWND = void*;
using HINSTANCE = void*;

using BYTE = std::uint8_t;
using WORD = std::uint16_t;
using DWORD = std::uint32_t;
using COLORREF = DWORD;
struct GUID {
    DWORD Data1;
    WORD Data2, Data3;
    BYTE Data4[8];
};
struct CANDIDATELIST {
    DWORD dwSize, dwStyle, dwCount, dwSelection, dwPageStart, dwPageSize;
    DWORD dwOffset[1];
};
inline constexpr int MAX_PATH = 260;
using LONG = std::int32_t;
using ULONG = std::uint32_t;
using UINT = std::uint32_t;
using INT = std::int32_t;
using BOOL = std::int32_t;
using WCHAR = char16_t;
using LPCWSTR = const WCHAR*;
using LPWSTR = WCHAR*;
using LPCSTR = const char*;
using LPSTR = char*;
using LPVOID = void*;
using HANDLE = void*;
using LPARAM = std::intptr_t;
using WPARAM = std::uintptr_t;
using LRESULT = std::intptr_t;
struct tagPOINT { LONG x, y; };
using POINT = tagPOINT;
struct POINTS { std::int16_t x, y; };
struct tagRECT { LONG left, top, right, bottom; };
using RECT = tagRECT;

inline void* SecureZeroMemory(void* target, std::size_t count) {
    auto* bytes=static_cast<volatile BYTE*>(target);
    for (std::size_t i=0;i<count;++i) bytes[i]=0;
    return target;
}

// Native users explicitly initialize and destroy each section. Its address
// never crosses a wire or a JS boundary; do not assume Windows layout.
struct CRITICAL_SECTION { std::recursive_mutex* mutex; };
inline void InitializeCriticalSection(CRITICAL_SECTION* section) { section->mutex=new std::recursive_mutex; }
inline void DeleteCriticalSection(CRITICAL_SECTION* section) { delete section->mutex; section->mutex=nullptr; }
inline void EnterCriticalSection(CRITICAL_SECTION* section) { section->mutex->lock(); }
inline BOOL TryEnterCriticalSection(CRITICAL_SECTION* section) { return section->mutex->try_lock(); }
inline void LeaveCriticalSection(CRITICAL_SECTION* section) { section->mutex->unlock(); }
inline constexpr BOOL TRUE = 1;
inline constexpr BOOL FALSE = 0;

// Narrow C-locale key normalization, leaving high bytes untouched.
inline char* _strlwr(char* text) {
    for (char* p=text; *p; ++p) {
        if (*p>='A' && *p<='Z') *p=static_cast<char>(*p+('a'-'A'));
    }
    return text;
}
DWORD GetTickCount();
