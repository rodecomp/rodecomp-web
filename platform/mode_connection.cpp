#include "Network/Connection/Connection.h"
#include "Contents/InstantVar.h"
#include <emscripten.h>
#include <timeapi.h>
#include "Network/Packets/PacketId.h"
#include "Network/Packets/PacketLengths.h"
#include "../gateway/transport.h"
#include "Parser.inc"

EM_JS(int, owns_mode_stream, (unsigned generation), {
    const stream=Module['gameStream'];
    return !!stream && stream.generation===generation;
});

bool CConnection::Receive() {
    if (m_socket==INVALID_SOCKET || !owns_mode_stream(m_socket)) return false;
    const int result=controlled::Receive(m_input);
    return result>=0 || result==controlled::Connecting;
}

bool CConnection::Flush() {
    if (m_socket==INVALID_SOCKET || !owns_mode_stream(m_socket)) return false;
    if (m_sendDeadline && static_cast<std::int32_t>(timeGetTime()-m_sendDeadline)<=0) return true;
    const int result=controlled::Flush(m_output);
    return result>=0 || result==controlled::Connecting;
}

bool CConnection::Update() {
    return m_socket==INVALID_SOCKET || (Receive() && Flush());
}

void CConnection::UpdateStatus() {
    if (m_socket!=INVALID_SOCKET) m_status=Update()?0:1;
}

void CConnection::ResetDeferred() { m_pending.Init(controlled::Capacity); }

void CConnection::SetBlock(unsigned char value) {
    m_deferred=value;
    if (value) return;
    const int bytes=m_pending.Pending();
    if (!bytes) return;
    if (bytes>controlled::Capacity-m_output.Pending()) {
        Close();
        m_status=1;
        return;
    }
    m_output.InsertData(bytes,m_pending.Data());
    m_pending.RemoveData(bytes);
    if (!Flush()) m_status=1;
}

// The session owner must return g_session.m_options. Never substitute a second map.
extern CInstantVar& ModeSessionOptions();

// Only the trusted controller can issue a route. Never construct a URL from a
// game packet. Like nonblocking Winsock, connecting is not yet a completed login.
EM_JS(int, begin_mode_stream, (const char* address, int port, const char* overrideAddress), {
    const stream = Module['gameStream'];
    const grant = Module['takeGameRoute'];
    if (!stream || typeof grant !== 'function') return -1;
    const route = grant(UTF8ToString(address, 16), port, UTF8ToString(overrideAddress, 129));
    if (typeof route !== 'string' || !/^[A-Za-z0-9_-]{32}$/.test(route)) return -1;
    const generation = stream.connect(route);
    if (stream.state !== 'connecting' && stream.state !== 'open') return -1;
    return generation;
});

EM_JS(void, close_mode_stream, (unsigned generation), {
    const stream = Module['gameStream'];
    if (stream.generation === generation) stream.close();
});

CConnection::CConnection() : m_socket(INVALID_SOCKET), m_address{}, m_deferred(0), m_sendDeadline(0), m_status(0) {
    ResetQueue();
}
CConnection::~CConnection() = default;
CRagConnection::CRagConnection() : m_replayMode(0) {}
CRagConnection::~CRagConnection() = default;

CRagConnection& GetRagConnection() {
    static CRagConnection connection;
    return connection;
}

void CConnection::ResetQueue() {
    m_input.Init(0xA000);
    m_output.Init(0xA000);
    m_pending.Init(0xA000);
}

int CConnection::Status() const { return m_status; }
void CConnection::Prepend(int bytes,const void* data) { m_input.Prepend(bytes,data); }

bool CConnection::Connect(const ConnectionEndpoint& endpoint) {
    if (m_socket != INVALID_SOCKET) Close();
    m_deferred = 0;
    m_sendDeadline = 0;
    ResetQueue();
    m_socket = begin_mode_stream(endpoint.address, endpoint.port, endpoint.overrideAddress);
    if (m_socket == INVALID_SOCKET) return false;
    m_status = 0;
    return true;
}

void CConnection::Close() {
    if (m_socket != INVALID_SOCKET) {
        close_mode_stream(m_socket);
        m_socket = INVALID_SOCKET;
        // fn_20390 preserves unread input until the next handoff.
        m_output.Init(0xA000);
        m_pending.Init(0xA000);
    }
    m_status = 0;
    ModeSessionOptions().Values()[5] = 0;
}
