#include "../../platform/world/World.h"
#include <cassert>
#include <cmath>
#include <cstring>
#include <fstream>
#include <iterator>
#include <stdexcept>

using Bytes = std::vector<std::uint8_t>;
Bytes load(const char* path) {
    std::ifstream file(path, std::ios::binary);
    assert(file);
    return {std::istreambuf_iterator<char>(file), {}};
}
void reject(std::span<const std::uint8_t> w, std::span<const std::uint8_t> m) {
    try { web::DecodeWorld(w, m); }
    catch (const std::runtime_error&) { return; }
    assert(false);
}
int main() {
    auto w = load("data/probe.rsw"), m = load("data/model/marker.rsm");
    auto world = web::DecodeWorld(w, m);
    assert(world.ground == "probe.gnd" && world.terrain == "probe.gat");
    assert(world.model == "marker.rsm" && world.texture == "corners.bmp");
    auto& t = world.triangles;
    assert(t.size() == 3 && t[0].x == .5f && t[1].x == 4.5f && t[2].x == 2.5f);
    assert(t[0].y == 0 && t[1].y == 0 && t[2].y == -5 && t[2].z == 2.5f);
    assert(t[0].u == 0 && t[0].v == 1 && t[1].u == 1 && t[2].u == .5f && t[2].v == 0);
    std::vector<web::ModelVertex> pose(t.size());
    world.sample(0,pose);
    assert(pose[0].x==.5f && pose[2].y==-5);
    auto animated=m;
    animated.resize(403);
    auto append=[&](auto value) {
        const auto* start=reinterpret_cast<const std::uint8_t*>(&value);
        animated.insert(animated.end(),start,start+sizeof(value));
    };
    animated[6]=100;
    append(2);
    append(web::ModelRotationKey{0,{0,0,0,1}});
    append(web::ModelRotationKey{100,{0,0,1,0}});
    append(0);
    auto rotating=web::DecodeWorld(w,animated);
    rotating.sample(50,pose);
    assert(std::abs(pose[0].x-2.5f)<.00001f && std::abs(pose[0].y+2.f)<.00001f);
    assert(std::abs(pose[2].x-7.5f)<.00001f && pose[2].z==2.5f);
    rotating.sample(100,pose);
    assert(pose[0].x==.5f && pose[2].y==-5);
    animated[427]=0;
    reject(w,animated);
    animated[427]=100;
    std::memset(animated.data()+439,0,sizeof(float));
    reject(w,animated);
    reject({}, m);
    reject(w, {});
    reject(std::span(w).first(w.size()-1), m);
    for (size_t n = 1; n < m.size(); ++n) reject(w, std::span(m).first(n));
    for (int offset : {5, 246, 310, 482}) {
        auto bad = w;
        bad[offset] = 0xff;
        reject(bad, m);
    }
    // Version, texture count, root, node count, vertex count, face count,
    // position index, UV index, texture slot, rotation key count.
    for (int offset : {5, 31, 75, 115, 295, 379, 383, 389, 395, 403}) {
        auto bad = m;
        bad[offset] = 0xff;
        reject(w, bad);
    }
}
