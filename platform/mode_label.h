#pragma once
#include "mode_multibyte.h"
#include <string>
#include <vector>

// Called only for overflowing labels. Keep whole encoded characters and
// measure the final suffix together with the text, including kerning.
template<class Measure>
std::string fitLabel(std::string& display,int width,unsigned page,Measure measure) {
    if (measure("...")>width) return {};
    std::vector<size_t> ends;
    for (char* p=display.data();*p;p=CharNextExA(page,p,0)) ends.push_back(p-display.data());
    std::string fitted;
    fitted.reserve(display.size()+3);
    for (auto it=ends.rbegin();it!=ends.rend();++it) {
        fitted.assign(display,0,*it).append("...");
        if (measure(fitted.c_str())<=width) return fitted;
    }
    return "...";
}
