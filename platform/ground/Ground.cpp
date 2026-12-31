#include "Ground.h"
#include <bit>
#include <cmath>
#include <cstring>
#include <stdexcept>

namespace web {
namespace {
#define GROUND_TYPES
#include "../../build/ground/Upstream.inc"
#undef GROUND_TYPES
static_assert(std::endian::native == std::endian::little);
static_assert(sizeof(GroundCellRecord) == 28 && sizeof(GroundTileRecord) == 40);
static_assert(sizeof(GroundLightmapInfo) == 256 && sizeof(TerrainHeightCell) == 20);

struct CFile {
  std::span<const uint8_t> bytes;
  const char* truncated;

  const void* ReadPtr(size_t count) {
    if (count > bytes.size()) throw std::runtime_error(truncated);
    auto* data = bytes.data();
    bytes = bytes.subspan(count);
    return data;
  }
  void Read(void* dst, size_t count) { std::memcpy(dst, ReadPtr(count), count); }
  template<class T> void Array(std::vector<T>& dst, size_t count) {
    const void* data = ReadPtr(count * sizeof(T));
    dst.resize(count);
    std::memcpy(dst.data(), data, count * sizeof(T));
  }
};

struct CGndRes {
  CFile m_file;
  int loaded, width, height, textureCount, lightmapCount, tileCount;
  unsigned char major, minor;
  float cellSize;
  std::vector<const char*> textureNames;
  std::vector<GroundLightmapInfo> lightmaps;
  std::vector<GroundTileRecord> tiles;
  std::vector<GroundCellRecord> cells;
  bool Load(const char*);
  bool Parse();
  void CheckHeader(unsigned nameBytes) const {
    if (minor != 7 || width < 1 || width > 256 || height < 1 || height > 256 ||
        cellSize != 10 || textureCount < 1 || textureCount > 1024 || nameBytes != 80)
      throw std::runtime_error("Unsupported GND 1.7 grid or texture table");
  }
  void CheckLighting(unsigned w, unsigned h, unsigned n) const {
    if (w != 8 || h != 8 || n != 1 || lightmapCount < 1 || lightmapCount > 4096)
      throw std::runtime_error("Invalid GND lightmap table");
  }
  void CheckTiles() const {
    if (tileCount < 1 || tileCount > 65536) throw std::runtime_error("Invalid GND tile count");
  }
};

struct C3dAttr {
  CFile file;
  int width, height;
  std::vector<TerrainHeightCell> m_cells;
  bool Load(const char*);
  void Resize(int, int);
  void Unload();
  const TerrainHeightCell* CellAt(int, int) const;
  bool Walkable(int, int) const;
  void CheckGrid(int major, int minor, int columns, int rows) const {
    if (major != 1 || minor != 2 || columns != width || rows != height)
      throw std::runtime_error("Expected matching GAT 1.2 grid");
    if (file.bytes.size() != rows * columns * sizeof(TerrainHeightCell))
      throw std::runtime_error("Incorrect GAT cell data size");
  }
};

struct GroundQuad { struct { float position[3], u, v; } vertices[4]; };
struct Geometry {
  int width, height;
  float cellSize;
  void SetTop(GroundQuad&, const GroundCellRecord&, int, int) const;
};
#define __forceinline inline
#include "../../build/ground/Upstream.inc"
#undef __forceinline

void CheckValues(const float (&values)[4]) {
  for (float v : values)
    if (!(std::abs(v) <= 65536)) throw std::runtime_error("Invalid terrain height or UV");
}
}

Ground DecodeGround(std::span<const uint8_t> gnd, std::span<const uint8_t> gat) {
  CGndRes src{{gnd, "Missing or truncated GND"}};
  if (!src.Load("GND") || !src.m_file.bytes.empty()) throw std::runtime_error("Invalid GND 1.7");
  C3dAttr attr{{gat, "Missing or truncated GAT"}, src.width * 2, src.height * 2};
  if (!attr.Load("GAT")) throw std::runtime_error("Invalid GAT 1.2");

  Ground out;
  out.columns = attr.width;
  out.rows = attr.height;
  out.walkable.reserve(attr.m_cells.size());
  for (int row = 0; row < attr.height; ++row) {
    for (int col = 0; col < attr.width; ++col) {
      CheckValues(attr.CellAt(col, row)->heights);
      out.walkable.push_back(attr.Walkable(col, row));
    }
  }
  out.textures.reserve(src.textureCount);
  for (auto name : src.textureNames) {
    if (!*name || !std::memchr(name, 0, 80)) throw std::runtime_error("Invalid GND texture name");
    auto& path = out.textures.emplace_back(name);
    if (path.find_first_of("/\\:") != std::string::npos || path == "." || path == "..")
      throw std::runtime_error("Expected GND texture basename");
  }
  out.lightmaps.reserve(src.lightmapCount);
  for (const auto& map : src.lightmaps) {
    auto& rgba = out.lightmaps.emplace_back(256);
    auto pixel = rgba.begin();
    for (const auto& row : map.intensity) {
      for (auto value : row) {
        *pixel++ = value;
        *pixel++ = value;
        *pixel++ = value;
        *pixel++ = 255;
      }
    }
  }
  for (const auto& tile : src.tiles) {
    if (tile.texture < 0 || tile.texture >= src.textureCount || tile.lightmap >= src.lightmapCount)
      throw std::runtime_error("Invalid GND material reference");
    CheckValues(tile.u);
    CheckValues(tile.v);
  }
  const Geometry geometry{src.width, src.height, src.cellSize};
  out.tiles.reserve(src.cells.size());
  for (int row = 0; row < src.height; ++row) {
    for (int col = 0; col < src.width; ++col) {
      const auto& cell = src.cells[row * src.width + col];
      CheckValues(cell.heights);
      if (cell.tiles[0] < 0 || cell.tiles[0] >= src.tileCount || cell.tiles[1] != -1 || cell.tiles[2] != -1)
        throw std::runtime_error("Expected one valid GND top face per cell");
      const auto& record = src.tiles[cell.tiles[0]];
      GroundQuad quad;
      geometry.SetTop(quad, cell, col, row);
      SetTextureUV(quad, record);
      auto& tile = out.tiles.emplace_back();
      tile.texture = record.texture;
      tile.lightmap = record.lightmap;
      for (int i = 0; i < 4; ++i) {
        const auto& v = quad.vertices[i];
        tile.vertices[i] = {v.position[0], v.position[1], v.position[2], v.u, v.v};
      }
    }
  }
  return out;
}
}
