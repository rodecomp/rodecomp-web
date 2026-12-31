// reshade::api on WebGL2, as far as effect plugins and RenderLayer's Program.cpp use it.
#pragma once
#include <reshade_api_device.hpp>
#include <GLES3/gl3.h>
#include <cstdint>
#include <string>

namespace webgl {
using namespace reshade::api;

// A resource and its views are one object: effects only use whole textures with one level.
struct Resource {
    GLuint name=0;
    GLenum target=GL_TEXTURE_2D;
    format kind=format::unknown;
    unsigned width=0, height=0, depth=1;
    std::uint64_t bytes=0; // Of a buffer.
};
// A texture of the game, which this layer only samples. Resources have even addresses.
inline resource_view gameView(std::uint64_t name) { return {name*2+1}; }
inline resource_view viewOf(Resource& item) { return {reinterpret_cast<std::uintptr_t>(&item)}; }
inline resource handleOf(Resource& item) { return {reinterpret_cast<std::uintptr_t>(&item)}; }

device* makeDevice();
void destroyDevice(device*);
command_list* commands(device*);
// Framebuffers made for this resource are deleted. Its owner calls this before the texture goes away.
void forget(device*,const Resource&);
// Draws vertices that are only needed once. Quads wait for the ones that follow, until flush or a change of state.
void drawOnce(device*,const void* vertices,unsigned count,unsigned stride);
void flush(device*);
// Something else was bound since the last call to the command list.
void invalidate(device*);
// Starts compiling the program of this pair of shaders, without waiting for it.
void prepare(device*,const std::string& vertex,const std::string& pixel);
void setLog(void (*log)(const char*,...));
}
