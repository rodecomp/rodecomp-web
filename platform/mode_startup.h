#pragma once
#include "mode_platform.h"
#include <emscripten.h>

// Windows calls used by the launcher's manager startup and shutdown.
using LONGLONG = std::int64_t;
inline BOOL QueryPerformanceFrequency(LARGE_INTEGER* output) {
    output->QuadPart=1000000;
    return TRUE;
}
inline BOOL QueryPerformanceCounter(LARGE_INTEGER* output) {
    output->QuadPart=static_cast<LONGLONG>(emscripten_get_now()*1000); // In QueryPerformanceFrequency's microseconds.
    return TRUE;
}
inline void Sleep(DWORD milliseconds) { emscripten_sleep(milliseconds); }
constexpr UINT WM_MOUSEWHEEL=0x20a;
constexpr int WHEEL_DELTA=120;

// The client has one thread and no protector. Thread queries fail, so the native
// protection check reports an unprotected process.
constexpr DWORD WAIT_TIMEOUT=258, WAIT_FAILED=0xffffffff;
inline DWORD WaitForSingleObject(HANDLE,DWORD) { return WAIT_FAILED; }
inline DWORD ResumeThread(HANDLE) { return 0xffffffff; }
inline DWORD GetCurrentThreadId() { return 1; }
