#include "Decode.h"
#include <Render/Textures/SpritePixels.h>
#include <bit>
#include <cmath>
#include <cstring>
#include <stdexcept>
#include <string>

namespace web {
namespace {
using Bytes = std::span<const std::uint8_t>;
static_assert(std::endian::native == std::endian::little);

void require(bool valid, const char* message) {
    if (!valid) throw std::runtime_error(message);
}

template<class T> T read(Bytes bytes, size_t offset) {
    require(offset <= bytes.size() && sizeof(T) <= bytes.size() - offset, "Truncated asset");
    T value;
    std::memcpy(&value, bytes.data() + offset, sizeof value);
    return value;
}

// A single borrowed view, never registered globally. Load opens it once by its logical name.
enum Origin { FILE_BEGIN, FILE_END };
struct CFile {
    Bytes bytes;
    size_t cursor = 0;
    bool Open(const char*, int, bool, bool) { cursor = 0; return !bytes.empty(); }
    void Close() { bytes = {}; }
    void Seek(int offset, Origin from) {
        const auto pos = (from == FILE_END ? std::int64_t(bytes.size()) : 0) + offset;
        require(pos >= 0 && pos <= std::int64_t(bytes.size()), "Invalid asset seek");
        cursor = size_t(pos);
    }
    void Read(void* dst, size_t count) {
        require(count <= bytes.size() - cursor, "Truncated resource");
        std::memcpy(dst, bytes.data() + cursor, count);
        cursor += count;
    }
};
[[noreturn]] void ShowErrorDialog(const char* message, int) { throw std::runtime_error(message); }
[[noreturn]] void OutputDebugStringA(const char* message) { throw std::runtime_error(message); }

struct RECT { int left, top, right, bottom; };
using WORD = std::uint16_t;
#pragma pack(push, 2)
struct BITMAPFILEHEADER { WORD bfType; unsigned size, reserved, bfOffBits; };
#pragma pack(pop)
struct BITMAPINFOHEADER {
    unsigned size;
    int biWidth, biHeight;
    WORD planes, biBitCount;
    unsigned compression, length, xppm, yppm, biClrUsed, important;
};
struct BITMAPINFO { BITMAPINFOHEADER bmiHeader; };
struct RGBQUAD { unsigned char rgbBlue, rgbGreen, rgbRed, rgbReserved; };
static_assert(sizeof(BITMAPFILEHEADER) == 14 && sizeof(BITMAPINFOHEADER) == 40 && sizeof(RECT) == 16);
struct CBitmapRes {
    struct { int width, height; unsigned* pixels; int alpha; } image{};
    void Unload() { delete[] image.pixels; image = {}; }
    ~CBitmapRes() { Unload(); }
    bool DecodeBitmap(const void*, int, bool);
};

#define CODEC_TYPES
#include <Upstream.inc>
#undef CODEC_TYPES
struct CActRes {
    Bytes bytes;
    std::vector<ActionAnimation> animations;
    int maximumCells = 0;
    std::vector<std::string> sounds;
    std::vector<float> speeds;
    bool Load(const char*);
    void Unload();
    void InitializeAnimations(unsigned);
    void ReCalcClipXY(SpriteFrameCell*, int, int, int, int);
};
constexpr int g_spriteHalfWidth = 0, g_spriteHalfHeight = 0;
struct CSprRes {
    Bytes bytes;
    unsigned palette[256];
    std::vector<SpriteRleImage*> images[2];
    int indexedCount;
    bool Load(const char*);
    std::uint8_t* EncodeSpriteRuns(const std::uint8_t*, int, int, WORD&);
    std::uint8_t* ReduceSprite(const std::uint8_t*, int, int, int, int);
    ~CSprRes() {
        for (auto image : images[0]) {
            delete[] image->runs;
            delete image;
        }
    }
};
void ConvertSpritePalette(unsigned*, const std::uint8_t*, int);
#define __forceinline inline
#include <Upstream.inc>
#undef __forceinline

// Preflight before any unchecked desktop allocation, float-to-int conversion or RLE read.
// Only indexed 2.0 sprites and one untransformed cell per 2.5 frame are supported here.
void validate(Bytes spr, Bytes act) {
    require(read<unsigned>(spr, 0) == 0x02005053 && read<WORD>(spr, 6) == 0 && spr.size() >= 1032,
            "Expected indexed SPR 2.0");
    unsigned count = read<WORD>(spr, 4);
    require(count && count <= 256, "Invalid image count");
    size_t offsets[256];
    size_t pos = 8;
    for (unsigned i = 0; i < count; ++i) {
        offsets[i] = pos;
        unsigned width = read<WORD>(spr, pos), height = read<WORD>(spr, pos + 2);
        // Worst case two encoded bytes per input index; EncodeSpriteRuns uses WORD lengths.
        require(width && height && width * height <= 32767, "Invalid SPR dimensions");
        pos += 4 + width * height;
    }
    require(pos == spr.size() - 1024, "Invalid SPR payload length");
    require(read<unsigned>(act, 0) == 0x02054341 && read<WORD>(act, 4) == 1, "Expected single ACT 2.5 animation");
    unsigned frames = read<unsigned>(act, 16);
    require(frames && frames <= 256 && act.size() == 28 + frames * 88, "Invalid ACT frame table");
    unsigned pixels = 0;
    for (unsigned i = 0; i < frames; ++i) {
        pos = 20 + i * 88;
        require(read<int>(act, pos + 32) == 1 && read<int>(act, pos + 80) == -1 && read<int>(act, pos + 84) == 0,
                "Unsupported ACT cells, sound or anchors");
        auto cell = read<SpriteFrameCell>(act, pos + 36);
        require(unsigned(cell.image) < count && !cell.imageType && !cell.mirrored && !cell.rotation &&
                cell.scaleX == 1 && cell.scaleY == 1 && cell.color == 0xffffffff &&
                cell.x >= -32768 && cell.x <= 32767 && cell.y >= -32768 && cell.y <= 32767,
                "Invalid or unsupported ACT cell");
        int width = read<WORD>(spr, offsets[cell.image]), height = read<WORD>(spr, offsets[cell.image] + 2);
        require(read<int>(act, pos + 72) == width && read<int>(act, pos + 76) == height, "ACT/SPR size mismatch");
        pixels += width * height;
    }
    auto speed = read<float>(act, act.size() - 4);
    require(pixels <= 1024 * 1024 && read<int>(act, act.size() - 8) == 0 && speed > 0 && std::isfinite(speed * 25),
            "Invalid animation size, audio or speed");
}

std::uint8_t expand(unsigned value) {
    value &= 31;
    return (value << 3) | (value >> 2);
}
}

Frame DecodeBitmap(Bytes bytes) {
    auto file = read<BITMAPFILEHEADER>(bytes, 0);
    auto info = read<BITMAPINFOHEADER>(bytes, 14);
    require(file.bfType == 0x4d42 && file.size == bytes.size() && file.bfOffBits == 54 && info.size == 40 &&
            info.planes == 1 && info.biBitCount == 24 && !info.compression && !info.biClrUsed,
            "Expected uncompressed 24-bit BMP");
    unsigned w = info.biWidth, h = info.biHeight;
    require(w && h && w <= 4096 && h <= 4096 && w*h <= 1024 * 1024, "Invalid BMP dimensions");
    unsigned length = ((3*w + 3) & ~3u) * h;
    require(bytes.size() == 54 + length && (!info.length || info.length == length), "Invalid BMP stride or size");
    CBitmapRes bmp;
    require(bmp.DecodeBitmap(bytes.data(), bytes.size(), false), "BMP decode failed");
    Frame result{w, h, {}, 0, 0};
    result.rgba.resize(4*w*h);
    for (unsigned i = 0; i < w*h; ++i) {
        unsigned c = bmp.image.pixels[i];
        result.rgba[4*i] = c >> 16;
        result.rgba[4*i+1] = c >> 8;
        result.rgba[4*i+2] = c;
        result.rgba[4*i+3] = c >> 24;
    }
    return result;
}

std::vector<Frame> DecodeActor(Bytes spr, Bytes act, float& speed) {
    validate(spr, act);
    CSprRes sprite{spr};
    CActRes action{act};
    require(sprite.Load("actor.spr") && action.Load("actor.act"), "Actor decode failed");
    auto& frames = action.animations.front().frames;
    std::vector<Frame> result;
    result.reserve(frames.size());
    for (auto& frame : frames) {
        auto& cell = frame.cells.front();
        auto& image = *sprite.images[0][cell.image];
        unsigned w = image.width, h = image.height;
        auto& output = result.emplace_back(Frame{w, h, {}, cell.x, cell.y}).rgba;
        output.resize(w*h*4);
        // Atlas takes byte pitch and emits A1R5G5B5. Expand backwards in the same allocation.
        web::DecodeSprite(image, sprite.palette, output.data(), w * sizeof(WORD));
        for (unsigned i = w*h; i--;) {
            WORD color;
            std::memcpy(&color, output.data() + i*2, 2);
            output[i*4] = expand(color >> 10);
            output[i*4+1] = expand(color >> 5);
            output[i*4+2] = expand(color);
            output[i*4+3] = (color & 0x8000) ? 255 : 0;
        }
    }
    speed = action.speeds.front();
    return result;
}

std::vector<Frame> DecodeActor(Bytes spr, Bytes act) {
    float speed;
    return DecodeActor(spr, act, speed);
}
}
