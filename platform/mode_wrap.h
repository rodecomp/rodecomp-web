#pragma once
#include "mode_markup.h"
#include <charconv>
#include <string>
#include <vector>

namespace web {
inline bool itemToken(std::string_view text,int& length,int& id) {
    constexpr std::string_view prefix="^nItemID^";
    if (!text.starts_with(prefix)) return false;
    const char* first=text.data()+prefix.size();
    const char* last=text.data()+text.size();
    if (first==last || *first<'0' || *first>'9') return false;
    const auto parsed=std::from_chars(first,last,id);
    if (parsed.ec!=std::errc{}) return false;
    length=int(parsed.ptr-text.data());
    return true;
}

// Native widths count encoded bytes, excluding color controls. Keep the
// break point on a character boundary even for a one-byte column.
template<class Next,class Item>
void wrapLines(std::string_view text,std::vector<std::string>& lines,int width,bool rich,
               bool carriageReturns,bool inlineCharset,Next next,Item item) {
    const auto first=lines.size();
    const auto marker=inlineCharset ? charsetMarker(text) : text.size();
    const size_t limit=width>0 ? size_t(width) : 1;
    size_t start=0,pos=0,split=0,used=0;
    auto emit=[&](size_t end) {
        lines.emplace_back(text.substr(start,end-start));
        start=end;
        split=end;
        used=0;
    };
    while (pos<text.size()) {
        const auto tail=text.substr(pos);
        if (carriageReturns && tail.front()=='\r') {
            emit(pos++);
            while (pos<text.size() && text[pos]=='\n') ++pos;
            start=split=pos;
            continue;
        }
        if (rich && colorToken(tail)) {pos+=7;continue;}
        int length,id;
        if (rich && itemToken(tail,length,id)) {
            emit(pos);
            pos+=length;
            start=split=pos;
            if (id) lines.push_back(item(id));
            continue;
        }
        size_t step=next(tail);
        if (step==0 || step>tail.size()) step=1;
        if (rich && tail.front()=='[') {
            const auto close=tail.substr(0,limit).find(']');
            if (close!=tail.npos) step=close+1;
        }
        if (used && used+step>limit && tail.front()!=' ' && tail.front()!='\n') {
            pos=split>start ? split : pos;
            emit(pos);
            continue;
        }
        pos+=step;
        used+=step;
        if (tail.front()==' ' || (rich && text[pos-1]==']')) split=pos;
        if (tail.front()=='\n') emit(pos);
    }
    if (start<pos) emit(pos);
    if (marker<text.size()) {
        for (size_t i=first+1;i<lines.size();++i)
            lines[i].insert(rich && colorToken(lines[i]) ? 7 : 0,text.data()+marker,3);
    }
}
}
