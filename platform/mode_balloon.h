#pragma once
#include <cstring>
#include <string>
#include <stdexcept>

template<std::size_t N>
void copyBalloonName(char (&out)[N],const std::string& value) {
    if (value.size()>=N) throw std::length_error("Actor name exceeds native capacity");
    std::memcpy(out,value.c_str(),value.size()+1);
}
