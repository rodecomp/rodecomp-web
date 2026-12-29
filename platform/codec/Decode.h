#pragma once

#include <cstdint>
#include <span>
#include <vector>

namespace web {
struct Frame {
    unsigned width, height;
    std::vector<std::uint8_t> rgba;
    int x, y;
};

Frame DecodeBitmap(std::span<const std::uint8_t> bytes);
std::vector<Frame> DecodeActor(std::span<const std::uint8_t> spr, std::span<const std::uint8_t> act);
// ACT speed is expressed in 25 ms units.
std::vector<Frame> DecodeActor(std::span<const std::uint8_t> spr, std::span<const std::uint8_t> act, float& speed);
}
