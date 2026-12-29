#pragma once
#include <algorithm>
#include <cstddef>
#include <cstdio>
#include <cstring>
#include <string_view>

namespace web {
template<std::size_t N>
void copyText(char (&out)[N],const char* text) {
    // Fixed-size file records may have no terminator, so never read past the capacity.
    const auto length=strnlen(text,N-1);
    std::memmove(out,text,length);
    out[length]=0;
}
// For buffers whose size only the caller knows. The ranges may overlap.
inline void copyText(char* out,std::size_t capacity,const char* text) {
    const auto length=strnlen(text,capacity-1);
    std::memmove(out,text,length);
    out[length]=0;
}
template<std::size_t N>
void appendText(char (&out)[N],const char* text) {
    const auto used=std::strlen(out);
    const auto length=std::min(std::strlen(text),N-1-used);
    std::memcpy(out+used,text,length);
    out[used+length]=0;
}
// Localized formats have no length limit; keep the part that fits.
template<std::size_t N,class... Args>
int formatText(char (&out)[N],const char* format,Args... args) {
    const int length=std::snprintf(out,N,format,args...);
    if (length<0) {out[0]=0;return 0;}
    return std::min(length,static_cast<int>(N-1));
}
// Resource paths have no drive; keep the trailing separator like the CRT.
template<std::size_t N>
void copyDirectory(char (&out)[N],std::string_view path) {
    const auto end=path.find_last_of("\\/");
    const auto length=end==path.npos ? 0 : std::min(end+1,N-1);
    std::memcpy(out,path.data(),length);
    out[length]=0;
}
// Append within a shared caption buffer, always leaving room for the terminator.
inline void appendSegment(char*& cursor,int& remaining,const char* text) {
    if (remaining<=0) return;
    const auto length=std::min(std::strlen(text),static_cast<std::size_t>(remaining-1));
    std::memcpy(cursor,text,length);
    cursor[length]=0;
    cursor+=length;
    remaining-=static_cast<int>(length);
}
// Display columns of a CP949 name. Malformed bytes have no width, as in the CRT.
inline int nameWidth(std::string_view name) {
    int width=0;
    for (std::size_t i=0;i<name.size();++i) {
        const auto lead=static_cast<unsigned char>(name[i]);
        if (lead>=0x81 && lead<=0xfe) {
            if (++i==name.size()) break;
            const auto trail=static_cast<unsigned char>(name[i]);
            if ((trail>='A' && trail<='Z') || (trail>='a' && trail<='z') || (trail>=0x81 && trail<=0xfe)) width+=2;
        } else if (lead>=0x20 && lead<0x7f) ++width;
    }
    return width;
}
// A book may begin with its %RRGGBB background color.
inline bool bookColor(std::string_view text) {
    return text.size()>=7 && text[0]=='%' &&
        text.substr(1,6).find_first_not_of("0123456789abcdefABCDEF")==std::string_view::npos;
}
}
