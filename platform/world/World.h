#pragma once
#include <cstdint>
#include <span>
#include <string>
#include <vector>

namespace web {
struct ModelVertex { float x, y, z, u, v; };
struct ModelRotationKey {
    int frame;
    float x,y,z,w;
    void Interpolate(float,const ModelRotationKey&,const ModelRotationKey&,int);
};
struct matrix {
    union {
        float values[12];
        struct { float v11,v12,v13,v21,v22,v23,v31,v32,v33,v41,v42,v43; };
    };
    void Identity();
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
