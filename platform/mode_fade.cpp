#include "Client/Mode/CMode.h"
#include "Client/Mode/ModeFade.h"
#include <emscripten.h>
#include <timeapi.h>


// The shell composites over the last presented canvas, rather than copying and
// restoring a GPU surface on every tick. Resume the original caller only once.
EM_ASYNC_JS(unsigned, await_mode_fade, (int logo), {
    const started = performance.now();
    await Module['fadeMode'](!!logo);
    return Math.max(255, Math.floor(performance.now()-started));
});

std::uint32_t CMode::FadeOutMode(int showLogo) {
    g_modeFadeTick=timeGetTime();
    return await_mode_fade(showLogo);
}
