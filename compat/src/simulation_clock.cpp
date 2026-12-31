#include <simulation_clock.h>
#include <timeapi.h>
#include <emscripten/emscripten.h>
#include <algorithm>
#include <chrono>
#include <cmath>

namespace platform {
DWORD SimulationClock::sample(double now_ms) {
    if (paused_ || !std::isfinite(now_ms)) return ticks_;
    fraction_ += std::clamp(now_ms - previous_, 0.0, 100.0);
    previous_ = now_ms;
    const auto elapsed = static_cast<DWORD>(fraction_);
    fraction_ -= elapsed;
    ticks_ += elapsed;
    return ticks_;
}

void SimulationClock::pause(double now_ms) {
    sample(now_ms);
    paused_ = true;
}

void SimulationClock::resume(double now_ms) {
    if (!paused_ || !std::isfinite(now_ms)) return;
    previous_ = now_ms;
    paused_ = false;
}

static SimulationClock& simulation() {
    // Windows counts from the start of the PC, so the game subtracts delays from the time without a check. From zero,
    // that wraps in the first seconds, and the sprite atlas then takes every slot for an expired one.
    static SimulationClock clock(emscripten_get_now(),60'000);
    return clock;
}
void pause_simulation() { simulation().pause(emscripten_get_now()); }
void resume_simulation() { simulation().resume(emscripten_get_now()); }
std::int64_t unix_ms() {
    using namespace std::chrono;
    return duration_cast<milliseconds>(system_clock::now().time_since_epoch()).count();
}
}
DWORD GetTickCount() { return platform::simulation().sample(emscripten_get_now()); }
DWORD timeGetTime() { return GetTickCount(); }

// CSchedule stores monotonic timestamps in 100 ns units. Extend the worker
// clock across its 32-bit wrap without allowing a wall-clock correction.
extern "C" long long _Xtime_get_ticks() {
    static DWORD previous=0;
    static std::uint64_t elapsed=0;
    const DWORD now=GetTickCount();
    elapsed+=static_cast<DWORD>(now-previous);
    previous=now;
    return static_cast<long long>(elapsed*10000);
}
