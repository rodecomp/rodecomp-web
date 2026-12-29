#pragma once
#include <climits>
#include <cstdint>
#include <span>
#include <lz4.h>
#include <png.h>
#include <xxhash.h>
#include <zlib.h>

namespace data {
using Bytes = std::span<const uint8_t>;
using Buffer = std::span<uint8_t>;

// Archive blocks carry exact decoded sizes. On failure discard the output.
inline bool inflateBlock(Bytes source, Buffer output) {
    if (source.size() > ULONG_MAX || output.size() > ULONG_MAX) return false;
    uLong input = source.size();
    uLongf length = output.size();
    return uncompress2(output.data(), &length, source.data(), &input) == Z_OK &&
           input == source.size() && length == output.size();
}

inline bool lz4Block(Bytes source, Buffer output) {
    return !source.empty() && source.size() <= INT_MAX && output.size() <= INT_MAX &&
           LZ4_decompress_safe(reinterpret_cast<const char*>(source.data()),
                               reinterpret_cast<char*>(output.data()), source.size(), output.size()) ==
               static_cast<int>(output.size());
}

// Caller supplies expected dimensions and tightly packed top-down RGBA8 storage.
inline bool pngRgba(Bytes source, uint32_t width, uint32_t height, Buffer output) {
    if (!width || !height || uint64_t(width) * height > SIZE_MAX / 4 ||
        output.size() != width * height * 4) return false;
    png_image image{};
    image.version = PNG_IMAGE_VERSION;
    if (!png_image_begin_read_from_memory(&image, source.data(), source.size())) return false;
    image.format = PNG_FORMAT_RGBA;
    bool ok = image.width == width && image.height == height &&
              png_image_finish_read(&image, nullptr, output.data(), 0, nullptr);
    png_image_free(&image);
    return ok;
}

// Non-cryptographic archive checksum, low word first.
inline bool matches128(Bytes bytes, uint64_t low, uint64_t high) {
    auto hash = XXH3_128bits(bytes.data(), bytes.size());
    return hash.low64 == low && hash.high64 == high;
}
}
