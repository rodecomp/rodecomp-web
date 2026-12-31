#include "Client/Mode/CMode.h"
#include "Client/Mode/ModeFade.h"
#include <emscripten.h>
#include <timeapi.h>


// The shell composites over the last presented canvas, rather than copying and
// restoring a GPU surface on every tick. Resume the original caller only once.
EM_ASYNC_JS(unsigned, await_mode_fade, (int logo,unsigned duration), {
    const started = performance.now();
    await Module['fadeMode'](!!logo,duration);
    return Math.max(duration, Math.floor(performance.now()-started));
});

unsigned fadePicture(int logo,unsigned duration) { return await_mode_fade(logo,duration); }

std::uint32_t CMode::FadeOutMode(int showLogo) {
    g_modeFadeTick=timeGetTime();
    return fadePicture(showLogo,255);
}
