#include <Archive/PakFile.h>
#include <Client/Application/Timer.h>
#include <Client/Application/ApplicationWindow.h>
#include <Utility/Timestamp.h>
#include <mmsystem.h>
#include <path_encoding.h>
#include <simulation_clock.h>
#include <bit>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <ctime>
#include <limits>

using namespace platform;
using namespace std::literals;

enum Small { one = 1 };
struct Natural { BYTE b; DWORD d; };
#pragma pack(push, 1)
struct Packed { BYTE b; DWORD d; };
#pragma pack(pop)
struct Bits { unsigned a : 3, b : 5, rest : 24; };
struct Object { int value; int get() const { return value; } };

void probe_abi() {
    static_assert(sizeof(POINTS)==4 && sizeof(RECT)==16 && sizeof(__time32_t)==4);
    static_assert(offsetof(TIMESTAMP_STRUCT, fraction)==12);
    unsigned char sample[]={1,2,3,4};
    assert(SecureZeroMemory(sample+1,2)==sample+1);
    assert(sample[0]==1 && !sample[1] && !sample[2] && sample[3]==4);
    CRITICAL_SECTION section;
    InitializeCriticalSection(&section);
    EnterCriticalSection(&section);
    assert(TryEnterCriticalSection(&section));
    LeaveCriticalSection(&section);
    LeaveCriticalSection(&section);
    DeleteCriticalSection(&section);
    static_assert(sizeof(void*) == 4 && sizeof(HANDLE) == 4 && sizeof(WPARAM) == 4);
    static_assert(sizeof(WCHAR) == 2 && sizeof(wchar_t) == 4 && sizeof(long) == 4);
    static_assert(std::numeric_limits<char>::is_signed && sizeof(Small) == 4);
    static_assert(sizeof(bool) == 1 && sizeof(BOOL) == 4 && sizeof(RECT) == 16);
    static_assert(sizeof(Natural) == 8 && offsetof(Natural, d) == 4);
    static_assert(sizeof(Packed) == 5 && offsetof(Packed, d) == 1);
    static_assert(sizeof(time_t) == 8 && sizeof(long double) == 16);
    static_assert(sizeof(&Object::value) == 4 && sizeof(&Object::get) == 8);
    Object object{42};
    auto member = &Object::get;
    assert((object.*member)() == 42);
    assert(std::bit_cast<DWORD>(Bits{5, 17, 0xabcdef}) == 0xabcdef8d);
    alignas(DWORD) const BYTE bytes[] = {0, 0x78, 0x56, 0x34, 0x12};
    DWORD value;
    std::memcpy(&value, bytes + 1, sizeof value);
    assert(value == 0x12345678);
    assert(std::nearbyint(2.5) == 2 && std::nearbyint(-3.5) == -4);
    std::printf("wasm32 ABI: wchar=%zu time=%zu long double=%zu member function=%zu\n",
                sizeof(wchar_t), sizeof(time_t), sizeof(long double), sizeof(member));
}

void paths() {
    constexpr auto wide = u"data/한글/é/\U0001f600.txt"sv;
    constexpr auto utf8 = "data/한글/é/\U0001f600.txt"sv;
    assert(utf8_to_utf16(utf8) == wide && utf16_to_utf8(wide) == utf8);
    assert(!utf8_to_cp949(utf8));
    constexpr auto legacy = "data\\\xc7\xd1\xb1\xdb\\\x81\x41.txt"sv;
    constexpr auto korean = "data\\한글\\갂.txt"sv;
    auto owned = cp949_to_utf8(std::string(legacy));
    assert(owned == korean && utf8_to_cp949(*owned) == legacy);
    for (auto bad : {"x\0y"sv, "\x80"sv, "\xc0\xaf"sv, "\xc2"sv, "\xe0\x80\xaf"sv,
                     "\xed\xa0\x80"sv, "\xf0\x80\x80\x80"sv, "\xf4\x90\x80\x80"sv,
                     "\xe1/\x80"sv, "\xff"sv}) {
        assert(!utf8_to_utf16(bad) && !utf8_to_cp949(bad));
    }
    for (auto bad : {u"x\0y"sv, u"\xd800"sv, u"\xdc00"sv, u"\xdbff/"sv})
        assert(!utf16_to_utf8(bad));
    for (auto bad : {"x\0y"sv, "\x80"sv, "\x81"sv, "\x81/"sv, "\x81\x5c"sv, "\xfe\xfe"sv})
        assert(!cp949_to_utf8(bad));
    unsigned valid = 0;
    for (unsigned pair = 0x8000; pair <= 0xffff; ++pair) {
        const char bytes[]{static_cast<char>(pair >> 8), static_cast<char>(pair)};
        const std::string_view input(bytes, 2);
        if (auto decoded = cp949_to_utf8(input)) {
            assert(utf8_to_cp949(*decoded) == input);
            ++valid;
        }
    }
    assert(valid == 17048);
}

void clocks() {
    SimulationClock clock(10, UINT32_MAX - 1);
    assert(clock.sample(10.75) == UINT32_MAX - 1);
    assert(clock.sample(12) == 0);
    clock.pause(15);
    clock.pause(20);
    assert(clock.sample(5000) == 3);
    clock.resume(6000);
    clock.resume(6010);
    assert(clock.sample(6011) == 14);
    assert(clock.sample(1) == 14 && clock.sample(2) == 15);
    assert(clock.sample(NAN) == 15 && clock.sample(60000) == 115);
    assert(clock.sample(60001) == 116);
    pause_simulation();
    const DWORD frozen = timeGetTime();
    assert(frozen > 15'000); // The game subtracts its longest cache delay from the time.
    InitTimer(50);
    assert(GetSkipFrameCount() == 0);
    g_frameskip = 0;
    assert(GetSkipFrameCount() == 1);
    assert(unix_ms() > 1'600'000'000'000 && GetTickCount() == frozen);
    resume_simulation();
}

int main() {
    probe_abi();
    paths();
    clocks();
    std::puts("Platform contracts passed");
}
