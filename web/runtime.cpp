#include "runtime.h"
#include "scene.h"
#include "CoreBridge/Texture.h"
#include "platform/codec/Decode.h"
#include "QueueBatch.h"
#include <algorithm>
#include <cmath>
#include <emscripten.h>
#include <emscripten/html5.h>
#include <emscripten/html5_webgl.h>

// A dedicated worker has no document for Emscripten's CSS selector lookup.
EM_JS(int, create_worker_context, (), {
    return GL.createContext(Module.canvas, {majorVersion:2, minorVersion:0, alpha:false, antialias:false});
});
namespace {
struct Vertex { float x,y,z,rhw; uint32_t diffuse,specular; float u,v; };
static_assert(sizeof(Vertex)==32);
struct Command {
    TextureRef texture;
    Vertex vertices[4];
    const uint16_t* indices;
    unsigned vertexCount=4, indexCount=6, primitiveType=D3DPT_TRIANGLELIST;
};
struct Texture { TextureRef gpu; int x=0,y=0; };
struct Input { uint32_t kind; float x,y; };
std::unique_ptr<RenderDevice> device;
EMSCRIPTEN_WEBGL_CONTEXT_HANDLE context;
std::vector<Texture> textures;
unsigned width,height,pending;
Input events[128];
float panX,panY,zoom=1,period,yaw;
Scene scene;
bool showMap=true;
unsigned frameCount;


bool upload(Texture& t,const web::Frame& frame) {
    t.x=frame.x; t.y=frame.y;
    std::vector<uint32_t> bgra(size_t(frame.width)*frame.height);
    for (size_t i=0;i<bgra.size();++i) {
        auto p=frame.rgba.data()+4*i;
        bgra[i]=uint32_t(p[3])<<24 | uint32_t(p[0])<<16 | uint32_t(p[1])<<8 | p[2];
    }
    t.gpu=allocateTexture(*device,frame.width,frame.height);
    if (!t.gpu) return false;
    device->UploadTexture(*t.gpu,bgra.data(),frame.width,0,0,frame.width,frame.height);
    return true;
}

Command quad(Texture& t,float x,float y,float size) {
    static constexpr uint16_t indices[]={0,1,2,2,1,3};
    auto vertex=[&](float u,float v) -> Vertex {
        return {x+u*size-.5f,y+v*size-.5f,.5f,1,0xffffffff,0,u,v};
    };
    return {t.gpu,{vertex(0,0),vertex(1,0),vertex(0,1),vertex(1,1)},indices};
}
}

int web_init(uint32_t w,uint32_t h) {
    if (!w || !h) return -1;
    if (!context) {
        context=create_worker_context();
        if (context<=0) { context=0; return -2; }
    }
    if (emscripten_webgl_make_context_current(context)!=EMSCRIPTEN_RESULT_SUCCESS) return -2;
    if (!device) device=MakeWebGLRenderer();
    if (device->Initialize(nullptr,w,h,nullptr,false)!=S_OK) return -2;
    width=w; height=h;
    return 0;
}

int web_resize(uint32_t w,uint32_t h) {
    if (!device || !w || !h) return -1;
    if (device->Resize(w,h)!=S_OK) return -2;
    width=w; height=h;
    return 0;
}

int web_load(const uint8_t* bitmap,uint32_t nb,const uint8_t* sprite,uint32_t ns,const uint8_t* action,uint32_t na,
             const uint8_t* rsw,uint32_t nr,const uint8_t* model,uint32_t nm,const uint8_t* ground,uint32_t ng,
             const uint8_t* terrain,uint32_t nt,const uint8_t* label,uint32_t nl) {
    if (!label || nl!=128*32*4) return -1;
    if (!device || !bitmap || !sprite || !action || !rsw || !model || !ground || !terrain ||
        uint64_t(nb)+ns+na+nr+nm+ng+nt>32*1024*1024) return -1;
    std::vector<Texture> next;
    try {
        Scene loaded{web::DecodeGround({ground,ng},{terrain,nt}),web::DecodeWorld({rsw,nr},{model,nm})};
        if (loaded.world.ground!="probe.gnd" || loaded.world.terrain!="probe.gat" ||
            loaded.world.texture!="corners.bmp" || loaded.world.model!="marker.rsm" ||
            loaded.ground.textures.at(1)!=loaded.world.texture) return -3;
        for (auto& tile:loaded.ground.tiles)
            if (tile.texture!=1 || tile.lightmap>=loaded.ground.lightmaps.size()) return -3;
        float speed=0;
        auto frames=web::DecodeActor({sprite,ns},{action,na},speed);
        if (frames.empty() || !std::isfinite(speed) || speed<=0) return -3;
        const auto count=frames.size();
        frames.push_back(web::DecodeBitmap({bitmap,nb}));
        for (auto& light:loaded.ground.lightmaps)
            frames.push_back({8,8,std::move(light),0,0});
        next.reserve(frames.size()+1);
        for (auto& frame:frames) {
            next.emplace_back();
            if (!upload(next.back(),frame)) return -2;
        }
        std::vector<GpuResource*> lights;
        for (size_t i=count+1;i<next.size();++i) lights.push_back(next[i].gpu.get());
        auto& caption=next.emplace_back();
        caption.gpu=allocateTexture(*device,128,32);
        if (!caption.gpu) return -2;
        device->UploadTexture(*caption.gpu,reinterpret_cast<const uint32_t*>(label),128,0,0,128,32);
        loaded.prepare(next[count].gpu.get(),lights.data());
        scene=std::move(loaded);
        frameCount=count;
        period=25*speed;
    } catch (const std::exception&) { return -3; }
    textures.swap(next);
    return 0;
}

int web_enqueue_event(uint32_t kind,float x,float y) {
    if (!device || kind<1 || kind>5 || pending>=128 || !std::isfinite(x) || !std::isfinite(y)) return -1;
    events[pending++]={kind,x,y};
    return 0;
}

int web_step(double time) {
    if (!device || !std::isfinite(time) || time<0) return -1;
    for (unsigned i=0;i<pending;++i) {
        auto e=events[i];
        if (e.kind==1) { panX+=e.x; panY+=e.y; }
        if (e.kind==2) zoom=std::clamp(zoom*e.x,.25f,4.f);
        if (e.kind==3) { zoom=1; panX=panY=yaw=0; }
        if (e.kind==4) yaw+=e.x;
        if (e.kind==5) showMap=!showMap;
    }
    pending=0;
    auto lock=device->HoldLock();
    NativeDevice::QueueContext queue;
    device->native->BindQueueContext(queue);
    device->Clear(true,true,0xff142035);
    auto& state=device->state;
    state.Begin();
    state.SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE);
    state.SetSamplerState(0,D3DSAMP_ADDRESSU,D3DTADDRESS_CLAMP);
    state.SetSamplerState(1,D3DSAMP_ADDRESSU,D3DTADDRESS_CLAMP);
    if (!textures.empty()) {
        const float side=std::min(width,height)*.75f*zoom;
        const float cx=width*.5f+panX,cy=height*.5f+panY;
        auto& actor=textures[size_t(std::fmod(std::floor(time/period),frameCount))];
        auto& diffuse=textures[frameCount];
        const float depth=showMap ? scene.draw(*device,width,height,panX,panY,zoom,yaw,time) : .5f;
        const float scale=side/(showMap ? 48 : 12);
        Command list[]={quad(diffuse,cx-side/2,cy-side/2,side),
                        quad(actor,cx+actor.x*scale,cy+actor.y*scale,actor.gpu->width*scale)};
        state.SetRenderState(D3DRS_ZENABLE,FALSE);
        state.SetRenderState(D3DRS_ALPHABLENDENABLE,TRUE);
        state.SetRenderState(D3DRS_SRCBLEND,D3DBLEND_SRCALPHA);
        state.SetRenderState(D3DRS_DESTBLEND,D3DBLEND_INVSRCALPHA);
        auto draw=[&](size_t i,auto* v,unsigned nv,const uint16_t* indices,unsigned count) {
            state.SetTexture(0,list[i].texture.get());
            device->Draw(D3DPT_TRIANGLELIST,count/3,v,nv,sizeof(Vertex),indices,count,false);
        };
        if (showMap) {
            state.SetRenderState(D3DRS_ZENABLE,TRUE);
            state.SetRenderState(D3DRS_ZWRITEENABLE,FALSE);
            for (auto& vertex:list[1].vertices) vertex.z=depth;
            draw(1,list[1].vertices,4,list[1].indices,6);
            state.SetRenderState(D3DRS_ZWRITEENABLE,TRUE);
            state.SetRenderState(D3DRS_ZENABLE,FALSE);
            list[0]=quad(textures.back(),8,8,128);
            list[0].vertices[2].y=list[0].vertices[3].y=39.5f;
            draw(0,list[0].vertices,4,list[0].indices,6);
        } else QueueBatch::DrawRuns<Vertex>(2,[&](size_t i){return list+i;},
            [&](size_t i,size_t j){return list[i].texture==list[j].texture;},
            [&](size_t i){draw(i,list[i].vertices,4,list[i].indices,6);},
            [&](size_t i,auto& batch,unsigned){draw(i,batch.Vertices(),batch.VertexCount(),batch.Indices(),batch.IndexCount());});
    }
    state.End();
    return device->Present()==S_OK ? 0 : -2;
}

EM_JS(void, deliver_capture, (const uint32_t* pixels, unsigned w, unsigned h), {
    Module['capture'](HEAPU8.subarray(pixels,pixels+w*h*4),w,h);
});

int web_capture() {
    if (!device || textures.empty() || uint64_t(width)*height>16384u*1024u) return -1;
    auto pixels=device->ReadScene();
    if (pixels.size()!=size_t(width)*height) return -2;
    deliver_capture(pixels.data(),width,height);
    return 0;
}
uint32_t web_textures() { return textures.size(); }
uint32_t web_texture_bytes() {
    uint32_t total=0;
    for (const auto& t:textures) total+=4*t.gpu->width*t.gpu->height;
    return total;
}

int web_shutdown() {
    textures.clear(); device.reset();
    if (context) emscripten_webgl_destroy_context(context);
    scene={}; showMap=true;
    context=0; pending=0; panX=panY=yaw=0; zoom=1;
    return 0;
}
