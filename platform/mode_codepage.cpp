#include <atlconv.h>
#include <path_encoding.h>
#include "Network/TextEncoding.h"
#include "mode_multibyte.h"
#include <emscripten.h>
#include <algorithm>
#include <iterator>
#include <map>
#include <stdexcept>
#include <string_view>
#include <unordered_map>
#include <vector>

// The browser knows every code page of Windows. Fills in the UTF-16 unit of each byte, or of each pair of bytes at
// first*256+second. Zero: no such character.
EM_JS(int,readCodePage,(unsigned page,unsigned short* out),{
    const name=({874:'windows-874',932:'shift_jis',936:'gbk',950:'big5'})[page] ?? (page>=1250 && page<=1258 ? 'windows-'+page : '');
    if (!name) return 0;
    const decoder=new TextDecoder(name);
    const put=(at,bytes) => { const text=decoder.decode(new Uint8Array(bytes)); HEAPU16[(out>>1)+at]=text.length===1 && text!=='\ufffd' ? text.charCodeAt(0) : 0; };
    for (let first=128;first<256;++first) {
        put(first,[first]);
        if (page<1000 && page!==874) for (let second=64;second<255;++second) put(first*256+second,[first,second]);
    }
    return 1;
});

namespace {
constexpr wchar_t replacement=0xfffd;
// The Western page from 0x80 to 0x9f. Some versions of Node read these bytes as Latin-1.
constexpr unsigned short latin[]={
    0x20ac,0x81,0x201a,0x192,0x201e,0x2026,0x2020,0x2021,0x2c6,0x2030,0x160,0x2039,0x152,0x8d,0x17d,0x8f,
    0x90,0x2018,0x2019,0x201c,0x201d,0x2022,0x2013,0x2014,0x2dc,0x2122,0x161,0x203a,0x153,0x9d,0x17e,0x178};
struct CodePage {
    std::vector<unsigned short> characters; // By byte or pair of bytes.
    std::unordered_map<unsigned,unsigned short> bytes;
};
// Every page but Korean and UTF-8, which have their own conversions.
const CodePage& table(UINT page) {
    static std::map<UINT,CodePage> pages;
    const auto [found,added]=pages.try_emplace(page);
    auto& result=found->second;
    if (!added) return result;
    result.characters.resize(65536);
    if (!readCodePage(page,result.characters.data())) {
        pages.erase(found);
        throw std::invalid_argument("Unsupported text code page");
    }
    if (page==1252) std::copy(std::begin(latin),std::end(latin),result.characters.begin()+128);
    for (unsigned i=128;i<65536;++i) if (const auto c=result.characters[i]) result.bytes.try_emplace(c,static_cast<unsigned short>(i));
    return result;
}
// The game leaves the page of Western services to the system.
UINT resolve(UINT page) {
    if (page==CP_ACP || page==CP_THREAD_ACP) page=g_textCodePage ? g_textCodePage : 1252;
    if (page!=949 && page!=CP_UTF8) table(page);
    return page;
}
// Decode one character and advance past it. Malformed input consumes one byte.
wchar_t take(UINT page,std::string_view& text) {
    const auto first=static_cast<unsigned char>(text[0]);
    if (first<0x80) {
        text.remove_prefix(1);
        return first;
    }
    if (page!=949 && page!=CP_UTF8) {
        const auto& characters=table(page).characters;
        const bool pair=web::leadByte(page,first) && text.size()>1;
        const auto found=characters[pair ? first*256+static_cast<unsigned char>(text[1]) : first];
        text.remove_prefix(pair && found ? 2 : 1);
        return found ? found : replacement;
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
// False when the page lacks the character, which becomes a question mark.
bool append(UINT page,std::string& out,wchar_t character) {
    const auto c=static_cast<char32_t>(character);
    if (c<0x80) { out+=static_cast<char>(c); return true; }
    if (page!=949 && page!=CP_UTF8) {
        const auto& bytes=table(page).bytes;
        const auto found=bytes.find(c);
        if (found==bytes.end()) { out+='?'; return false; }
        if (found->second>255) out+=static_cast<char>(found->second>>8);
        out+=static_cast<char>(found->second);
        return true;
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
    return bytes.has_value();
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

BOOL IsDBCSLeadByte(BYTE value) { return web::leadByte(g_textCodePage,value); }

std::optional<std::string> web::encodeText(unsigned page,const char* text) {
    page=resolve(page);
    std::string result;
    for (std::string_view input(text);!input.empty();) {
        const auto before=input.size();
        const auto c=take(CP_UTF8,input);
        if ((c==replacement && before-input.size()==1) || !append(page,result,c)) return std::nullopt;
    }
    return result;
}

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
