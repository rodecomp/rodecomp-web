#pragma once
#include <cstring>
#include <optional>
#include <string>
#include <windows.h>

extern UINT g_textCodePage;

namespace web {
// Whether a byte starts a character of two bytes.
constexpr bool leadByte(unsigned page,unsigned char c) {
    if (page==932) return (c>=0x81 && c<=0x9f) || (c>=0xe0 && c<=0xfc);
    return (page==936 || page==949 || page==950) && c>=0x81 && c<=0xfe;
}
// UTF-8 text in a code page, or nothing when the page lacks one of its characters.
std::optional<std::string> encodeText(unsigned page,const char* text);
}

template<typename Char>
inline Char* CharNextExA(unsigned page,Char* text,unsigned) {
    const auto c=static_cast<unsigned char>(*text);
    if (!c) return text;
    if (page!=65001) return text+(web::leadByte(page,c) && text[1] ? 2 : 1);
    const unsigned size=c<0xc2 ? 1 : c<0xe0 ? 2 : c<0xf0 ? 3 : c<0xf5 ? 4 : 1;
    for (unsigned i=1;i<size;++i) if ((text[i]&0xc0)!=0x80) return text+1;
    return text+size;
}

inline const char* CharPrevExA(unsigned page,const char* start,const char* cursor,unsigned flags) {
    auto* previous=start;
    for (auto* p=start;p<cursor && *p;p=CharNextExA(page,p,flags)) previous=p;
    return previous;
}

// A trail byte may equal an ASCII letter; it cannot start a match.
inline const unsigned char* _mbsstr(const unsigned char* text,const unsigned char* needle) {
    const auto length=std::strlen(reinterpret_cast<const char*>(needle));
    if (!length) return text;
    for (auto p=text; *p; ++p) {
        if (std::strncmp(reinterpret_cast<const char*>(p),reinterpret_cast<const char*>(needle),length)==0) return p;
        if (web::leadByte(g_textCodePage,*p)) {
            if (!p[1]) break;
            ++p;
        }
    }
    return nullptr;
}
