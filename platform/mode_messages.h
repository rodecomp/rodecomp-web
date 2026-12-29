#pragma once
#include <charconv>
#include <cstdio>
#include <cstdlib>
#include <stdexcept>
#include <string>
#include <string_view>

namespace web {
// Consume complete non-nested links in one pass. Malformed markup must not
// skip the next ownership check or leave the scanner at the same offset.
template<class Allowed>
bool validItemLinks(std::string_view text,Allowed allowed) {
    constexpr std::string_view open="<ITEML>",close="</ITEML>";
    for (;;) {
        const auto start=text.find(open);
        if (start==text.npos) return true;
        text.remove_prefix(start+open.size());
        const auto end=text.find(close);
        if (end==text.npos) return false;
        const auto payload=text.substr(0,end);
        if (payload.size()<=6 || payload.find(open)!=payload.npos || !allowed(payload)) return false;
        text.remove_prefix(end+close.size());
    }
}

inline int messageNumber(std::string_view value) {
    int id=0;
    auto parsed=std::from_chars(value.data(),value.data()+value.size(),id);
    return parsed.ec==std::errc{} ? id : 0;
}

// Only the message table supplies format directives. Never reinterpret
// percent signs supplied by an earlier argument as a second directive.
template<class Lookup>
std::string formatMessage(std::string_view pattern,std::string_view args,Lookup lookup) {
    std::string result;
    while (!args.empty()) {
        const auto start=pattern.find('%');
        if (start==pattern.npos) break;
        result.append(pattern.substr(0,start));
        pattern.remove_prefix(start);
        if (pattern.starts_with("%%")) {
            result+='%';
            pattern.remove_prefix(2);
            continue;
        }
        const auto end=pattern.find_first_not_of("-+ 0.123456789",1);
        if (end==pattern.npos || end>8 || std::string_view("sdf").find(pattern[end])==pattern.npos) break;
        unsigned field=0;
        for (char c:pattern.substr(1,end-1)) {
            field=c>='0' && c<='9' ? field*10+unsigned(c-'0') : 0;
            if (field>163) throw std::length_error("Message field exceeds native limit");
        }
        const std::string format(pattern.substr(0,end+1));
        const auto comma=args.find(',');
        std::string value(args.substr(0,comma));
        args=comma==args.npos ? std::string_view{} : args.substr(comma+1);
        char buffer[164];
        int count;
        if (pattern[end]=='s') {
            if (value.starts_with("MsgStr(") && value.ends_with(')'))
                value=lookup(messageNumber(std::string_view(value).substr(7)));
            count=std::snprintf(buffer,sizeof(buffer),format.c_str(),value.c_str());
        } else if (pattern[end]=='d') {
            count=std::snprintf(buffer,sizeof(buffer),format.c_str(),messageNumber(value));
        } else {
            count=std::snprintf(buffer,sizeof(buffer),format.c_str(),std::strtod(value.c_str(),nullptr));
        }
        if (count<0 || count>=int(sizeof(buffer))) throw std::length_error("Message argument exceeds native limit");
        result.append(buffer,count);
        pattern.remove_prefix(end+1);
    }
    result.append(pattern);
    return result;
}
}
