#pragma once
#include <windows.h>
#include <cstdint>
#include <charconv>
#include <list>
#include <ctime>
#include <limits>
#include <algorithm>
#include <cerrno>
#include <cstdarg>
#include <cstdio>
#include <cstring>
#include <type_traits>
#include <chrono>
#include "mode_crt.h"
struct SYSTEMTIME { WORD wYear,wMonth,wDayOfWeek,wDay,wHour,wMinute,wSecond,wMilliseconds; };
inline void systemTime(SYSTEMTIME* output,std::tm* (*convert)(const std::time_t*,std::tm*)) {
    using namespace std::chrono;
    const auto now=system_clock::now();
    const auto whole=floor<seconds>(now);
    const auto raw=system_clock::to_time_t(whole);
    std::tm value{};
    if (!convert(&raw,&value)) throw std::runtime_error("System time unavailable");
    *output={WORD(value.tm_year+1900),WORD(value.tm_mon+1),WORD(value.tm_wday),WORD(value.tm_mday),
             WORD(value.tm_hour),WORD(value.tm_min),WORD(value.tm_sec),
             WORD(duration_cast<milliseconds>(now-whole).count())};
}
inline void GetLocalTime(SYSTEMTIME* output) { systemTime(output,localtime_r); }
inline void GetSystemTime(SYSTEMTIME* output) { systemTime(output,gmtime_r); }
struct TIME_ZONE_INFORMATION { LONG Bias; };
constexpr DWORD TIME_ZONE_ID_UNKNOWN=0, TIME_ZONE_ID_INVALID=0xffffffff;
// The native bias is the standard offset, even while daylight saving time applies.
inline DWORD GetTimeZoneInformation(TIME_ZONE_INFORMATION* output) {
    const auto now=std::time(nullptr);
    std::tm local{};
    if (!localtime_r(&now,&local)) return TIME_ZONE_ID_INVALID;
    long offset=std::numeric_limits<long>::max();
    for (int month:{0,6}) {
        std::tm sample{};
        sample.tm_year=local.tm_year; sample.tm_mon=month; sample.tm_mday=1; sample.tm_isdst=-1;
        const auto time=std::mktime(&sample);
        if (!localtime_r(&time,&sample)) return TIME_ZONE_ID_INVALID;
        offset=std::min(offset,sample.tm_gmtoff);
    }
    output->Bias=static_cast<LONG>(-offset/60);
    return TIME_ZONE_ID_UNKNOWN;
}
struct tagSIZE { LONG cx,cy; };
using SIZE = tagSIZE;
inline BOOL PtInRect(const RECT* rect,POINT point) {
    return point.x>=rect->left && point.x<rect->right && point.y>=rect->top && point.y<rect->bottom;
}
inline BOOL SetRect(RECT* rect,int left,int top,int right,int bottom) {
    *rect={left,top,right,bottom};
    return TRUE;
}
#define INVALID_HANDLE_VALUE reinterpret_cast<HANDLE>(-1)
constexpr unsigned MB_OK=0;
// Rounds half away from zero, and returns -1 for a zero divisor.
inline int MulDiv(int number,int numerator,int denominator) {
    if (!denominator) return -1;
    std::int64_t product=std::int64_t{number}*numerator, divisor=denominator;
    if (divisor<0) {product=-product;divisor=-divisor;}
    const auto result=(product+(product<0 ? -divisor/2 : divisor/2))/divisor;
    return result<INT32_MIN || result>INT32_MAX ? -1 : static_cast<int>(result);
}
// A page cannot change its process priority. The choice is still saved.
constexpr DWORD NORMAL_PRIORITY_CLASS=0x20, IDLE_PRIORITY_CLASS=0x40, HIGH_PRIORITY_CLASS=0x80;
inline HANDLE GetCurrentProcess() { return INVALID_HANDLE_VALUE; }
inline BOOL SetPriorityClass(HANDLE,DWORD) { return FALSE; }
constexpr int TA_LEFT=0, TA_RIGHT=2, TA_CENTER=6, TA_TOP=0, TA_BOTTOM=8;
constexpr int TRANSPARENT=1, OPAQUE=2;
inline void OutputDebugStringA(const char* text) { std::fputs(text,stderr); }
constexpr auto _TRUNCATE=std::numeric_limits<size_t>::max();
inline std::tm* _localtime32(const __time32_t* timestamp) {
    const std::time_t value=*timestamp;
    return std::localtime(&value);
}
template<size_t N,size_t M>
int strncpy_s(char (&out)[N],size_t capacity,const char (&source)[M],size_t requested) {
    if (!capacity || capacity>N) return EINVAL;
    const size_t count=std::min(requested,M);
    const auto length=static_cast<size_t>(std::find(source,source+count,'\0')-source);
    if (length>=capacity && requested!=_TRUNCATE) {out[0]='\0';return ERANGE;}
    const size_t copied=std::min(length,capacity-1);
    std::memcpy(out,source,copied);
    out[copied]='\0';
    return copied==length ? 0 : 80;
}
// ASCII case folding only: callers compare file extensions and Latin titles.
inline int _stricmp(const char* left,const char* right) {
    const auto fold=[](unsigned char c) { return c>='A' && c<='Z' ? c+32 : c; };
    for (;; ++left,++right) {
        const int difference=fold(*left)-fold(*right);
        if (difference || !*left) return difference;
    }
}
inline int lstrcmpiA(const char* left,const char* right) { return _stricmp(left,right); }
#define __assume(condition) __builtin_assume(condition)
constexpr DWORD FILE_BEGIN=0, FILE_CURRENT=1, FILE_END=2;
constexpr int STRUNCATE=80;
// Fixed-size sources may be unterminated, so array pairs keep the overload above.
template<class Out,class In>
    requires (!(std::is_array_v<std::remove_reference_t<Out>> && std::is_array_v<std::remove_reference_t<In>>))
int strncpy_s(Out&& destination,size_t capacity,In&& text,size_t requested) {
    char* out=destination;
    const char* source=text;
    if (!out || !capacity) return EINVAL;
    if (!source) {out[0]='\0';return EINVAL;}
    const size_t length=strnlen(source,std::min(requested,capacity));
    if (length==capacity && requested!=_TRUNCATE) {out[0]='\0';return ERANGE;}
    const size_t copied=std::min(length,capacity-1);
    std::memcpy(out,source,copied);
    out[copied]='\0';
    return copied==length ? 0 : STRUNCATE;
}
// Unlike the CRT, a truncated result is always terminated.
inline int _vsnprintf(char* out,size_t capacity,const char* format,va_list arguments) {
    const int written=std::vsnprintf(out,capacity,format,arguments);
    return written<0 || static_cast<size_t>(written)>=capacity ? -1 : written;
}
inline int _vsnprintf_s(char* out,size_t capacity,size_t count,const char* format,va_list arguments) {
    if (!capacity) return -1;
    return _vsnprintf(out,count<capacity ? count+1 : capacity,format,arguments);
}
using __int64 = std::int64_t;
using HMODULE = HINSTANCE;
using HDC = HANDLE;
using HBITMAP = HANDLE;
using HGDIOBJ = HANDLE;
constexpr BYTE GetRValue(COLORREF color) { return static_cast<BYTE>(color); }
constexpr BYTE GetGValue(COLORREF color) { return static_cast<BYTE>(color>>8); }
constexpr BYTE GetBValue(COLORREF color) { return static_cast<BYTE>(color>>16); }
constexpr COLORREF RGB(BYTE r,BYTE g,BYTE b) { return r | (g<<8) | (b<<16); }
using HRESULT = LONG;
using LSTATUS = LONG;
extern HMODULE LoadLibraryA(LPCSTR);
extern DWORD GetLastError();
extern BOOL FreeLibrary(HMODULE);
extern INT (*GetProcAddress(HMODULE, LPCSTR))();
constexpr DWORD ERROR_PROC_NOT_FOUND = 127;
constexpr HRESULT E_ILLEGAL_METHOD_CALL = static_cast<HRESULT>(0x8000000E);
constexpr DWORD GENERIC_READ=0x80000000, FILE_SHARE_READ=1, OPEN_EXISTING=3, FILE_ATTRIBUTE_NORMAL=128;
union LARGE_INTEGER { struct { DWORD LowPart; LONG HighPart; }; std::int64_t QuadPart; };
extern HANDLE CreateFileA(const char*,DWORD,DWORD,void*,DWORD,DWORD,HANDLE);
extern BOOL GetFileSizeEx(HANDLE,LARGE_INTEGER*);
extern int MessageBoxA(HWND,const char*,const char*,unsigned);

template<size_t N>
char* _itoa(int value,char (&buffer)[N],int radix) {
    if (radix!=10) throw std::invalid_argument("Expected decimal item identifier");
    const auto result=std::to_chars(buffer,buffer+N-1,value);
    if (result.ec!=std::errc{}) throw std::length_error("Item identifier too long");
    *result.ptr='\0';
    return buffer;
}
