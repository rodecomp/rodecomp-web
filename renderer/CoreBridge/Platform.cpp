// RendererCore's Platform.h in the browser, and what its Windows files add to a frame: here each frame is drawn at once,
// so there is no render thread, no copied frames and no world snapshots.
#include <RendererCore/Renderer.h>
#include <RendererCore/FrameStats.h>
#include "Render/Textures/BitmapPixels.h"
#include "platform/mode_files.h"
#include "platform/mode_images.h"
#include <emscripten/html5_webgl.h>
#include <algorithm>
#include <vector>

namespace core {
// The canvas owns the size, in a window and in full screen.
bool SceneSize(HWND,bool,UINT& width,UINT& height) {
    int w=0, h=0;
    if (emscripten_webgl_get_drawing_buffer_size(emscripten_webgl_get_current_context(),&w,&h)!=EMSCRIPTEN_RESULT_SUCCESS) return false;
    width=w;
    height=h;
    return true;
}
bool Uncapped() { return false; }
void HoldPointer(HWND) {} // The page cannot keep the pointer in the canvas.
bool Optimized() { return true; }

std::FILE* CreatePicture(const char* filename) { return web::openFile(filename,"wb"); }
// The browser encodes the picture and hands the finished file to the user.
bool WriteJpeg(const char* filename,const std::uint32_t* pixels,UINT pitch,const RECT& area) {
    const LONG width=area.right-area.left, height=area.bottom-area.top;
    std::vector<std::uint32_t> image(static_cast<std::size_t>(width)*height);
    for (LONG y=0;y<height;++y)
        std::copy_n(pixels+static_cast<std::size_t>(area.top+y)*pitch+area.left,width,image.data()+static_cast<std::size_t>(y)*width);
    return web::saveScreenshot(filename,image.data(),width,height);
}

namespace {
// The DC of a worker is its BitmapPixels, as in platform/mode_text.cpp.
struct Picture final : Canvas {
    Picture(UINT width,UINT height) : memory(static_cast<std::size_t>(width)*height) {
        bitmap.width=width;
        bitmap.height=height;
        bitmap.dirty=false;
        bitmap.pixels=pixels=memory.data();
        dc=&bitmap;
    }
    std::vector<std::uint32_t> memory;
    BitmapPixels bitmap;
};
}
std::unique_ptr<Canvas> OpenCanvas(UINT width,UINT height) { return std::make_unique<Picture>(width,height); }
}

PluginRenderer* g_worldRenderer=nullptr;
bool g_fastGeometry=false;
BuildTotals g_build{};

PluginRenderer::PluginRenderer(RenderDevice& owner) : device(&owner) { g_worldRenderer=this; }
PluginRenderer::~PluginRenderer() { if (g_worldRenderer==this) g_worldRenderer=nullptr; }
bool PluginRenderer::DrawOnThread() { return false; }
void PluginRenderer::CaptureWorld(PluginFrameQueues& queues) { queues.opaqueRevision=0; queues.batchSprites=false; }
bool PluginRenderer::OpaqueCache(const PluginFrameQueues&,bool) { return false; }
void PluginRenderer::BeforePresent() {}
void PluginRenderer::PresentFrame() { device->Present(); }

void InvalidateWorldResources() {}
void WorldPublished() {}
extern "C" void RendererCore_DropWorldSnapshot() {}

QueueTimer::QueueTimer() : start(0),last(0) {}
QueueTimer::~QueueTimer() {}
void QueueTimer::Restart() {}
void QueueTimer::Sample(long long&) {}
