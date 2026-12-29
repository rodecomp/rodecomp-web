#pragma once
#include <cstdint>

using SQLSMALLINT = std::int16_t;
using SQLUSMALLINT = std::uint16_t;

struct TIMESTAMP_STRUCT {
    SQLSMALLINT year;
    SQLUSMALLINT month, day, hour, minute, second;
    std::uint32_t fraction;
};
