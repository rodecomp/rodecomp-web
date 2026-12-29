#pragma once

class CRenderSystemBase;

namespace web {
// The shared game renderer on the worker's current WebGL 2 context. The caller owns it.
CRenderSystemBase* makeRenderSystem();
}
