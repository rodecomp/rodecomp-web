// RenderLayer for the browser. The programs, callbacks and helpers are the desktop plugin's own sources. This file
// attaches them to the WebGL renderer, through RendererCore's native world callbacks (RendererCore/NativeWorld.h).
//
// The scene and its depth are textures whose first row is the top of the screen. Effects are written for Direct3D, and
// RenderLayer's compiler flips their vertical axis for OpenGL, so both agree. Everything runs on the game's one thread.
//
// The renderer keeps an effect's state until it draws again itself. A run of draws by one effect, such as the cells of
// a lake, therefore binds its state once (RenderLayerDraw::bound).
#include "Device.h"
#include "Layer.h"
#include "RoPlugin.h"
#include <RendererCore/NativeWorld.h>
#include <effect_codegen.hpp>
#include <algorithm>
#include <cstring>
#include <deque>
#include <string>

extern "C" bool RendererCore_SetNativeWorld(const NativeWorldLayer*);
extern "C" unsigned RendererCore_NativeApi();
extern void (*webFinishEffects)(); // The renderer calls it before it replaces an effect's state.
extern "C" unsigned RendererCore_DrawingSequence();
extern "C" bool RendererCore_NativeTexture(const void*,std::uint64_t*,std::uint64_t*,unsigned*,unsigned*);

// This device takes GLSL only.
reshadefx::codegen* reshadefx::create_codegen_dxbc(unsigned,bool,bool,int) { return nullptr; }
reshadefx::codegen* reshadefx::create_codegen_spirv(bool,bool,bool,bool,bool) { return nullptr; }

namespace renderlayer {
namespace {
using namespace reshade::api;

const RoHostApi* host;
device* current;
std::uint64_t generation; // Of the renderer's context.
webgl::Resource scene,sceneDepth;
resource nothing; // Reads as zero, for textures an effect leaves out.
unsigned published[4];
std::uint64_t boundIn; // The renderer's state when an effect last drew.
struct Prepared { std::string source,technique; bool named; HMODULE owner; };
std::deque<Prepared> prepared;

void releaseAll() {
    if (!current) return;
    ReleaseDevice(current);
    if (nothing!=0) current->destroy_resource(nothing);
    nothing={};
    webgl::destroyDevice(current);
    current=nullptr;
    scene={};
    sceneDepth={};
    // The renderer checks for errors after its own calls.
    while (glGetError()!=GL_NO_ERROR) {}
}

bool attach(const NativeWorldContext& context) {
    if (!current || generation!=context.device) {
        releaseAll();
        current=webgl::makeDevice();
        generation=context.device;
        const std::uint32_t zero=0;
        const subresource_data data{const_cast<std::uint32_t*>(&zero),4,4};
        if (!current->create_resource(resource_desc(1,1,1,1,format::r8g8b8a8_unorm,1,memory_heap::default_,resource_usage::shader_resource),
                                      &data,resource_usage::shader_resource,&nothing)) return false;
        host->Log("%s: effects draw with WebGL",kName);
    }
    const webgl::Resource color{static_cast<GLuint>(context.scene),GL_TEXTURE_2D,format::r8g8b8a8_unorm,context.width,context.height};
    if (scene.name!=color.name || scene.width!=color.width || scene.height!=color.height || sceneDepth.name!=context.depth) {
        webgl::forget(current,scene);
        webgl::forget(current,sceneDepth);
        scene=color;
        sceneDepth=color;
        sceneDepth.name=static_cast<GLuint>(context.depth);
        sceneDepth.kind=format::d24_unorm_s8_uint;
    }
    return true;
}

bool begin(const RenderLayerFrame&) { return true; }
void end(const RenderLayerFrame&) {}
bool copyTarget(const RenderLayerFrame& frame,resource destination,const subresource_box* box) {
    // The copy binds its own framebuffer, so the next draw binds its pass again.
    webgl::invalidate(current);
    return CopyTargetCommon(frame,destination,box);
}
resource_view readDepth(const RenderLayerFrame&) { return webgl::viewOf(sceneDepth); }
bool draw(const RenderLayerFrame&,const void* vertices,unsigned count,unsigned stride) {
    webgl::drawOnce(current,vertices,count,stride);
    return true;
}
resource_view worldDepth(const RenderLayerFrame&,format& kind) {
    kind=sceneDepth.kind;
    return webgl::viewOf(sceneDepth);
}
void clear(const RenderLayerFrame& frame,RenderLayerTarget& target,const float color[4],float depth) { ClearCommon(frame,target,color,depth); }
resource_view gameTexture(const RenderLayerFrame&,const void* texture) {
    std::uint64_t image,view;
    unsigned width,height;
    return RendererCore_NativeTexture(texture,&image,&view,&width,&height) ? webgl::gameView(view) : resource_view{0};
}
bool upload(const RenderLayerFrame& frame,RenderLayerBuffer& buffer,const void* data,size_t bytes) {
    // WebGL keeps the old contents until the draws that use them are done.
    if (buffer.buffer!=0) frame.device->destroy_resource(buffer.buffer);
    buffer={};
    if (!bytes) return true;
    const subresource_data initial{const_cast<void*>(data)};
    if (!frame.device->create_resource(resource_desc(bytes,memory_heap::default_,resource_usage::vertex_buffer),&initial,resource_usage::vertex_buffer,&buffer.buffer)) return false;
    buffer.size=bytes;
    return true;
}
bool updateTexture(const RenderLayerFrame& frame,resource texture,const void* data,unsigned rowPitch,unsigned slicePitch) {
    frame.device->update_texture_region({const_cast<void*>(data),rowPitch,slicePitch},texture,0,nullptr);
    return true;
}

RenderLayerBackend backend=[] {
    RenderLayerBackend result{};
    result.beginCallback=begin;
    result.endCallback=end;
    result.copyTarget=copyTarget;
    result.readDepth=readDepth;
    result.draw=draw;
    result.worldDepth=worldDepth;
    result.clear=clear;
    result.gameTexture=gameTexture;
    result.upload=upload;
    result.updateTexture=updateTexture;
    return result;
}();

RenderLayerFrame frameOf(const NativeWorldContext& context) {
    const unsigned index=published[RendererCore_DrawingSequence()%4];
    SetDrawing(index);
    backend.nullTexture={nothing.handle};
    return {current,webgl::commands(current),webgl::viewOf(scene),webgl::handleOf(scene),scene.kind,context.width,context.height,&backend,&context,index};
}

// Compiles one program that an effect named at its start, so that it is ready when the effect first draws.
void prepareNext() {
    const Prepared next=std::move(prepared.front());
    prepared.pop_front();
    std::string errors;
    const auto codegen=Generate(device_api::opengl,next.source.c_str(),errors);
    const auto* technique=codegen ? ChooseTechnique(codegen->module(),next.named ? next.technique.c_str() : nullptr) : nullptr;
    if (!technique) return; // The effect gets the errors when it creates the program.
    for (const auto& pass:technique->passes) {
        std::string vertex,pixel,listing;
        if (codegen->assemble_code_for_entry_point(pass.vs_entry_point,vertex,listing,errors) &&
            codegen->assemble_code_for_entry_point(pass.ps_entry_point,pixel,listing,errors)) webgl::prepare(current,vertex,pixel);
    }
}

void onWorld(const NativeWorldContext& context,void*) {
    if (HasWorldCallbacks() && attach(context)) RunWorldCallbacks(frameOf(context));
}
void onStage(const NativeWorldContext& context,unsigned stage,void*) {
    if (!attach(context)) return;
    if (!prepared.empty()) prepareNext();
    if (HasStageCallbacks()) RunStageCallbacks(frameOf(context),static_cast<RenderLayerStage>(stage));
}
bool wanted(const void* command,void*) {
    SetDrawing(published[RendererCore_DrawingSequence()%4]);
    return HasDrawCallbacks() && WantsDraw(command);
}
bool onDraw(const NativeWorldContext& context,const NativeWorldDraw& draw,void*) {
    // The renderer has just asked wanted() about this command.
    if (!attach(context)) return false;
    const auto frame=frameOf(context);
    RenderLayerDraw args{&frame,draw.command,webgl::gameView(draw.textureView),draw.continued,draw.continued && boundIn==context.queue,0,255};
    AlphaRange(draw.alphaTest,draw.alphaFunction,draw.alphaReference,args.alphaMin,args.alphaMax);
    boundIn=context.queue;
    return RunDrawCallbacks(args);
}
void onPublish(unsigned sequence,void*) { published[sequence%4]=Publish(); }
bool demand(unsigned sequence,unsigned stage) {
    const unsigned index=published[sequence%4];
    return stage==3 ? DrawsIn(index) : (stage==0 && !prepared.empty()) || NeedsPass(index,stage);
}
void release(void*) { releaseAll(); }
}

// There is only one renderer here.
bool Active() { return RendererCore_NativeApi()==NativeWorldApi_OpenGL; }
resource_view WorldDepthDX9() { return {0}; }
bool CreateFarTargetDX12(device*,const resource_desc&,resource_usage,resource*) { return false; }
void ForgetVertexBinding() {}
// WebGL keeps what the GPU still uses, so there is nothing to wait for.
void QuiesceOpenGL(DeviceVisit visit,void* user) { if (current) visit(current,user); }
void QuiesceDX9(DeviceVisit,void*) {}
void QuiesceDX12(DeviceVisit,void*) {}
void QuiesceVulkan(DeviceVisit,void*) {}
void ForgetPrepared(HMODULE owner) { std::erase_if(prepared,[owner](const Prepared& item) { return item.owner==owner; }); }
}

void RenderLayer_PrepareProgram(const char* source,const char* technique) {
    if (source) renderlayer::prepared.push_back({source,technique ? technique : "",technique!=nullptr,renderlayer::Caller(nullptr)});
}
// Only Direct3D 12 can hand out the picture itself; as on the desktop's OpenGL, effects then read a copy.
reshade::api::resource_view RenderLayer_ExchangeScene(const RenderLayerFrame&) { return {0}; }

RO_PLUGIN_EXPORT bool RoPlugin_Init(const RoHostApi* api) {
    using namespace renderlayer;
    host=api;
    webgl::setLog(api->Log);
    webFinishEffects=[] { if (current) webgl::flush(current); };
    static constexpr NativeWorldLayer layer{onWorld,onStage,onDraw,wanted,onPublish,demand,nullptr,nullptr,release};
    return RendererCore_SetNativeWorld(&layer);
}
