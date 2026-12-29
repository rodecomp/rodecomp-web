#pragma once
#include "Bridge.h"

// A command holds its own reference until synchronous queue consumption. The
// owner drains the queue and clears scene references before driver shutdown.
using TextureRef = std::shared_ptr<GpuResource>;
inline TextureRef allocateTexture(RenderDevice& owner, UINT width, UINT height, bool target=false) {
    auto* resource = owner.AllocateTexture(width, height, target);
    if (!resource) return {};
    return TextureRef(resource, [&owner](GpuResource* item) { owner.RetireTexture(nullptr, item); });
}
