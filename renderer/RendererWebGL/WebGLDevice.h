#pragma once
#pragma clang diagnostic push
#pragma clang diagnostic ignored "-Wignored-attributes"
#include <NativeDevice.h>
#pragma clang diagnostic pop

// The caller keeps a WebGL2 context current (non-MSAA, alpha disabled).
// Call Initialize again after context restoration, then redraw dynamic targets.
// Begin each queue following external GL work with BindQueueContext.
// Native surface words are top-down 0xAARRGGBB; upload pitch counts pixels.
std::unique_ptr<NativeDevice> MakeWebGLDevice();
