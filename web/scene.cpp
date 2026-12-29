#include "scene.h"
#include <algorithm>
#include <cmath>
#include <cstring>
using SpriteColor=GroundPoint::Color;

struct RenderVertex {
    float x,y,z,rhw;
    union { uint32_t diffuse=0xffffffff; SpriteColor diffuseChannels; };
    uint32_t specular=0;
    float u,v;
};
namespace {
struct LightmappedVertex : RenderVertex { float lightU,lightV; };
static_assert(sizeof(RenderVertex)==32 && sizeof(LightmappedVertex)==40);
struct LightmappedPrimitive {
    LightmappedVertex vertices[4];
    GpuResource *texture,*lightmap;
};
struct ImmediatePool {
    LightmappedPrimitive primitive;
    LightmappedPrimitive* Acquire() { return &primitive; }
};
struct CRenderer {
    struct { float scaleX,scaleY; int centerX,centerY; unsigned width,height; } viewport;
    void Project(const float*,const float*,RenderVertex&) const;
    void Project(const float*,const float*,LightmappedVertex&) const;
};
inline constexpr int LIGHTMAPPED_QUEUE_FIRST=0;
struct CRendererDX9 : CRenderer {
    ImmediatePool lightmapped;
    RenderDevice* device=nullptr;
    uint32_t frame=0;
    void Submit(const LightmappedPrimitive* primitive,int queue) {
        if (queue!=LIGHTMAPPED_QUEUE_FIRST) std::abort();
        constexpr uint16_t indices[]={0,1,2,2,1,3};
        device->state.SetTexture(0,primitive->texture);
        device->state.SetTexture(1,primitive->lightmap);
        device->Draw(D3DPT_TRIANGLELIST,2,primitive->vertices,4,sizeof(LightmappedVertex),indices,6,true);
    }
};
CRendererDX9 renderer;
constexpr auto g_renderer=&renderer;
constexpr bool g_overrideColor=false;
constexpr struct {float lightColor[3];} g_weatherEffect={{1,1,1}};
#include "Project.inc"
}

#include "GroundDraw.inc"

void Scene::prepare(GpuResource* diffuse,GpuResource* const* lights) {
    if (world.duration) pose.resize(world.triangles.size());
    geometry.width=ground.columns/2;
    geometry.tiles.resize(ground.tiles.size());
    geometry.cells.resize(ground.tiles.size());
    for (size_t t=0;t<ground.tiles.size();++t) {
        auto& dst=geometry.tiles[t];
        const auto& src=ground.tiles[t];
        for (int i=0;i<4;i++) {
            auto& v=src.vertices[i];
            dst.vertices[i]={{v.x,v.y,v.z},v.u,v.v,(i&1)?.875f:.125f,(i&2)?.875f:.125f};
        }
        dst.texture=diffuse;
        dst.lightmapTexture=lights[src.lightmap];
        geometry.cells[t].top=&dst;
    }
    ground.tiles.clear();
}

float Scene::draw(RenderDevice& device,unsigned width,unsigned height,float panX,float panY,float zoom,float yaw,double time) {
    const float s=std::sin(yaw), c=std::cos(yaw);
    const float focal=std::min(width,height)*1.25f*zoom;
    renderer.viewport={focal,focal,int(width/2+panX),int(height/2+panY),width,height};
    const float view[]={c,-s*.72f,s*.694f, 0,.694f,.72f, -s,-c*.72f,c*.694f, 0,0,85};
    auto project=[&](auto& dst,const auto& src) {
        const float xyz[]={src.x,src.y,src.z};
        renderer.Project(xyz,view,dst);
        dst.u=src.u; dst.v=src.v;
    };
    auto& state=device.state;
    state.SetRenderState(D3DRS_ZENABLE,TRUE);
    state.SetRenderState(D3DRS_ALPHABLENDENABLE,FALSE);
    state.SetTextureStageState(1,D3DTSS_COLOROP,D3DTOP_MODULATE);
    renderer.device=&device;
    ++renderer.frame;
    const int rect[]={0,0,int(geometry.width)-1,int(ground.rows/2)-1};
    geometry.DrawLit(view,rect,true);
    renderer.device=nullptr;
    state.SetTexture(0,geometry.tiles.front().texture);
    state.SetTextureStageState(1,D3DTSS_COLOROP,D3DTOP_DISABLE);
    state.SetTexture(1,nullptr);
    if (world.duration) world.sample(int(std::fmod(time,world.duration)),pose);
    const auto& mesh=world.duration ? pose : world.triangles;
    for (size_t i=0;i<mesh.size();i+=3) {
        RenderVertex face[3];
        for (int j=0;j<3;j++) project(face[j],mesh[i+j]);
        device.Draw(D3DPT_TRIANGLELIST,1,face,3,sizeof(face[0]),nullptr,0,false);
    }
    RenderVertex actor;
    const float origin[]={0,-.1f,0};
    renderer.Project(origin,view,actor);
    return actor.z;
}
