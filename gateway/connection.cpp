#include "transport.h"
#include "Network/Packets/PacketId.h"
#include "Network/Packets/PacketLengths.h"
#include <algorithm>
#include <cstdint>

namespace controlled {
// This adapter is scoped to one worker stream. It doesn't perform game login.
class CConnection {
protected:
    CPacketQueue m_input, m_output;
    int Read(void*,int,unsigned char);
public:
    CConnection() { Reset(); }
    void Reset() { m_input.Init(Capacity); m_output.Init(Capacity); }
    int Pump() { return Receive(m_input); }
    int Write(const void* data,int bytes) {
        if (bytes<0 || bytes>Capacity-m_output.Pending()) return Failed;
        if (bytes) m_output.InsertData(bytes,data);
        return Flush(m_output);
    }
};
class CRagConnection final : public CConnection {
public:
    int GetPacketSize(int);
    bool ReadPacket(void*,unsigned short*);
    int Next(void* destination,unsigned capacity) {
        uint16_t id;
        if (!m_input.PeekData(2,&id)) return WouldBlock;
        auto entry=g_packetLengths.Lookup(id);
        if (entry.kind<0) return Failed;
        int size=GetPacketSize(id);
        if (entry.kind==0) {
            uint16_t header[2];
            if (!m_input.PeekData(4,header)) return WouldBlock;
            size=header[1];
            if (size<std::max(4,entry.length)) return Failed;
        }
        if (!destination || size<2 || size>Capacity || unsigned(size)>capacity) return Failed;
        unsigned short bytes;
        return ReadPacket(destination,&bytes) ? bytes : WouldBlock;
    }
};
#include "Parser.inc"

static CRagConnection connection;
extern "C" {
EMSCRIPTEN_KEEPALIVE void stream_reset() { connection.Reset(); }
EMSCRIPTEN_KEEPALIVE int stream_receive() { return connection.Pump(); }
EMSCRIPTEN_KEEPALIVE int stream_packet(void* data,unsigned capacity) { return connection.Next(data,capacity); }
EMSCRIPTEN_KEEPALIVE int stream_send(const void* data,int bytes) { return connection.Write(data,bytes); }
}
}
