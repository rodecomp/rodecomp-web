#include "mode_platform.h"
#include "Client/Mode/ModeMgr.h"
#include "Client/Mode/CGameMode.h"
#include "Client/Mode/ModeMessage.h"
#include "Contents/Configuration/ServiceConfiguration.h"
#include "Contents/Configuration/ServiceEnums.h"
#include "Contents/Configuration/ServiceOptions.h"
#include "Render/Textures/Surface.h"
#include "UI/GameSettings/TalkType.h"
#include "UI/Layout/SnapMgr.h"
#include "UI/Layout/SnapObject.h"
#include "UI/Lists/UIDropDownBox.h"
#include "UI/Party/MiniPartyWndAreaMgr.h"
#include "UI/Window/UIEnums.h"
#include "UI/Window/UIFrameWnd.h"
#include "UI/Window/UIWindowMgr.h"
#include <algorithm>
#include <new>

#include <exception>


#include "Contents/Actors/ActorEnums.h"
#include "Contents/Actors/GameActor.h"
#include "Contents/Actors/Pc.h"
#include "Contents/Effects/Core/EffectTypes.h"
#include "UI/Window/WindowId.h"
#include "UI/Status/UIBasicInfoWnd.h"
#include "UI/Text/UIBroadcastBalloon.h"
#include "Contents/World/World.h"
#include "UI/Text/UITransBalloonText.h"
#include "Contents/Messenger/MessengerWindows.h"
#include "UI/Window/ReplayChunkTag.h"
#include "Client/Replay/Replay.h"
#include <span>
#include <climits>
#include "WindowLifetime.inc"

namespace {
// Check the entire chunk stream before touching window state. Unknown records
// are length-delimited too, including those for windows that cannot be opened.
template<class Visitor>
int readSection(const std::vector<unsigned char>& data,int first,int last,Visitor visit) {
    if (data.size()>INT_MAX) return -1;
    std::span<const unsigned char> rest(data);
    bool started=false;
    while (rest.size()>=sizeof(ReplayTaggedRecordHeader)) {
        ReplayTaggedRecordHeader header;
        header.Read(rest.data());
        rest=rest.subspan(sizeof(header));
        if (header.bytes<0 || static_cast<size_t>(header.bytes)>rest.size()) return -1;
        if (!started) {
            if (header.id!=first || header.bytes) return -1;
            started=true;
        } else if (header.id==last) {
            return header.bytes ? -1 : static_cast<int>(data.size()-rest.size());
        } else if (!visit(header.id,rest.first(header.bytes))) return -1;
        rest=rest.subspan(header.bytes);
    }
    return -1;
}
}

int UIWindowMgr::LoadReplaySettings(const std::vector<unsigned char>& data) {
    int drag=dragAllItems;
    const int consumed=readSection(data,REPLAY_CHUNK_SETTINGS_BEGIN,REPLAY_CHUNK_SETTINGS_END,
        [&](int tag,auto payload) {
            if (tag!=REPLAY_CHUNK_SETTINGS_DRAG_ALL_ITEMS) return true;
            if (payload.size()!=sizeof(drag)) return false;
            std::memcpy(&drag,payload.data(),sizeof(drag));
            return true;
        });
    if (consumed>=0) dragAllItems=drag;
    return consumed;
}
int UIWindowMgr::LoadReplayReserved(const std::vector<unsigned char>& data) {
    return readSection(data,REPLAY_CHUNK_RESERVED_BEGIN,REPLAY_CHUNK_RESERVED_END,
                       [](int,auto){return true;});
}
int UIWindowMgr::LoadReplayWindows(const std::vector<unsigned char>& data) {
    const int size=readSection(data,REPLAY_CHUNK_WINDOWS_BEGIN,REPLAY_CHUNK_WINDOWS_END,
                              [](int,auto){return true;});
    if (size<0) return -1;
    std::vector<char> copy;
    return readSection(data,REPLAY_CHUNK_WINDOWS_BEGIN,REPLAY_CHUNK_WINDOWS_END,
        [&](int tag,auto payload) {
            const unsigned id=static_cast<unsigned>(tag-REPLAY_CHUNK_WINDOW_BASE);
            if (id<=399) {
                auto* window=EnsureWindow(id);
                if (window && !payload.empty()) {
                    copy.assign(payload.begin(),payload.end());
                    window->SendMsg(nullptr,UM_REPLAY_FRAMED_DATA,reinterpret_cast<std::intptr_t>(copy.data()),copy.size(),0,0);
                }
            }
            return true;
        });
}
