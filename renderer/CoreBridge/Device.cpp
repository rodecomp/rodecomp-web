// What RendererCore's device layer asks of the browser. The map viewer has only this part, the game also Platform.cpp.
#include <RendererCore/FrameStats.h>
#include <RendererCore/RenderDevice.h>
#include <emscripten.h>
#include <cstdarg>
#include <cstdio>

StageTotals g_stages{0,0,0,0,0,0,0,RendererStageOther};
// The browser's own tools measure frames, so nothing reads these totals.
void TextureCreated(unsigned,unsigned) {}
void TextureRetired(unsigned,unsigned) {}
// Plugins stay for the whole game, so nothing has to know who registered what.
HMODULE CallerCore(void*) { return nullptr; }

extern "C" RendererStage RendererCore_CurrentStage() { return g_stages.current; }
extern "C" bool RendererCore_Active() { return true; }
// Nothing here knows its owner, so only the settings that a single plugin makes are put back.
extern "C" void RendererCore_RemoveAll() { ForgetMagnificationOf(nullptr); }
void LogRenderer(const char* format,...) {
    va_list values;
    va_start(values,format);
    std::vprintf(format,values);
    va_end(values);
    std::putchar('\n');
}

long long core::Ticks() { return static_cast<long long>(emscripten_get_now()*1000); }
