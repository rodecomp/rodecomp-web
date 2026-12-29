#include <path_encoding.h>
#include <cstdint>
#include <cstring>

// Borrowed UTF-16 code units from DOM text. Explicit field code page, not UI
// locale. Returns bytes written (no terminator), -1 invalid/unrepresentable,
// -2 field too small. Never publish a partial multibyte character or field.
extern "C" int web_encode_text(const char16_t* input, uint32_t units, uint32_t page,
                               char* output, uint32_t capacity) {
    if (!input || !output || units > 65536) return -1;
    const std::u16string_view text(input, units);
    if (page == 949) {
        const auto utf8 = platform::utf16_to_utf8(text);
        if (!utf8) return -1;
        const auto bytes = platform::utf8_to_cp949(*utf8);
        if (!bytes) return -1;
        if (bytes->size() > capacity) return -2;
        std::memcpy(output, bytes->data(), bytes->size());
        return static_cast<int>(bytes->size());
    }
    if (page != 1252) return -1;
    if (units > capacity) return -2;
    constexpr std::u16string_view specials = u"€_‚ƒ„…†‡ˆ‰Š‹Œ_Ž__‘’“”•–—˜™š›œ_žŸ";
    for (const auto c : text) {
        if (!c || (c >= 128 && c < 160) || (c > 255 && specials.find(c) == specials.npos))
            return -1;
    }
    for (const auto c : text)
        *output++ = static_cast<char>(c <= 255 ? c : 128 + specials.find(c));
    return static_cast<int>(units);
}
