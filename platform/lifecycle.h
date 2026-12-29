#pragma once
#include "Client/Mode/CGameMode.h"
#include "Client/Mode/CLoginMode.h"
#include "Client/Mode/ModeMgr.h"
#include "Client/Mode/ModeMessage.h"
#include <cstdint>

namespace web {
// Observation only: this layer does not move the game to a different mode.
enum class Phase : std::uint32_t {
    Boot, Capabilities, Mount, Renderer, Ready, Login, Character, Loading, Playing,
    Disconnected, Stopping, Stopped, Error, Viewer
};
constexpr const char* phaseName(Phase phase) {
    switch (phase) {
    case Phase::Boot: return "boot";
    case Phase::Capabilities: return "capabilities";
    case Phase::Mount: return "mount";
    case Phase::Renderer: return "renderer";
    case Phase::Ready: return "ready";
    case Phase::Login: return "login";
    case Phase::Character: return "character-selection";
    case Phase::Loading: return "loading";
    case Phase::Playing: return "playing";
    case Phase::Disconnected: return "disconnected";
    case Phase::Stopping: return "stopping";
    case Phase::Stopped: return "stopped";
    case Phase::Viewer: return "viewer";
    case Phase::Error: return "error";
    }
    return "error";
}
constexpr Phase loginPhase(int cursor) {
    switch (cursor) {
    case LOGIN_STATE_SELECT_CHARACTER:
    case LOGIN_STATE_CREATE_CHARACTER:
    case LOGIN_STATE_REQUEST_SELECT_CHARACTER:
    case LOGIN_STATE_REQUEST_CREATE_CHARACTER:
    case LOGIN_STATE_REQUEST_DELETE_CHARACTER:
    case LOGIN_STATE_SELECT_UNION_CHARACTER: return Phase::Character;
    case LOGIN_STATE_CONNECT_ZONE_SERVER: return Phase::Loading;
    default: return Phase::Login;
    }
}
inline Phase observe(const CModeMgr& manager,bool disconnected) {
    if (!manager.running) return manager.currentMode ? Phase::Stopping : Phase::Stopped;
    if (disconnected) return Phase::Disconnected;
    if (!manager.currentMode) return manager.nextState==MT_GAME ? Phase::Loading : Phase::Ready;
    if (manager.state==MT_LOGIN) return loginPhase(manager.currentMode->cursorType);
    if (manager.state==MT_GAME) {
        const auto* mode=static_cast<const CGameMode*>(manager.currentMode);
        return mode->isInitializing ? Phase::Loading : Phase::Playing;
    }
    return Phase::Error;
}
}
