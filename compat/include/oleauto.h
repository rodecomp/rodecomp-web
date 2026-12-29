#pragma once
#include <windows.h>
#include <algorithm>

using BSTR=wchar_t*;
inline BSTR SysAllocStringLen(const wchar_t* text,UINT length) {
    auto* value=new wchar_t[length+1]{};
    if (text) std::copy_n(text,length,value);
    return value;
}
inline void SysFreeString(BSTR value) { delete[] value; }
