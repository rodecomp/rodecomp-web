#pragma once

#include <cstddef>
#include <span>
#include <string_view>

namespace web::lua {
enum class Status {
    ok, denied, pending, missing, sourceLimit, bytecodeMismatch, syntax,
    instructions, memory, readLimit, runtime, badResult
};

enum class Availability { ready, pending, missing };
// Exact, host-approved names only. Borrowed bytes must remain immutable until
// run returns. Pending resources are never fetched; retry in a fresh VM.
struct Resource {
    std::string_view name;
    Availability state;
    std::string_view bytes{};
};
struct Limits {
    std::size_t memory = 2 << 20;
    unsigned instructions = 100000;
    std::size_t readBytes = 256 << 10;
    unsigned reads = 64;
};
struct Result {
    Status status;
    double number{};
    char error[192]{};
};
// Run approved source (up to 64 KiB) and return its number or nil. An optional
// binary must match the VM's own dump of this source byte for byte. Never
// accept standalone binary chunks from archives: Lua 5.1 cannot validate them.
Result run(const Resource& source, std::span<const Resource> resources = {},
           Limits limits = {}, const Resource* binary = nullptr);
} // namespace web::lua
