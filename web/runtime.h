#pragma once
#include <cstdint>

// One owner, non-reentrant. Zero on success, -1 invalid state/input, -2 GPU
// failure, -3 decode failure. Pointers borrowed for one call, lengths in bytes.
// Time in monotonic milliseconds, coordinates and sizes in framebuffer pixels.
extern "C" {
int web_init(uint32_t width, uint32_t height);
int web_resize(uint32_t width, uint32_t height);
int web_load(const uint8_t* bitmap, uint32_t nb, const uint8_t* sprite, uint32_t ns,
             const uint8_t* action, uint32_t na, const uint8_t* rsw, uint32_t nr,
             const uint8_t* model, uint32_t nm, const uint8_t* ground, uint32_t ng,
             const uint8_t* terrain, uint32_t nt, const uint8_t* label, uint32_t nl);
// 1 relative pan, 2 zoom by multiplier x, 3 reset, 4 yaw, 5 toggle map. At most 128 pending.
int web_enqueue_event(uint32_t kind, float x, float y);
int web_step(double time);
// Capture only on user request. Borrow the top-down ARGB buffer during the callback.
int web_capture();
uint32_t web_textures();
uint32_t web_texture_bytes();
int web_shutdown();
}
