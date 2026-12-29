#include <path_encoding.h>
#include <algorithm>
#include <iterator>

namespace platform {
namespace {
struct Mapping { unsigned short scalar, pair; };
#include "cp949.inc"

void append_utf8(std::string& out, char32_t c) {
    if (c < 128) {
        out += static_cast<char>(c);
        return;
    }
    if (c < 0x800) out += static_cast<char>(0xc0 | (c >> 6));
    else {
        if (c < 0x10000) out += static_cast<char>(0xe0 | (c >> 12));
        else {
            out += static_cast<char>(0xf0 | (c >> 18));
            out += static_cast<char>(0x80 | ((c >> 12) & 63));
        }
        out += static_cast<char>(0x80 | ((c >> 6) & 63));
    }
    out += static_cast<char>(0x80 | (c & 63));
}

// Zero is also invalid in a path, so it doubles as the failure sentinel.
char32_t take_utf8(std::string_view& path) {
    const auto first = static_cast<unsigned char>(path.front());
    path.remove_prefix(1);
    if (first < 128) return first;
    if (first < 0xc2 || first > 0xf4) return 0;
    const unsigned count = first < 0xe0 ? 1 : first < 0xf0 ? 2 : 3;
    if (path.size() < count) return 0;
    char32_t c = first & (0x3f >> count);
    for (unsigned i = 0; i < count; ++i) {
        const auto byte = static_cast<unsigned char>(path[i]);
        if ((byte & 0xc0) != 0x80) return 0;
        c = (c << 6) | (byte & 63);
    }
    path.remove_prefix(count);
    if ((count == 2 && c < 0x800) || (count == 3 && c < 0x10000) ||
        (c >= 0xd800 && c <= 0xdfff) || c > 0x10ffff) return 0;
    return c;
}
}

std::optional<std::u16string> utf8_to_utf16(std::string_view path) {
    std::u16string out;
    while (!path.empty()) {
        auto c = take_utf8(path);
        if (!c) return std::nullopt;
        if (c >= 0x10000) {
            c -= 0x10000;
            out += static_cast<char16_t>(0xd800 + (c >> 10));
            c = 0xdc00 + (c & 1023);
        }
        out += static_cast<char16_t>(c);
    }
    return out;
}

std::optional<std::string> utf16_to_utf8(std::u16string_view path) {
    std::string out;
    for (size_t i = 0; i < path.size(); ++i) {
        char32_t c = static_cast<char32_t>(path[i]);
        if (!c || (c >= 0xdc00 && c <= 0xdfff)) return std::nullopt;
        if (c >= 0xd800 && c <= 0xdbff) {
            if (++i == path.size() || path[i] < 0xdc00 || path[i] > 0xdfff)
                return std::nullopt;
            c = 0x10000 + ((c - 0xd800) << 10) + (path[i] - 0xdc00);
        }
        append_utf8(out, c);
    }
    return out;
}

std::optional<std::string> cp949_to_utf8(std::string_view path) {
    std::string out;
    for (size_t i = 0; i < path.size(); ++i) {
        const auto lead = static_cast<unsigned char>(path[i]);
        if (!lead) return std::nullopt;
        if (lead < 128) {
            out += path[i];
            continue;
        }
        if (lead < 0x81 || lead > 0xfe || ++i == path.size()) return std::nullopt;
        const auto trail = static_cast<unsigned char>(path[i]);
        if (trail < 0x41 || trail > 0xfe) return std::nullopt;
        const auto c = decoded[(lead - 0x81) * 190 + trail - 0x41];
        if (!c) return std::nullopt;
        append_utf8(out, c);
    }
    return out;
}

std::optional<std::string> utf8_to_cp949(std::string_view path) {
    std::string out;
    while (!path.empty()) {
        const auto c = take_utf8(path);
        if (!c) return std::nullopt;
        if (c < 128) {
            out += static_cast<char>(c);
            continue;
        }
        const auto it = std::lower_bound(std::begin(encoded), std::end(encoded), c,
            [](Mapping m, char32_t value) { return m.scalar < value; });
        if (it == std::end(encoded) || it->scalar != c) return std::nullopt;
        out += static_cast<char>(it->pair >> 8);
        out += static_cast<char>(it->pair & 255);
    }
    return out;
}
}
