#include "../../platform/ground/Ground.h"
#include <cassert>
#include <cstring>
#include <fstream>
#include <iterator>
#include <stdexcept>

using Bytes = std::vector<uint8_t>;
Bytes readFixture(const char* name) {
  std::ifstream file(name, std::ios::binary);
  assert(file);
  return {std::istreambuf_iterator<char>(file), {}};
}

int main() {
  auto gnd = readFixture("probe.gnd");
  auto gat = readFixture("probe.gat");
  auto ground = web::DecodeGround(gnd, gat);
  assert(ground.columns == 8 && ground.rows == 8 && ground.walkable.size() == 64);
  for (int i = 0; i < 64; ++i) assert(ground.walkable[i] == (i != 36));
  assert((ground.textures == std::vector<std::string>{"backside.bmp", "corners.bmp"}));
  assert(ground.tiles.size() == 16 && ground.lightmaps.size() == 2);
  for (int i = 0; i < 16; ++i) {
    auto& t = ground.tiles[i];
    assert(t.texture == 1 && t.lightmap == i % 2);
    for (int j = 0; j < 4; ++j) {
      auto v = t.vertices[j];
      assert(v.x == (i % 4 + j % 2 - 2) * 10 && v.y == 0 && v.z == (i / 4 + j / 2 - 2) * 10);
      assert(v.u == 1 - j % 2 && v.v == j / 2);
    }
    auto& rgba = ground.lightmaps[t.lightmap];
    assert(rgba.size() == 256);
    for (int p = 0; p < 256; ++p) assert(rgba[p] == (p % 4 == 3 || !(i % 2) ? 255 : 128));
  }
  constexpr size_t light = 26 + 160, tiles = light + 16 + 512 + 4, cells = tiles + 16 * 40;
  float slope = -3.25f;
  std::memcpy(&gnd[cells + 8], &slope, 4);
  gnd[light + 16 + 9] = 77;
  gat[14 + 16] = 5;
  auto changed = web::DecodeGround(gnd, gat);
  assert(changed.tiles[0].vertices[2].y == slope && !changed.walkable[0]);
  assert(changed.lightmaps[0][36] == 77 && ground.lightmaps[0][36] == 255);

  auto reject = [](std::span<const uint8_t> g, std::span<const uint8_t> a) {
    try { web::DecodeGround(g, a); } catch (const std::runtime_error&) { return; }
    assert(false);
  };
  reject({}, gat);
  reject(gnd, {});
  reject(std::span(gnd).first(gnd.size() - 1), gat);
  reject(gnd, std::span(gat).first(gat.size() - 1));
  for (size_t offset : std::vector<size_t>{0, 5, 6, 18, 22, light, light + 4, tiles - 4,
                                          tiles, tiles + 32, tiles + 34, cells, cells + 16, cells + 20}) {
    auto bad = gnd;
    std::memset(&bad[offset], offset == cells + 20 ? 0 : 255, 4);
    reject(bad, gat);
  }
  auto bad = gnd;
  std::memset(&bad[26], 'x', 80);
  reject(bad, gat);
  bad = gnd;
  bad[26] = '/';
  reject(bad, gat);
  for (int offset : {0, 5, 6, 10, 14}) {
    auto invalid = gat;
    std::memset(&invalid[offset], 255, 4);
    reject(gnd, invalid);
  }
}
