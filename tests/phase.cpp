#include "platform/lifecycle.h"
#include <cassert>
#include <string_view>
using namespace web;
static_assert(loginPhase(LOGIN_STATE_LOGIN)==Phase::Login);
static_assert(loginPhase(LOGIN_STATE_MOBILE_OTP)==Phase::Login);
static_assert(loginPhase(LOGIN_STATE_SELECT_CHARACTER)==Phase::Character);
static_assert(loginPhase(LOGIN_STATE_REQUEST_SELECT_CHARACTER)==Phase::Character);
static_assert(loginPhase(LOGIN_STATE_CONNECT_ZONE_SERVER)==Phase::Loading);
int main() {
    static_assert(std::string_view(phaseName(loginPhase(LOGIN_STATE_SELECT_CHARACTER)))=="character-selection");
    static_assert(std::string_view(phaseName(loginPhase(LOGIN_STATE_LOGIN)))=="login");
    static_assert(std::string_view(phaseName(Phase::Playing))=="playing");
    static_assert(std::string_view(phaseName(Phase::Disconnected))=="disconnected");
    CModeMgr manager{};
    assert(observe(manager,false)==Phase::Stopped);
    manager.running=1;
    manager.nextState=MT_LOGIN;
    assert(observe(manager,false)==Phase::Ready);
    manager.nextState=MT_GAME;
    assert(observe(manager,false)==Phase::Loading);
    assert(observe(manager,true)==Phase::Disconnected);
}
