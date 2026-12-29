#pragma once
#include <cstdint>
#include <span>
#include <string>
#include <vector>

namespace web {
struct GroundVertex { float x, y, z, u, v; };
struct GroundTile {
  GroundVertex vertices[4]; // (x,z), (+x,z), (x,+z), (+x,+z)
  unsigned texture, lightmap;
};
struct Ground {
  std::vector<GroundTile> tiles;
  std::vector<std::string> textures;
  std::vector<std::vector<uint8_t>> lightmaps;
  unsigned columns, rows; // GAT dimensions, twice the GND grid on each axis
  std::vector<uint8_t> walkable;
};
Ground DecodeGround(std::span<const uint8_t> gnd, std::span<const uint8_t> gat);
}
