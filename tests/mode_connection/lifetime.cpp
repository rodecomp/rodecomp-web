#include "Network/Connection/Connection.h"
#include "Contents/InstantVar.h"
#include <cassert>
#include <cstring>
#include <emscripten.h>

// Standalone owner for the real option container (GameObject.cpp fn destructor).
CInstantVar::~CInstantVar() = default;
CInstantVar& ModeSessionOptions() {
    static CInstantVar options;
    return options;
}

struct QueueProbe : CRagConnection {
    void exercise(const ConnectionEndpoint& endpoint) {
        assert(Connect(endpoint));
        UpdateStatus();
        assert(!Status());
        SetBlock(1);
        m_pending.InsertData(2,"xy");
        SetBlock(0);
        assert(!m_pending.Pending() && m_output.Pending()==2);
        assert(!std::memcmp(m_output.Data(),"xy",2));
        m_pending.InsertData(1,"z");
        ResetDeferred();
        assert(!m_pending.Pending());
        m_status = 1;
        m_input.InsertData(1, "i");
        m_output.InsertData(1, "o");
        m_pending.InsertData(1, "p");
        Close();
        assert(!Status() && NativeSocket() == INVALID_SOCKET);
        assert(!m_output.Pending() && !m_pending.Pending());
        assert(m_input.Pending() == 1 && *m_input.Data() == 'i');
        assert(Connect(endpoint));
        assert(!m_input.Pending());
        Close();
    }
};

extern "C" EMSCRIPTEN_KEEPALIVE void exercise_connection() {
    ConnectionEndpoint endpoint{"127.0.0.1", 6900, ""};
    auto& connection = GetRagConnection();
    assert(!connection.m_replayMode && connection.NativeSocket() == INVALID_SOCKET);
    assert(!connection.Connect(endpoint));
    auto& options = ModeSessionOptions().Values();
    options[5] = 77;
    connection.Close();
    assert(options.at(5) == 0);
    assert(connection.Connect(endpoint));
    options[5] = 42;
    options[6] = 17;
    assert(&connection == &GetRagConnection());
    QueueProbe other;
    assert(other.Connect(endpoint));
    connection.UpdateStatus();
    assert(connection.Status()==1 && !connection.Flush());
    connection.Close();
    assert(options.at(5) == 0 && options.at(6) == 17);
    EM_ASM({ if (Module.gameStream.state !== 'connecting') throw Error('stale close'); });
    other.Close();
    other.exercise(endpoint);
    connection.Close();
}
