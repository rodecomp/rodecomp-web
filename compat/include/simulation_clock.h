#pragma once
#include <windows.h>

namespace platform {
// Single simulation worker. Rebase at lifecycle transitions, and bound a
// missed/throttled frame to 100 ms rather than replaying a background backlog.
class SimulationClock {
public:
    explicit SimulationClock(double now_ms, DWORD initial = 0)
        : previous_(now_ms), ticks_(initial) {}
    DWORD sample(double now_ms);
    void pause(double now_ms);
    void resume(double now_ms);
private:
    double previous_;
    double fraction_ = 0;
    DWORD ticks_;
    bool paused_ = false;
};
void pause_simulation();
void resume_simulation();
std::int64_t unix_ms();
}
