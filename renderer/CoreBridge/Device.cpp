// What RendererCore's device layer asks of the browser. The map viewer has only this part, the game also Platform.cpp.
#include <RendererCore/FrameStats.h>
#include <RendererCore/RenderDevice.h>
#include <emscripten.h>

StageTotals g_stages{0,0,0,0,0,0,0,RendererStageOther};
// The browser's own tools measure frames, so nothing reads these totals.
void TextureCreated(unsigned,unsigned) {}
void TextureRetired(unsigned,unsigned) {}
// Plugins stay for the whole game, so nothing has to know who registered what.
HMODULE CallerCore(void*) { return nullptr; }

long long core::Ticks() { return static_cast<long long>(emscripten_get_now()*1000); }
