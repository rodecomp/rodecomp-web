#pragma once
#include <optional>
#include <string>
#include <string_view>

namespace platform {
// Owned results; reject embedded NUL, malformed input and unrepresentable
// characters. Preserve spelling and separators for the VFS to normalize.
std::optional<std::string> utf16_to_utf8(std::u16string_view path);
std::optional<std::u16string> utf8_to_utf16(std::string_view path);
std::optional<std::string> cp949_to_utf8(std::string_view path);
std::optional<std::string> utf8_to_cp949(std::string_view path);
}
