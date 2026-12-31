#include <algorithm>
#include <array>
#include <bit>
#include <cassert>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <span>
#include "replay_layouts.inc"

static_assert(std::endian::native == std::endian::little);
static_assert(alignof(ReplayTaggedRecordHeader) == 1 && offsetof(ReplayTaggedRecordHeader, id) == 0 &&
              offsetof(ReplayTaggedRecordHeader, bytes) == 2);
static_assert(alignof(ReplayRecordHeader) == 1 && offsetof(ReplayRecordHeader, frame) == 0 &&
              offsetof(ReplayRecordHeader, tick) == 4 && offsetof(ReplayRecordHeader, bytes) == 8);
static_assert(alignof(ReplayStatusPacket) == 1 && offsetof(ReplayStatusPacket, id) == 0 &&
              offsetof(ReplayStatusPacket, status) == 2 && offsetof(ReplayStatusPacket, accountId) == 4 &&
              offsetof(ReplayStatusPacket, enabled) == 8 && offsetof(ReplayStatusPacket, remaining) == 9 &&
              offsetof(ReplayStatusPacket, total) == 13 && offsetof(ReplayStatusPacket, padding_0015) == 21);

using Byte = unsigned char;
using Input = std::span<const Byte>;

// Read fields individually: the two headers have nontrivial destructors.
void fields(ReplayTaggedRecordHeader& h, Input src) {
    std::memcpy(&h.id, src.data(), 2);
    std::memcpy(&h.bytes, src.data() + 2, 4);
}
void fields(ReplayRecordHeader& h, Input src) {
    std::memcpy(&h.frame, src.data(), 4);
    std::memcpy(&h.tick, src.data() + 4, 4);
    std::memcpy(&h.bytes, src.data() + 8, 2);
}
void fields(ReplayStatusPacket& h, Input src) {
    static_assert(std::is_trivially_copyable_v<ReplayStatusPacket>);
    std::memcpy(&h, src.data(), sizeof h);
}

template<class T>
bool decode(Input section, size_t offset, T& result, Input& payload) {
    if (offset > section.size() || sizeof(T) > section.size() - offset) return false;
    T value;
    fields(value, section.subspan(offset, sizeof(T)));
    offset += sizeof(T);
    size_t length = 0;
    if constexpr (requires { value.bytes; }) {
        if (value.bytes < 0) return false; // The tag's length is signed.
        length = value.bytes;
    }
    if constexpr (std::is_same_v<T, ReplayRecordHeader>) {
        if (length < 2) return false; // packet ID
    }
    if (length > section.size() - offset) return false;
    result = value;
    payload = section.subspan(offset, length);
    return true;
}

template<class T, size_t N>
void fixture(const Byte (&golden)[N], const T& expected) {
    // Independently populated upstream fields must produce the exact prefix.
    assert(std::memcmp(&expected, golden, sizeof(T)) == 0);
    std::array<Byte, N + 1> section{};
    std::copy_n(golden, N, section.begin() + 1);
    T decoded;
    Input payload;
    for (size_t n = 0; n < section.size(); ++n)
        assert(!decode(Input(section).first(n), 1, decoded, payload));
    assert(!decode(section, SIZE_MAX, decoded, payload));
    assert(decode(section, 1, decoded, payload));
    assert(std::memcmp(&expected, &decoded, sizeof(T)) == 0);
    assert(std::ranges::equal(payload, Input(golden).subspan(sizeof(T))));
}

int main() {
    ReplayTaggedRecordHeader tag;
    tag.id = -2;
    tag.bytes = 3;
    fixture({0xfe,0xff, 3,0,0,0, 0xab,0xcd,0xef}, tag);
    ReplayRecordHeader record;
    record.frame = 0x12345678;
    record.tick = 0xffeeddcc;
    record.bytes = 2;
    fixture({0x78,0x56,0x34,0x12, 0xcc,0xdd,0xee,0xff, 2,0, 0x42,0x81}, record);
    ReplayStatusPacket status{0x1234,0x2a1,0x89abcdef,1,9999,10000,0x40506070,{1,2,3,4,5,6,7,8}};
    fixture({0x34,0x12, 0xa1,2, 0xef,0xcd,0xab,0x89, 1, 0x0f,0x27,0,0, 0x10,0x27,0,0,
             0x70,0x60,0x50,0x40, 1,2,3,4,5,6,7,8}, status);
    Input payload;
    const Byte overflow[]{1,0,0xff,0xff,0xff,0xff};
    assert(!decode(overflow, 0, tag, payload));
    const Byte shortId[]{0,0,0,0,0,0,0,0,1,0,0};
    assert(!decode(shortId, 0, record, payload));
    std::puts("Replay layouts: wasm32 golden bytes, bounds and overflow passed");
}
