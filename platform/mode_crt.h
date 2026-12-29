#pragma once
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <stdexcept>

namespace {
template<size_t N, class... Args>
void wsprintfA(char (&dst)[N], const char* format, Args... args) {
    const int written=std::snprintf(dst,N,format,args...);
    if (written<0 || static_cast<size_t>(written)>=N) throw std::length_error("Formatted text too long");
}
inline void* _malloca(size_t bytes) { return std::malloc(bytes); }
inline void _freea(void* ptr) { std::free(ptr); }
inline void memcpy_s(void* dst,size_t capacity,const void* src,size_t size) {
    if (size>capacity) throw std::length_error("Copy exceeds destination");
    if (size) std::memcpy(dst,src,size);
}
inline void strcpy_s(char* dst,size_t capacity,const char* src) {
    memcpy_s(dst,capacity,src,std::strlen(src)+1);
}
}
