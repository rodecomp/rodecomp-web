#include "Utility/Text/HexString.h"
#include "Render/Device/RenderBackends.h"
#ifdef CLIENT_PROBE
#include "Network/Connection/PacketQueue.h"
#endif
#include <cstdlib>
#include <cstring>

extern "C" int parse_probe() {
    return ParseHexString("0xaB09");
}

extern "C" int backend_probe() {
    const auto list = EnumerateRenderBackends();
    if (list.size() != 2 || list[0].name != "DirectX 7" || list[1].name != "DirectX 9") return -1;
    return list[0].identity * 10 + list[1].identity;
}

#ifdef CLIENT_PROBE
extern "C" int queue_probe() {
    CPacketQueue queue;
    queue.Init(4);
    queue.InsertData(3, "abc");
    char data[5] = {};
    if (queue.GetData(4, data) || queue.GetSize() != 3) return -1;
    if (!queue.GetData(2, data) || std::memcmp(data, "ab", 2)) return -2;
    queue.InsertData(3, "def");
    if (!queue.PeekData(4, data) || std::memcmp(data, "cdef", 4)) return -3;
    queue.Prepend(1, "b");
    if (!queue.GetData(5, data) || std::memcmp(data, "bcdef", 5)) return -4;
    return queue.GetSize();
}
#endif

extern "C" int allocation_probe(unsigned size) {
    if (!size) return -1;
    auto* data = static_cast<volatile unsigned char*>(std::malloc(size));
    if (!data) return -1;
    data[size - 1] = 37;
    const int value = data[size - 1];
    std::free(const_cast<unsigned char*>(data));
    return value;
}
