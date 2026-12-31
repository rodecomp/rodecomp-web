#include "platform/mode_renderer.h"
#include "CoreBridge/Bridge.h"
#include "build/corebridge/RenderSystem.h"
#include "Render/DeviceContext/DCSurface.h"
#include "Render/DX7/RenderSystemDX7.h"
#include "Contents/Configuration/ServiceOptions.h"

// The desktop drivers define these settings; ServiceOptions fills them at startup.
int g_configuredFullscreen;
int g_configuredScreenWidth;
int g_configuredScreenHeight;
int g_configuredBitsPerPixel;
unsigned char g_multitexture = 1;

// The queues follow the DX9 renderer, so the game sees that backend.
CRenderSystemBase* web::makeRenderSystem() {
    return new PluginRenderSystem(RENDER_BACKEND_DX9,MakeWebGLRenderer().release());
}

// For the preview scenes that look at a window from close by: the canvas keeps its size and shows the picture larger.
bool webResizePicture(CRenderSystemBase& system,int width,int height) {
    auto& own=static_cast<PluginRenderSystem&>(system);
    return own.Resize(width,height,own.IsFullscreen())>=0;
}
