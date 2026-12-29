// Stands in for the DirectX 7 device that desktop plugins watch for lost surfaces. The WebGL
// device refills its own textures after a context loss, so the client never calls this.
#pragma once

class DeviceOwnerDX7 {
public:
    int RestoreLostSurfaces();
    bool surfacesLost;
};
