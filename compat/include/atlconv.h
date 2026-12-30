#pragma once
#include <windows.h>
#include <cstring>
#include <string>

// Wide text is wchar_t, which holds one whole code point per unit in Emscripten.
constexpr UINT CP_ACP=0, CP_THREAD_ACP=3, CP_UTF8=65001;
// Malformed text then has no result, instead of replacement characters.
constexpr DWORD MB_ERR_INVALID_CHARS=8;
int MultiByteToWideChar(UINT page,DWORD flags,const char* text,int size,wchar_t* out,int capacity);
int WideCharToMultiByte(UINT page,DWORD flags,const wchar_t* text,int size,char* out,int capacity,
                        const char* fallback,BOOL* usedFallback);
inline int lstrlenA(const char* text) { return text ? static_cast<int>(std::strlen(text)) : 0; }

namespace ATL {
template<int Size=128>
class CA2WEX {
    std::wstring value;
public:
    CA2WEX(const char* text,UINT page) {
        const int size=MultiByteToWideChar(page,0,text,-1,nullptr,0);
        value.resize(size);
        MultiByteToWideChar(page,0,text,-1,value.data(),size);
    }
    operator const wchar_t*() const { return value.c_str(); }
};
template<int Size=128>
class CW2AEX {
    std::string value;
public:
    CW2AEX(const wchar_t* text,UINT page) {
        const int size=WideCharToMultiByte(page,0,text,-1,nullptr,0,nullptr,nullptr);
        value.resize(size);
        WideCharToMultiByte(page,0,text,-1,value.data(),size,nullptr,nullptr);
    }
    operator const char*() const { return value.c_str(); }
};
}
