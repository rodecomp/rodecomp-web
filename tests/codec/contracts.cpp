#include "platform/codec/Decode.h"
#include <cassert>
#include <fstream>
#include <iterator>
#include <stdexcept>

using Data = std::vector<std::uint8_t>;
Data load(const char* path) {
    std::ifstream input(path, std::ios::binary);
    assert(input);
    return {std::istreambuf_iterator<char>(input), {}};
}
void rejects(auto decode) {
    try { decode(); } catch (const std::runtime_error&) { return; }
    assert(false && "invalid asset accepted");
}
int main() {
    auto bmp = load("corners.bmp"), spr = load("probe.spr"), act = load("probe.act");
    auto bitmap = web::DecodeBitmap(bmp);
    assert(bitmap.width == 2 && bitmap.height == 2);
    assert(bitmap.rgba == Data({255,0,0,255, 0,255,0,255, 0,0,255,255, 255,255,255,255}));
    for (auto index : {0, 10, 18, 22, 28, 30, 34}) {
        bmp[index] ^= 255;
        rejects([&]{ web::DecodeBitmap(bmp); });
        bmp[index] ^= 255;
    }
    bmp.pop_back();
    rejects([&]{ web::DecodeBitmap(bmp); });
    auto decode = [&]{ web::DecodeActor(spr, act); };
    for (auto index : {0, 2, 4, 6, 8, 10, 28}) {
        spr[index] ^= 255;
        rejects(decode);
        spr[index] ^= 255;
    }
    for (auto index : {0, 2, 4, 16, 52, 64, 76, 92, 100, 104, 196, 203}) {
        act[index] ^= 255;
        rejects(decode);
        act[index] ^= 255;
    }
    float speed;
    auto actor = web::DecodeActor(spr, act, speed);
    assert(actor.size() == 2 && speed * 25 == 100);
    spr.pop_back();
    rejects(decode);
    spr.push_back(0);
    act.pop_back();
    rejects(decode);
    Data{}.swap(spr);
    Data{}.swap(act);
    for (int i = 0; i < 2; ++i) {
        auto& frame = actor[i];
        assert(frame.width == 4 && frame.height == 4 && frame.x == i-2 && frame.y == -2);
        assert(frame.rgba.size() == 64);
        for (int p = 0; p < 16; ++p) {
            bool visible = p%4 == 0 || p%4 == p/4;
            for (int c = 0; c < 4; ++c)
                assert(frame.rgba[4*p+c] == (visible && (c == i || c == 3) ? 255 : 0));
        }
    }
}
