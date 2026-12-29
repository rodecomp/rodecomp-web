#include "UI/Navigation/NavigationLink.h"
#include <cstring>
#include <limits>
#include <new>
#include <string_view>
#include "Contents/Tables/TipBoxTitles.h"
#include "Navigation.inc"

namespace {
int decodeNumber(std::string_view value) {
    constexpr std::string_view digits="0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ";
    if (value.empty()) return -1;
    int result=0;
    for (char c:value) {
        const auto digit=digits.find(c);
        if (digit==digits.npos || result>(std::numeric_limits<int>::max()-int(digit))/62) return -1;
        result=result*62+int(digit);
    }
    return result;
}
}

int NavigationLinkParser::DecodeNavigationNumber(std::string value) {return decodeNumber(value);}

int NavigationLinkParser::ItemLinkMessageId(const std::string& text) {
    constexpr std::string_view delimiters="!#$%&'()*+,-/";
    // ExtractInnerItemLink removes the markup. Six item metadata bytes
    // precede the base-62 identifier in the remaining payload.
    constexpr std::size_t start=6;
    if (text.size()<=start) return -1;
    const auto end=text.find_first_of(delimiters,start);
    if (end==text.npos) return -1;
    return decodeNumber(std::string_view(text).substr(start,end-start));
}

bool NavigationLinkParser::ParseNavigationLink(std::string value,std::string& name,int& x,int& y) {
    const auto begin=value.find(g_parserNaviLinkTag);
    if (begin==value.npos) return false;
    const auto start=begin+g_parserNaviLinkTag.size();
    const auto end=value.find(g_parserNaviLinkCloseTag,start);
    if (end==value.npos || end-start<=4) return false;
    const auto coords=std::string_view(value).substr(end-4,4);
    const int first=decodeNumber(coords.substr(0,2)), second=decodeNumber(coords.substr(2));
    if (first<0 || second<0) return false;
    name.assign(value,start,end-start-4);
    x=first;
    y=second;
    return true;
}

std::string NavigationLinkParser::FormatNavigationLink(std::string value,bool brackets) {
    std::string name;
    int x,y;
    if (!ParseNavigationLink(value,name,x,y)) return value;
    if (x<=999 || y<=999) name+=' '+std::to_string(x)+','+std::to_string(y);
    return brackets ? '<'+name+'>' : name;
}
