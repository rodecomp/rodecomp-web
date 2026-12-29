#pragma once
#include <cstdint>
#include <span>
#include <string>
#include <vector>

namespace web {
struct ModelVertex { float x, y, z, u, v; };
struct ModelRotationKey {
    int frame;
    float rotation[4];
    void Interpolate(float,const ModelRotationKey&,const ModelRotationKey&,int);
};
struct matrix {
    float values[12];
    void MakeRotation(const ModelRotationKey&);
};
struct LegacyRotationTrack : std::vector<ModelRotationKey> {
    void Sample(int frame,matrix& output) const;
};
struct World {
    std::string ground, terrain, model, texture;
    std::vector<ModelVertex> triangles;
    LegacyRotationTrack rotation;
    float origin[3]{};
    int duration=0;
    void sample(int frame,std::span<ModelVertex> output) const;
};
World DecodeWorld(std::span<const std::uint8_t> rsw, std::span<const std::uint8_t> rsm);
}
