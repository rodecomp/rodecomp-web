#pragma once
#include <cstring>
#include <stdexcept>

template<typename Char>
inline Char* CharNextExA(unsigned page,Char* text,unsigned) {
    const auto c=static_cast<unsigned char>(*text);
    if (!c) return text;
    if (c<128 || page==1252) return text+1;
    if (page==949) return text+(c>=0x81 && c<=0xfe && text[1] ? 2 : 1);
    if (page!=65001) throw std::invalid_argument("Unsupported tooltip code page");
    const unsigned size=c<0xc2 ? 1 : c<0xe0 ? 2 : c<0xf0 ? 3 : c<0xf5 ? 4 : 1;
    for (unsigned i=1;i<size;++i) if ((text[i]&0xc0)!=0x80) return text+1;
    return text+size;
}

inline const char* CharPrevExA(unsigned page,const char* start,const char* cursor,unsigned flags) {
    auto* previous=start;
    for (auto* p=start;p<cursor && *p;p=CharNextExA(page,p,flags)) previous=p;
    return previous;
}

// A CP949 trail byte may equal an ASCII letter; it cannot start a match.
inline const unsigned char* _mbsstr(const unsigned char* text,const unsigned char* needle) {
    const auto length=std::strlen(reinterpret_cast<const char*>(needle));
    if (!length) return text;
    for (auto p=text; *p; ++p) {
        if (std::strncmp(reinterpret_cast<const char*>(p),reinterpret_cast<const char*>(needle),length)==0) return p;
        if (*p>=0x81 && *p<=0xfe) {
            if (!p[1]) break;
            ++p;
        }
    }
    return nullptr;
}
