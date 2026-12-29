#pragma once
#include <charconv>
#include <cstdint>

constexpr int otpRemaining(std::uint32_t now,std::uint32_t started) {
    const std::uint32_t elapsed=now-started;
    return elapsed>=60000 ? 0 : int((60000-elapsed)/1000);
}
#include <stdexcept>
#include <string_view>

// A localized countdown has one integer argument, never a general printf list.
template<size_t N>
void formatCountdown(char (&out)[N],std::string_view text,std::uint32_t seconds) {
    char* next=out;
    auto* end=out+N-1;
    bool used=false;
    for (size_t i=0;i<text.size();++i) {
        if (next==end) throw std::length_error("Countdown text too long");
        if (text[i]!='%') { *next++=text[i]; continue; }
        if (++i==text.size()) throw std::invalid_argument("Incomplete countdown format");
        if (text[i]=='%') { *next++='%'; continue; }
        if (used || (text[i]!='d' && text[i]!='u' && text[i]!='i'))
            throw std::invalid_argument("Unsupported countdown format");
        used=true;
        auto result=std::to_chars(next,end,seconds);
        if (result.ec!=std::errc{}) throw std::length_error("Countdown text too long");
        next=result.ptr;
    }
    *next='\0';
}
