// Runs the desktop manager's preview scenes in this client. It takes the place of PreviewScene's Plugin.cpp,
// Room.cpp and Startup.cpp, which embed a Windows process in the manager: the page chooses the scene, serves the
// rooms' files and passes the input on. The order of a scene is theirs: a replay of an empty room is recorded and
// played, and once the world is there the demo of the plugin's category runs on every frame.
#include "names.h"
#include "CameraDemo.h"
#include "CharacterDemo.h"
#include "ChatDemo.h"
#include "Combat.h"
#include "FpsCounter.h"
#include "GraphicsDemo.h"
#include "InterfaceDemo.h"
#include "LiveInfo.h"
#include "LocalPlay.h"
#include "LoginDemo.h"
#include "Overlay.h"
#include "PerformanceDemo.h"
#include "ScreenshotDemo.h"
#include "WindowDemo.h"

#include "Client/Application/ApplicationMessages.h"
#include "Client/Input/Mouse.h"
#include "Client/Mode/CGameMode.h"
#include "Client/Mode/CLoginMode.h"
#include "Client/Mode/ModeMessage.h"
#include "Client/Mode/ModeMgr.h"
#include "Client/Replay/Replay.h"
#include "Client/Session/Session.h"
#include "Contents/Sound/SoundMgr.h"
#include "Contents/Actors/ActorEnums.h"
#include "Contents/Actors/Pc.h"
#include "Contents/Actors/RenderObject.h"
#include "Contents/Actors/Skill.h"
#include "Contents/Configuration/ServiceConfiguration.h"
#include "Contents/Configuration/ServiceOptions.h"
#include "Contents/Skills/ClientSkills.h"
#include "Contents/UserData/AccountLinkedUserDataMgr.h"
#include "Contents/World/World.h"
#include "Render/Primitives/SpriteQuad.h"
#include "Render/Renderer.h"
#include "UI/GameSettings/TalkType.h"
#include "UI/Window/UIEnums.h"
#include "UI/Window/UIWindowMgr.h"
#include "UI/Window/WindowId.h"

#include <algorithm>
#include <charconv>
#include <cstdio>
#include <cstring>
#include <sys/stat.h>

extern char s_hourlyBannerState;
extern int s_hourlyBannerAlpha;
extern bool g_replayMode;

// BenchmarkScene, which holds the scenes' camera.
extern "C" bool RoPlugin_Init_BenchmarkScene(const RoHostApi*);
extern "C" bool BenchmarkScene_ViewV1(unsigned rotation,unsigned zoom,unsigned tilt,bool hud);
extern "C" void BenchmarkScene_AimV1(float side,float lift);
extern "C" void BenchmarkScene_ResetViewV1();
extern "C" bool BenchmarkScene_StateV1(float (&values)[5],bool set);
extern "C" void BenchmarkScene_TurnFromV1(ULONGLONG start);
extern "C" void BenchmarkScene_FreeCameraV1(bool on);

// In host.cpp.
const RoHostApi* webPluginApi();
bool webPluginLoaded(const char* name);
using TextDrawRewriter=void (*)(UIWindow* window,bool right,int& x,int& y,const char*& text,void* user);
bool TextDrawHooks_AddRewriter(TextDrawRewriter rewriter,void* user);
class CRenderSystemBase;
bool webResizePicture(CRenderSystemBase& system,int width,int height); // in GameSystem.cpp

// Module.preview holds the scene's choices, under the names the desktop scenes read from their environment.
EM_JS(char*,previewVariable,(const char* name),{
    const value=Module['preview']?.[UTF8ToString(name)];
    return value===undefined || value===null || value==="" ? 0 : stringToNewUTF8(String(value));
});

namespace preview {
DWORD Variable(const char* name,char* value,DWORD size) {
    char* text=previewVariable(name);
    if (!text) return 0;
    const auto length=static_cast<DWORD>(std::strlen(text));
    // As on Windows: the size it needs when the text does not fit.
    if (length<size && value) std::memcpy(value,text,length+1);
    std::free(text);
    return length<size ? length : length+1;
}

static char benchmark; // Its scene is part of the client, not a plugin.
HMODULE Module(const char* name) {
    if (!name) return nullptr;
    std::string plugin(name);
    if (plugin.ends_with(".dll")) plugin.resize(plugin.size()-4);
    if (plugin=="BenchmarkScene") return reinterpret_cast<HMODULE>(&benchmark);
    return webPluginLoaded(plugin.c_str()) ? webPluginModule(plugin.c_str()) : nullptr;
}
HMODULE Module(const wchar_t* name) {
    std::string text;
    for (;*name;++name) text+=static_cast<char>(*name);
    return Module(text.c_str());
}

void* Function(HMODULE module,const char* name) {
    if (!module) return nullptr;
    if (module==Module("TextDrawHooks") && std::strstr(name,"_AddRewriter")) return reinterpret_cast<void*>(&TextDrawHooks_AddRewriter);
    if (module!=reinterpret_cast<HMODULE>(&benchmark)) return reinterpret_cast<void*>(webPluginFunction(module,name));
    if (!std::strcmp(name,"BenchmarkScene_ViewV1")) return reinterpret_cast<void*>(&BenchmarkScene_ViewV1);
    if (!std::strcmp(name,"BenchmarkScene_AimV1")) return reinterpret_cast<void*>(&BenchmarkScene_AimV1);
    return nullptr;
}

std::uint64_t FileSize(const char* name) {
    struct stat status{};
    return stat(name,&status) ? 0 : static_cast<std::uint64_t>(status.st_size);
}
DWORD FileAttributes(const char* name) {
    struct stat status{};
    return stat(name,&status) ? INVALID_FILE_ATTRIBUTES : 0;
}
bool Resize(CRenderSystemBase& system,int width,int height) { return webResizePicture(system,width,height); }
}

namespace {
constexpr const char* kName="PreviewScene";
const RoHostApi* host;
char provider[96],category[32],recording[85];
bool sceneReady,loadingWorld,without;
int scenePumps; // Since the scene is ready, up to 2: then a whole frame of it was drawn between two of them.
ULONGLONG demoStart;
vector3d startPosition;
float startAngle;
using Scenario=void (*)(CGameMode*,const char*,unsigned);
Scenario demo;
struct Step { unsigned at,action,a,b,c; };
std::vector<Step> steps;
std::size_t nextStep;
int cycleStart;
bool repeatSteps,hud;

bool IsDemo(const char* name) { return !std::strcmp(provider,name); }
bool InCategory(const char* name) { return !std::strcmp(category,name); }
unsigned Number(const char* name) {
    char text[16];
    const DWORD length=preview::Variable(name,text,sizeof(text));
    return length && length<sizeof(text) ? static_cast<unsigned>(std::strtoul(text,nullptr,10)) : 0;
}

// The scenes that start over for a comparison. The others show windows, which would open twice.
bool Restarts() { return InCategory("Graphics") || InCategory("Performance") || InCategory("Character"); }

Scenario SelectDemo() {
    if (InCategory("Camera")) return preview::CameraDemo;
    if (InCategory("Window") || InCategory("System")) return preview::WindowDemo;
    if (InCategory("Character")) return preview::CharacterDemo;
    if (InCategory("Interface")) return preview::InterfaceDemo;
    if (InCategory("Graphics")) return preview::GraphicsDemo;
    if (InCategory("Chat")) return preview::ChatDemo;
    return nullptr;
}

// "at,action,a,b,c;" for each step, as the manager writes them.
void ReadTimeline() {
    char text[2048];
    const DWORD size=preview::Variable("RO_PREVIEW_STEPS",text,sizeof(text));
    if (!size || size>=sizeof(text)) return;
    for (const char *p=text,*end=text+size;p<end;) {
        Step step{};
        for (unsigned* field:{&step.at,&step.action,&step.a,&step.b,&step.c}) {
            const auto result=std::from_chars(p,end,*field);
            if (result.ec!=std::errc{} || result.ptr==end) return;
            p=result.ptr+1;
        }
        steps.push_back(step);
    }
}

void RunTimeline(CGameMode& game) {
    auto& replay=Replay::Instance();
    if (steps.empty() || replay.state!=REPLAY_STATE_PLAYING) return;
    if (nextStep==steps.size()) {
        if (!repeatSteps || replay.elapsed-cycleStart<static_cast<int>(steps.back().at+1600)) return;
        // The target survives the hits and is used again.
        nextStep=steps[0].action==1 ? 1 : 0;
        cycleStart=replay.elapsed;
        if (nextStep==steps.size()) return;
    }
    const auto& step=steps[nextStep];
    if (replay.elapsed-cycleStart<static_cast<int>(step.at)) return;
    const bool ok=step.action==1 ? preview::Spawn(game,step.a,step.b,step.c) : step.action==2 ? preview::Attack(game,step.a,step.b!=0) :
        BenchmarkScene_ViewV1(step.a,step.b,step.c,hud);
    if (!ok) { host->Log("%s: scene step %zu failed",kName,nextStep+1); steps.clear(); return; }
    ++nextStep;
}

// The windows every map opens. A demo shows the ones its plugin changes.
void HideDefaultWindows() {
    g_windowMgr.ShowWindowsWithId(WID_REPLAYCONTROLWND,0);
    for (int id:{WID_BASICINFOWND,WID_SHORTCUTWND,WID_QUIKSLOTWND,WID_QUESTDISPLAY,WID_NCASH_CALLWND,WID_MENUICONWND})
        g_windowMgr.ShowWindowsWithId(id,0);
    if (!InCategory("Chat")) g_windowMgr.ShowWindowsWithId(WID_CHATWND,0);
}

// Both sides of a comparison begin with the world as the map opened it.
void ResetWorld(CGameMode& game) {
    CWorld* world=game.scene;
    if (!world || !world->player) return;
    std::vector<CGameActor*> others;
    for (CGameActor* actor:world->actors) if (actor && actor!=world->player) others.push_back(actor);
    for (CGameActor* actor:others) actor->SendMsg(nullptr,AM_OUTOFSIGHT,0,0,0,0,0,0);
    std::vector<std::uint32_t> units;
    for (CSkill* unit:world->skills) if (unit) units.push_back(unit->skillAid);
    for (const auto unit:units) world->RemoveSkill(unit);
    CPlayer& player=*world->player;
    player.SetState(ST_STAND,true);
    player.damageDestX=startPosition.x; player.damageDestZ=startPosition.z;
    player.placement.position=startPosition;
    player.render.angle=startAngle;
}

decltype(&PumpApplicationMessages) pump;
void PumpPreview() {
    pump();
    if (sceneReady && scenePumps<2) ++scenePumps;
    if (loadingWorld) {
        auto* game=g_modeMgr.GetGameMode();
        if (game && game->scene && game->scene->player && game->scene->pending==0) {
            loadingWorld=false;
            sceneReady=true;
            HideDefaultWindows();
            startPosition=game->scene->player->placement.position;
            startAngle=game->scene->player->render.angle;
            BenchmarkScene_ViewV1(Number("RO_PREVIEW_ROTATION"),Number("RO_PREVIEW_DISTANCE"),Number("RO_PREVIEW_TILT"),hud);
            demoStart=GetTickCount64();
            game->SendMsg(MM_PAUSE_REPLAY,0,0,0,0); // Plays: the message is named after the button's state before the click.
            if (InCategory("Chat")) preview::ResetChatDemo();
        }
    }
    if (!sceneReady) return;
    // The same moment gives both sides of a comparison the same random numbers.
    std::srand(static_cast<unsigned>(static_cast<ULONGLONG>(EM_ASM_DOUBLE(return Date.now()))/33));
    if (!IsDemo("KoreanNotices")) s_hourlyBannerState=s_hourlyBannerAlpha=0;
    const auto elapsed=static_cast<unsigned>(GetTickCount64()-demoStart);
    if (recording[0]) {
        if (auto* game=g_modeMgr.GetGameMode()) {
            // The game goes on from the end of a recording by itself only when asked.
            RunTimeline(*game);
            if (demo) demo(game,provider,elapsed);
            preview::PerformanceDemo(game,provider,elapsed,host);
        }
    } else if (InCategory("Login")) {
        if (auto* login=g_modeMgr.GetLoginMode()) preview::LoginDemo(login,provider,elapsed);
    }
}

// A stationary novice in an empty room, written with the game's own recorder.
bool Record(ReplayFileList& list,Replay& replay) {
    char map[20];
    const DWORD size=preview::Variable("RO_PREVIEW_MAP",map,sizeof(map));
    if (!size || size>=sizeof(map)) return false;
    std::string stem(recording);
    stem.resize(stem.size()-4);
    if (!list.SetPath(stem.c_str())) return false;
    replay.ResetFile();
    if (!replay.SetHeaderInfo(0,0,"Preview",map,0,Number("RO_PREVIEW_X"),Number("RO_PREVIEW_Y"),0,g_serviceType,g_serviceMode,0) ||
        list.Open(REPLAY_FILE_WRITE,0,0)!=1) return false;
    g_session.m_accountName.clear();
    std::memset(g_session.m_equipViewName,0,sizeof(g_session.m_equipViewName));
    g_session.hp=75; g_session.maxHp=100; g_session.m_sp=25; g_session.m_maxSp=50;
    g_session.m_aid=1; g_session.m_gid=2; g_session.m_job=0;
    g_session.m_level=g_session.m_jobLevel=1;
    g_session.m_moveSpeed=150; g_session.m_head=1;
    replay.header.duration=!steps.empty() && !repeatSteps ? static_cast<int>(steps.back().at+1600) : 3600000;
    const bool saved=replay.WriteSection(3,g_session.BuildCharacterReplayRecords(),14) && replay.WriteSection(4,g_session.BuildStatsReplayRecords(),14) &&
        replay.WriteHeader(11) && replay.WriteFinalSection();
    replay.CloseFile();
    return saved;
}

const char* OpenRecording(CLoginMode& login) {
    auto& list=ReplayFileList::Instance();
    auto& replay=Replay::Instance();
    list.SetReplay(&replay);
    if (!Record(list,replay)) return "cannot record the scene";
    login.SendMsg(LMM_SELECT_REPLAY_DATA,0,0,0,0);
    ReplayFileEntry entry;
    std::strcpy(entry.name,recording);
    list.files.assign(1,entry);
    list.selected=0;
    if (list.Open(REPLAY_FILE_READ,0,0)!=1) return "cannot open the scene";
    login.SendMsg(LMM_START_REPLAY,0,0,0,0);
    return nullptr;
}

decltype(&CLoginMode::Initialize) initializeLogin;
struct LoginPreview:CLoginMode {
    void InitializeDetour(const char* name) {
        g_session.m_launchPassCommandLine=false;
        g_session.m_loginErrorText[0]='\0';
        if (!IsDemo("LoginFlow") || (g_loginStartMode!=LOGIN_STATE_WARNING && g_loginStartMode!=LOGIN_STATE_LICENSE &&
                                     g_loginStartMode!=LOGIN_STATE_SELECT_ACCOUNT)) g_loginStartMode=LOGIN_STATE_LOGIN;
        (this->*initializeLogin)(name);
        if (recording[0]) {
            if (const char* error=OpenRecording(*this)) host->Log("%s: %s",kName,error);
            return;
        }
        sceneReady=true;
        demoStart=GetTickCount64();
        if (InCategory("Interface")) preview::InterfaceLoginDemo(provider);
    }
};

decltype(&CGameMode::Initialize) initializeWorld;
decltype(&CGameMode::SendMsg) worldEvent;
struct WorldPreview:CGameMode {
    void InitializeDetour(const char* name) {
        // The answer for an account without saved settings.
        if (g_accountLinkedUserDataMgr && !g_accountLinkedUserDataMgr->m_loaded)
            g_accountLinkedUserDataMgr->CompleteLoad(AsyncDiagnostic(true,"","",0),1,"Preview","{\"Type\":2}");
        (this->*initializeWorld)(name);
        if (g_modalImmediate || !this->scene || !this->camera) return;
        loadingWorld=true;
        nextStep=0;
        cycleStart=0;
        BenchmarkScene_FreeCameraV1(Number("RO_PREVIEW_FREE_CAMERA")!=0);
    }
    // The user can click everything in a scene, but its ways out are closed.
    int SendMsgDetour(int event,int a,int b,int c,int d) {
        switch (event) {
        case MM_QUIT: case MM_QUIT_GAME: case MM_RESTART: case MM_EXIT_REPLAY: case MM_QUIT_TO_IDENTRY: return 0;
        }
        return (this->*worldEvent)(event,a,b,c,d);
    }
};

decltype(&CSession::InitClientData) clientData;
struct SessionPreview:CSession {
    void InitClientDataDetour() {
        (this->*clientData)();
        // The indoor room uses the game's own indoor camera, like prt_in.
        static char indoor[]="ro_lab_indoor.rsw";
        auto& names=this->m_indoorRswNames;
        const auto at=std::lower_bound(names.begin(),names.end(),indoor,[](const char* l,const char* r) { return std::strcmp(l,r)<0; });
        if (at==names.end() || std::strcmp(*at,indoor)) names.insert(at,indoor);
    }
};

// The scenes' camera comes closer than the game's own, where the perspective would squeeze tall sprites flat.
decltype(&CRenderObject::DrawQuad) drawQuad;
struct NearSprite:CRenderObject {
    void DrawQuadDetour(const SpriteQuad& quad,const std::uint32_t* palette,int blend,float x,float y,int depth) {
        constexpr float most=1.2f;
        SpriteQuad kept=quad;
        if (quad.bottomRhw>0 && (quad.topRhw<=0 || quad.topRhw>quad.bottomRhw*most)) kept.topRhw=quad.bottomRhw*most;
        (this->*drawQuad)(kept,palette,blend,x,y,depth);
    }
};
}

// Once, after web_start_plugins and before web_start.
extern "C" EMSCRIPTEN_KEEPALIVE int web_start_preview() {
    host=webPluginApi();
    const auto read=[](const char* name,char* text,DWORD size) { if (preview::Variable(name,text,size)>=size) text[0]=0; };
    read("RO_PREVIEW_PROVIDER",provider,sizeof(provider));
    read("RO_PREVIEW_CATEGORY",category,sizeof(category));
    read("RO_PREVIEW_REPLAY",recording,sizeof(recording));
    without=Number("RO_PREVIEW_WITHOUT")!=0;
    repeatSteps=Number("RO_PREVIEW_REPEAT")!=0;
    hud=Number("RO_PREVIEW_HUD")!=0;
    g_replayMode=recording[0]!=0;
    demo=SelectDemo();
    ReadTimeline();
    return RoPlugin_Init_BenchmarkScene(host) &&
        ro::HookVirtual<&CLoginMode::Initialize>(host,&LoginPreview::InitializeDetour,initializeLogin,kName) &&
        preview::InstallOverlay(host) && (recording[0] || preview::InstallLoginDemo(host)) &&
        preview::InstallInterfaceDemo(host) && preview::InstallChatDemo(host) && preview::InstallLocalPlay(host) &&
        (!recording[0] || preview::InitPerformanceTiming(host)) && // InstallChatDemo installs the character demo too.
        preview::InstallFpsCounter(host,provider,category) &&
        ro::Hook(host,&PumpApplicationMessages,&PumpPreview,pump,kName) &&
        ro::Hook(host,&CSession::InitClientData,&SessionPreview::InitClientDataDetour,clientData,kName) &&
        ro::Hook(host,&CRenderObject::DrawQuad,&NearSprite::DrawQuadDetour,drawQuad,kName) &&
        (!recording[0] || (ro::HookVirtual<&CGameMode::Initialize>(host,&WorldPreview::InitializeDetour,initializeWorld,kName) &&
                           ro::HookVirtual<&CGameMode::SendMsg>(host,&WorldPreview::SendMsgDetour,worldEvent,kName)));
}

// Before web_begin_login: the state every scene starts from.
extern "C" EMSCRIPTEN_KEEPALIVE void web_prepare_preview() {
    g_replayMode=recording[0]!=0;
    ServiceOptions::Set(TT_MUSIC_ON_OFF,false);
    g_mouse.pendingX=g_mouse.pendingY=-100;
    preview::ClearLiveInfo();
    preview::StartInterfaceDemo(provider);
    preview::StartChatDemo(provider);
    preview::StartCharacterDemo(provider);
    preview::StartLocalPlay();
    preview::StartPerformanceDemo();
    preview::StartFpsCounter();
    preview::StartLoginDemo();
    preview::InstallGraphicsDemo(host);
}

extern "C" int web_mouse(int x,int y,unsigned buttons,int wheel);

namespace { unsigned pressed,taken; }

// The user's input, before the game gets it. A click, a key or the wheel takes over the camera, and what an
// overlay of the scene takes is not for the game. Returns whether the key was taken.
extern "C" EMSCRIPTEN_KEEPALIVE int web_preview_key(unsigned key,int down) {
    if (down) preview::TakeCameraControl();
    return preview::OverlayKey(down ? WM_KEYDOWN : WM_KEYUP,key,0);
}
// x and y are parts of the canvas, which can be larger than the picture the scene draws. wheel is in Windows' units.
extern "C" EMSCRIPTEN_KEEPALIVE void web_preview_mouse(double x,double y,unsigned buttons,int wheel) {
    const int across=static_cast<int>(x*g_renderer->viewport.width),down=static_cast<int>(y*g_renderer->viewport.height);
    const unsigned changed=buttons^pressed;
    pressed=buttons;
    if (changed || wheel) preview::TakeCameraControl();
    if (wheel) {
        preview::WheelTurned(wheel);
        if (preview::OverlayMouse(WM_MOUSEWHEEL,static_cast<unsigned>(wheel)<<16,across,down)) wheel=0;
    }
    // The left button is 1 and the right one 2, in the page and in Windows.
    for (const unsigned button:{1u,2u}) if (changed&button) {
        const unsigned message=button==1 ? (buttons&1 ? WM_LBUTTONDOWN : WM_LBUTTONUP) : buttons&2 ? WM_RBUTTONDOWN : WM_RBUTTONUP;
        const bool overlay=preview::OverlayMouse(message,buttons,across,down);
        if (overlay && buttons&button) taken|=button; else if (!(buttons&button)) taken&=~button;
    }
    if (!changed && !wheel) preview::OverlayMouse(WM_MOUSEMOVE,buttons,across,down);
    // The game draws its cursor over the overlays too: it always gets the moves.
    web_mouse(across,down,buttons&~taken,wheel);
}
// The pointer left the scene, or the page took the input away (cancel).
extern "C" EMSCRIPTEN_KEEPALIVE void web_preview_leave(int cancel) {
    if (cancel) { pressed=taken=0; preview::CancelOverlayPress(); return; }
    preview::LeaveOverlays();
    if (!pressed) web_mouse(-100,-100,0,0);
}

// Whether the user has taken over the scene (1) and turned its view (2).
extern "C" EMSCRIPTEN_KEEPALIVE int web_preview_control() { return preview::UserInControl()+2*preview::UserHasView(); }

// Both sides of a comparison start their demo again, `ago` ms before now. Scenes with windows go on from the side
// that started first, `age` ms ago. control: web_preview_control of the side that leads.
extern "C" EMSCRIPTEN_KEEPALIVE void web_preview_pair(double ago,double age,int control) {
    if (!sceneReady) return;
    if (without) {
        preview::ReleaseCameraControl((control&2)!=0);
        if (control&1) preview::TakeCameraControl();
    }
    if (!Restarts()) {
        demoStart=std::min(demoStart,GetTickCount64()-static_cast<ULONGLONG>(std::max(0.0,age)));
        return;
    }
    const ULONGLONG start=GetTickCount64()-static_cast<ULONGLONG>(std::max(0.0,ago));
    preview::ClearLiveInfo();
    preview::InstallGraphicsDemo(host);
    preview::StartPerformanceDemo();
    preview::StartCharacterDemo(provider);
    if (auto* game=recording[0] ? g_modeMgr.GetGameMode() : nullptr) {
        ResetWorld(*game);
        nextStep=0;
        cycleStart=Replay::Instance().elapsed-static_cast<int>(ago);
    }
    demoStart=start;
    BenchmarkScene_TurnFromV1(start);
}

extern "C" EMSCRIPTEN_KEEPALIVE int web_preview_ready() { return scenePumps==2; }
// How long the demo has played, in ms.
extern "C" EMSCRIPTEN_KEEPALIVE double web_preview_age() { return static_cast<double>(GetTickCount64()-demoStart); }
// What some plugins change happens between two pictures of the usual 30 a second.
extern "C" EMSCRIPTEN_KEEPALIVE int web_preview_smooth() {
    return preview::FpsCounterShown() || preview::PerformanceTiming() || IsDemo("ThirdPerson") || IsDemo("SmoothSprites") || IsDemo("FixCameraShakeFps");
}
// One side of a comparison is silent: both play the same sounds.
extern "C" EMSCRIPTEN_KEEPALIVE void web_preview_mute(int on) {
    static struct { int effects,positional,music; } volumes;
    static bool muted;
    if (!g_soundMgr || muted==(on!=0)) return;
    muted=on!=0;
    if (muted) volumes={g_soundMgr->sampleVolume,g_soundMgr->volume3D,g_soundMgr->targetVolume};
    g_soundMgr->SetSampleVolume(muted ? 0 : volumes.effects);
    g_soundMgr->Set3DVolume(muted ? 0 : volumes.positional);
    g_soundMgr->SetTargetVolume(muted ? 0 : volumes.music);
    g_soundMgr->SetVolume(muted ? 0 : volumes.music);
}

// The camera, so that both sides look the same way: five values, or nothing when the plugin owns the camera.
extern "C" EMSCRIPTEN_KEEPALIVE int web_preview_view(float* values,int set) {
    return sceneReady && recording[0] && BenchmarkScene_StateV1(*reinterpret_cast<float (*)[5]>(values),set!=0);
}
extern "C" EMSCRIPTEN_KEEPALIVE void web_preview_reset_view() {
    preview::ReleaseCameraControl();
    BenchmarkScene_ResetViewV1();
    BenchmarkScene_ViewV1(Number("RO_PREVIEW_ROTATION"),Number("RO_PREVIEW_DISTANCE"),Number("RO_PREVIEW_TILT"),hud);
}

// What the scene reports, as "key\tvalue\n" rows.
extern "C" EMSCRIPTEN_KEEPALIVE const char* web_preview_info() {
    static char rows[488];
    preview::WriteLiveInfo(rows,sizeof(rows));
    return rows;
}
