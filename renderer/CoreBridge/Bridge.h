#pragma once
#include "RendererWebGL/WebGLDevice.h"
#include <RendererCore/RenderDevice.h>

// WrapNativeDevice takes ownership. Retire allocated textures before destroying
// the wrapper, with its WebGL context still current.
inline std::unique_ptr<RenderDevice> MakeWebGLRenderer() {
    return std::unique_ptr<RenderDevice>(WrapNativeDevice(MakeWebGLDevice().release()));
}
