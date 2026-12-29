#pragma once
#include <windows.h>
#include <algorithm>
#include <cwchar>
#include <cwctype>

inline const wchar_t* StrStrIW(const wchar_t* text,const wchar_t* pattern) {
    // Unlike wcsstr, the native function never matches an empty pattern.
    if (!text || !pattern || !*pattern) return nullptr;
    const auto* end=text+std::wcslen(text);
    const auto* found=std::search(text,end,pattern,pattern+std::wcslen(pattern),
        [](wchar_t a,wchar_t b) { return std::towlower(a)==std::towlower(b); });
    return found==end ? nullptr : found;
}
