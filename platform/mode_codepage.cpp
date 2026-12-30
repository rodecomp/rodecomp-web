#include <atlconv.h>
#include <path_encoding.h>
#include "Network/TextEncoding.h"
#include <algorithm>
#include <iterator>
#include <stdexcept>
#include <string_view>

namespace {
constexpr wchar_t replacement=0xfffd;
// Windows maps the five unassigned bytes to the matching control characters.
constexpr char16_t latin[]={
    0x20ac,0x81,0x201a,0x192,0x201e,0x2026,0x2020,0x2021,0x2c6,0x2030,0x160,0x2039,0x152,0x8d,0x17d,0x8f,
    0x90,0x2018,0x2019,0x201c,0x201d,0x2022,0x2013,0x2014,0x2dc,0x2122,0x161,0x203a,0x153,0x9d,0x17e,0x178};

UINT resolve(UINT page) {
    if (page==CP_ACP || page==CP_THREAD_ACP) page=g_textCodePage;
    if (page!=949 && page!=1252 && page!=CP_UTF8) throw std::invalid_argument("Unsupported text code page");
    return page;
}
// Decode one character and advance past it. Malformed input consumes one byte.
wchar_t take(UINT page,std::string_view& text) {
    const auto first=static_cast<unsigned char>(text[0]);
    if (first<0x80 || page==1252) {
        text.remove_prefix(1);
        return first>=0x80 && first<0xa0 ? latin[first-0x80] : first;
    }
    size_t size=2;
    if (page==CP_UTF8) size=first<0xe0 ? 2 : first<0xf0 ? 3 : 4;
    if (size<=text.size()) {
        std::optional<std::string> converted;
        if (page==949) converted=platform::cp949_to_utf8(text.substr(0,size));
        const auto wide=page!=949 ? platform::utf8_to_utf16(text.substr(0,size)) :
            converted ? platform::utf8_to_utf16(*converted) : std::nullopt;
        // A CP949 pair or a UTF-8 sequence is exactly one code point.
        if (wide && (wide->size()==1 || (wide->size()==2 && (*wide)[0]>=0xd800 && (*wide)[0]<0xdc00))) {
            text.remove_prefix(size);
            return wide->size()==1 ? (*wide)[0] : 0x10000+(((*wide)[0]-0xd800)<<10)+((*wide)[1]-0xdc00);
        }
    }
    text.remove_prefix(1);
    return replacement;
}
void append(UINT page,std::string& out,wchar_t character) {
    const auto c=static_cast<char32_t>(character);
    if (c<0x80) { out+=static_cast<char>(c); return; }
    if (page==1252) {
        const auto* mapped=std::find(std::begin(latin),std::end(latin),c);
        out+=mapped!=std::end(latin) ? static_cast<char>(0x80+(mapped-latin)) : c>=0xa0 && c<0x100 ? static_cast<char>(c) : '?';
        return;
    }
    std::u16string wide;
    if (c<0x10000) wide+=static_cast<char16_t>(c);
    else if (c<0x110000) {
        wide+=static_cast<char16_t>(0xd800+((c-0x10000)>>10));
        wide+=static_cast<char16_t>(0xdc00+((c-0x10000)&1023));
    }
    auto bytes=wide.empty() ? std::nullopt : platform::utf16_to_utf8(wide);
    if (bytes && page==949) bytes=platform::utf8_to_cp949(*bytes);
    out+=bytes ? *bytes : page==CP_UTF8 ? "\xef\xbf\xbd" : "?";
}
template<class Char>
int finish(const std::basic_string<Char>& value,Char* out,int capacity) {
    const int size=static_cast<int>(value.size());
    if (!capacity) return size;
    if (!out) return 0;
    // Like Windows, fill the buffer even when reporting that the text did not fit.
    std::copy_n(value.begin(),std::min(size,capacity),out);
    return size<=capacity ? size : 0;
}
}

BOOL IsDBCSLeadByte(BYTE value) { return resolve(CP_ACP)==949 && value>=0x81 && value<=0xfe; }

// A size of -1 includes the terminator, in both the input and the result.
int MultiByteToWideChar(UINT page,DWORD flags,const char* text,int size,wchar_t* out,int capacity) {
    if (!text || !size || size<-1 || capacity<0) return 0;
    page=resolve(page);
    std::string_view input(text,size==-1 ? std::strlen(text)+1 : size);
    std::wstring result;
    result.reserve(input.size());
    while (!input.empty()) {
        const auto before=input.size();
        result+=take(page,input);
        // A real replacement character takes three bytes.
        if ((flags&MB_ERR_INVALID_CHARS) && result.back()==replacement && before-input.size()==1) return 0;
    }
    return finish(result,out,capacity);
}
int WideCharToMultiByte(UINT page,DWORD,const wchar_t* text,int size,char* out,int capacity,const char*,BOOL*) {
    if (!text || !size || size<-1 || capacity<0) return 0;
    page=resolve(page);
    std::string result;
    for (const wchar_t c:std::wstring_view(text,size==-1 ? std::wcslen(text)+1 : size)) append(page,result,c);
    return finish(result,out,capacity);
}
