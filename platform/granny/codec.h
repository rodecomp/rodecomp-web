// Decoders for the data inside .gr2 files: compressed sections and textures.
#pragma once
#include <cstddef>
#include <cstdint>

namespace granny {
// Both return false for damaged input. The output buffer is then only partly written.
bool decompressSection(const std::uint8_t* packed,std::size_t packedSize,std::uint8_t* output,std::size_t size,
    std::uint32_t firstStop,std::uint32_t secondStop);
// Writes width*height RGBA pixels, top row first.
bool decodeTexture(const std::uint8_t* data,std::size_t size,int width,int height,bool alpha,std::uint8_t* pixels);
}
