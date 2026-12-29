// Authored lifecycle fixture for generated ModeMgr.inc. Never linked into the client.
#include <cassert>
#include <cstring>
#include <string>

enum { MT_LOGIN, MT_GAME };
bool g_modalImmediate;
std::string logbook;
struct Mode {
    bool running=true;
    virtual ~Mode() { logbook+='D'; }
    void Initialize(const char* name) { logbook+=name; }
    int Run() {
        if (!running || g_modalImmediate) { logbook+='F'; return 1; }
        logbook+='U'; return 0;
    }
    void End() { logbook+='E'; }
};
struct CLoginMode : Mode { CLoginMode() { logbook+='L'; } };
struct CGameMode : Mode { CGameMode() { logbook+='G'; } };
struct CModeMgr {
    int running=1, state=0, nextState=0;
    Mode* currentMode=nullptr;
    char modeName[40], nextModeName[40];
    void Begin(int,const char*);
    bool Step();
};
#include "ModeMgr.inc"

int main() {
    CModeMgr mgr;
    mgr.Begin(MT_LOGIN,"login");
    assert(mgr.Step() && logbook=="LloginU");
    assert(mgr.Step() && logbook=="LloginUU");
    mgr.currentMode->running=false;
    mgr.nextState=MT_GAME;
    std::strcpy(mgr.nextModeName,"map");
    assert(mgr.Step() && !mgr.currentMode && logbook=="LloginUUFED");
    assert(mgr.Step() && logbook=="LloginUUFEDGmapU");
    g_modalImmediate=true;
    assert(!mgr.Step() && !mgr.currentMode && logbook=="LloginUUFEDGmapUFED");
    assert(!mgr.Step() && logbook=="LloginUUFEDGmapUFED");
    g_modalImmediate=false;
    mgr.Begin(MT_LOGIN,"again");
    assert(mgr.Step());
    mgr.currentMode->running=false;
    mgr.running=0;
    assert(!mgr.Step() && !mgr.currentMode && logbook.ends_with("LagainUFED"));
}
