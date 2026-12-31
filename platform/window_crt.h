#pragma once
#include "mode_platform.h"
#include <array>

// A few native item captions format the previous caption into the same array.
// Format separately so that the source remains valid during the conversion.
template<size_t N,class... Args>
int sprintf_s(char (&out)[N],size_t capacity,const char* format,Args... args) {
    if (!capacity || capacity>N) return -1;
    std::array<char,N> temp;
    const int written=std::snprintf(temp.data(),capacity,format,args...);
    if (written<0 || static_cast<size_t>(written)>=capacity) {out[0]=0;return -1;}
    std::memcpy(out,temp.data(),written+1);
    return written;
}
template<size_t N,class... Args>
int sprintf_s(char (&out)[N],const char* format,Args... args) {
    return sprintf_s(out,N,format,args...);
}
template<size_t N,class... Args>
int _snprintf_s(char (&out)[N],size_t capacity,size_t count,const char* format,Args... args) {
    if (!capacity || capacity>N) return -1;
    const size_t limit=std::min(capacity-1,count);
    const int written=std::snprintf(out,limit+1,format,args...);
    if (written<0 || static_cast<size_t>(written)>limit) {
        if (count>=capacity && count!=_TRUNCATE) out[0]=0;
        return -1;
    }
    return written;
}
template<size_t N,class... Args>
int _snprintf_s(char (&out)[N],size_t count,const char* format,Args... args) {
    return _snprintf_s(out,N,count,format,args...);
}
// Unlike the CRT, always leave room for the terminator.
template<size_t N,class... Args>
int _snprintf(char (&out)[N],size_t count,const char* format,Args... args) {
    return _snprintf_s(out,N,std::min(count,N-1),format,args...);
}
// Follows the client's text code page; see mode_codepage.cpp.
BOOL IsDBCSLeadByte(BYTE value);
template<size_t N>
char* _i64toa(std::int64_t value,char (&out)[N],int radix) {
    if (radix!=10) throw std::invalid_argument("Expected decimal character statistic");
    const auto result=std::to_chars(out,out+N-1,value);
    if (result.ec!=std::errc{}) throw std::length_error("Character statistic too long");
    *result.ptr=0;
    return out;
}
inline std::int64_t _atoi64(const char* text) {return std::strtoll(text,nullptr,10);}
inline __time32_t windowTime(std::time_t value) {
    return value<0 || value>INT32_MAX ? -1 : static_cast<__time32_t>(value);
}
inline __time32_t _time32(__time32_t* out) {
    const auto value=windowTime(std::time(nullptr));
    if (out) *out=value;
    return value;
}
inline char* _ctime32(const __time32_t* value) {
    const std::time_t time=*value;
    return time<0 ? nullptr : std::ctime(&time);
}
inline __time32_t _mktime32(std::tm* calendar) {return windowTime(std::mktime(calendar));}
inline double _difftime32(__time32_t later,__time32_t earlier) {return std::difftime(later,earlier);}
inline int _localtime32_s(std::tm* out,const __time32_t* value) {
    const std::time_t time=*value;
    return time>=0 && localtime_r(&time,out) ? 0 : EINVAL;
}
inline int _gmtime32_s(std::tm* out,const __time32_t* value) {
    const std::time_t time=*value;
    return time>=0 && gmtime_r(&time,out) ? 0 : EINVAL;
}
inline int asctime_s(char* out,size_t capacity,const std::tm* calendar) {
    char text[64];
    const size_t length=std::strftime(text,sizeof(text),"%a %b %d %H:%M:%S %Y\n",calendar);
    if (!length || length>=capacity) return EINVAL;
    std::memcpy(out,text,length+1);
    return 0;
}
template<size_t N>
int _vsnprintf_s(char (&out)[N],size_t count,const char* format,va_list arguments) {
    return _vsnprintf_s(out,N,count,format,arguments);
}
template<size_t N>
char* _ltoa(unsigned long value,char (&out)[N],int radix) {
    const auto result=std::to_chars(out,out+N-1,value,radix);
    if (result.ec!=std::errc{}) throw std::length_error("Number too long");
    *result.ptr=0;
    return out;
}
constexpr int __min(int a,int b) {return a<b ? a : b;}
constexpr int __max(int a,int b) {return a>b ? a : b;}
