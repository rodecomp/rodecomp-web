// Exercise the original nested fade and its same-map continuation in isolation.
#include <cstring>
#include <string>
#include <stdexcept>
#include <vector>
#include <cassert>
#include <cstdint>
#include <emscripten.h>
#include <emscripten/stack.h>
#include <emscripten/eventloop.h>

namespace {
unsigned ticks, presents, restores, capture, fades, heartbeats, phase;
uintptr_t peak;
std::uint32_t g_modeFadeTick;
std::uint32_t timeGetTime() {return ticks;}
struct CBitmapRes { int w=192,h=122; };
struct ResourceMgr {
    CBitmapRes logo;
    static ResourceMgr& Instance() { static ResourceMgr instance; return instance; }
    CBitmapRes* Load(const char* path) { assert(path[0]=='r'); return &logo; }
};
const char* ResolveUiFileName(const char* name) { return name; }
struct Window {
    unsigned logos=0;
    void DrawBitmapResource(int x,int y,CBitmapRes* logo) {
        assert(x+logo->w==640 && y+logo->h==480); ++logos;
    }
} g_windowMgr;
struct Sound { void FadeOut() {++fades;} } sound;
auto* g_soundMgr=&sound;
struct Renderer {
    struct { int width=640,height=480; } viewport;
    void CaptureBackBuffer() {++capture;}
    bool Draw() {return phase==1;}
    void Present(int flag) { assert(flag==1); ++presents; phase=2; }
    void RestoreBackBuffer() { assert(phase==2); ++restores; ticks+=16; phase=0; }
} renderer;
auto* g_renderer=&renderer;
void DrawAlphaRectangle(int x,int y,int w,int h,std::uint32_t color) {
    assert(!phase && x==0 && y==0 && w==640 && h==480);
    assert(color==((ticks-g_modeFadeTick)<<24));
    phase=1;
    auto used=emscripten_stack_get_base()-emscripten_stack_get_current();
    if (used>peak) peak=used;
}
struct CMode { std::uint32_t FadeOutMode(int); };
#include "Fade.inc"
struct CGameMode : CMode {
    int sameMapMove=0;
    int reloads=0,initializations=0;
    void ReloadScene() {++reloads;}
    void InitializeState() {assert(reloads==initializations+1);++initializations;}
    void SameMapFixture(const unsigned char*);
};
enum {EFST_RG_CCONFINE_M, EFST_RG_CCONFINE_S, EFST_HIDING, Unrelated};
struct ActiveSkillEffect {int id;};
std::vector<ActiveSkillEffect> g_activeSkillEffects;
struct Session {
    int m_playerX=0,m_playerY=0;
    const char* m_navigationPlayerMap="probe";
    int restored=0,cleared=0;
    void RestoreMailAttachments() {assert(phase==0);++restored;}
    void ClearMailAttachments() {assert(restored==cleared+1);++cleared;}
} g_session;
#include "SameMapFixture.inc"
}

int main() {
    CMode mode;
    ticks=UINT32_MAX-90;
    double start=emscripten_get_now();
    for (int i=0;i<2;++i) {
        const int before=restores;
        emscripten_set_timeout([](void*) {assert(phase==0);++heartbeats;},0,nullptr);
        assert(mode.FadeOutMode(i)==256);
        assert(restores==before+16 && heartbeats==unsigned(i+1));
        assert(capture==fades && fades==unsigned(i+1));
    }
    assert(g_windowMgr.logos==16 && presents==32);
    CGameMode game;
    MapMovePacket packet{145,"probe.gat",7,11};
    g_activeSkillEffects={{Unrelated},{EFST_HIDING},{EFST_RG_CCONFINE_S}};
    emscripten_set_timeout([](void* instance) {
        auto& current=*static_cast<CGameMode*>(instance);
        assert(current.reloads==1 && current.initializations==1 && !current.sameMapMove);
        assert(!g_session.restored && !g_session.cleared && g_activeSkillEffects.size()==3);
        ++heartbeats;
    },0,&game);
    game.SameMapFixture(reinterpret_cast<const unsigned char*>(&packet));
    assert(game.sameMapMove==1 && heartbeats==3 && restores==48 && presents==48);
    assert(g_session.m_playerX==7 && g_session.m_playerY==11);
    assert(g_session.restored==1 && g_session.cleared==1);
    assert(g_activeSkillEffects.size()==2 && g_activeSkillEffects[1].id==EFST_RG_CCONFINE_S);
    emscripten_log(EM_LOG_CONSOLE,"fade frames=%u stack=%u elapsed_ms=%.2f",presents,unsigned(peak),emscripten_get_now()-start);
}
