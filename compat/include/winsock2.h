#pragma once
#include <windows.h>
#include <cstddef>
#include <cstdio>
#include <cstring>

// Layout only. Actual transport is an authorized browser stream, never a TCP syscall.
using SOCKET = std::uintptr_t;
inline constexpr SOCKET INVALID_SOCKET = ~SOCKET{0};
struct in_addr { union { std::uint32_t s_addr; struct { std::uint32_t S_addr; } S_un; }; };
inline std::uint32_t htonl(std::uint32_t value) { return __builtin_bswap32(value); }
// The address is in network byte order. The result lasts until the next call.
inline char* inet_ntoa(in_addr address) {
    static thread_local char text[16];
    unsigned char part[4];
    std::memcpy(part,&address,sizeof(part));
    std::snprintf(text,sizeof(text),"%u.%u.%u.%u",part[0],part[1],part[2],part[3]);
    return text;
}
struct sockaddr_in {
    std::int16_t sin_family;
    std::uint16_t sin_port;
    in_addr sin_addr;
    char sin_zero[8];
};
static_assert(sizeof(sockaddr_in)==16 && offsetof(sockaddr_in,sin_addr)==4);
