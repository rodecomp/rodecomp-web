#pragma once
#include <cstddef>
#include <string_view>

namespace web {
constexpr bool hexDigit(unsigned char c) {
    return (c>='0' && c<='9') || (c>='a' && c<='f') || (c>='A' && c<='F');
}
constexpr bool colorToken(std::string_view text) {
    if (text.size()<7 || text[0]!='^') return false;
    for (size_t i=1;i<=6;++i) if (!hexDigit(text[i])) return false;
    return true;
}
constexpr size_t charsetMarker(std::string_view text) {
    for (size_t i=0;i+2<text.size() && text[i];++i)
        if (text[i]=='|' && hexDigit(text[i+1]) && hexDigit(text[i+2])) return i;
    return text.size();
}
}
