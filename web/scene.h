#pragma once
#include "platform/ground/Ground.h"
#include "platform/world/World.h"
#include "CoreBridge/Bridge.h"

struct GroundPoint {
    float position[3],u,v,lightU,lightV;
    struct Color { uint8_t blue,green,red,alpha; } colorChannels{255,255,255,255};
};
struct GroundQuad {
    GroundPoint vertices[4];
    GpuResource *texture,*lightmapTexture;
    int selected=0;
};
struct GroundCell {
    GroundQuad *top=nullptr,*side1=nullptr,*side2=nullptr;
    uint32_t frame=0;
};
struct GroundGeometry {
    unsigned width;
    std::vector<GroundQuad> tiles;
    std::vector<GroundCell> cells;
    void DrawLit(const float*,const int*,bool);
    void DrawLightmapped(const float*,const GroundQuad&,bool);
};

struct Scene {
    web::Ground ground;
    web::World world;
    std::vector<web::ModelVertex> pose;
    GroundGeometry geometry;
    void prepare(GpuResource* diffuse, GpuResource* const* lightmaps);
    float draw(RenderDevice&, unsigned width, unsigned height, float panX, float panY, float zoom, float yaw, double time);
};
