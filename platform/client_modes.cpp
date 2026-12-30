// Compile the original stateful classes and bounded Run methods as an object.
// This object deliberately requires real UI, session and provider implementations
// at link time. Never use a successful object compile as a playable profile gate.
#include "Client/Mode/ModeMgr.h"
#include "Client/Mode/CGameMode.h"
#include "Client/Mode/CLoginMode.h"
#include "Client/Mode/ModeMessage.h"
#include "Client/Application/ApplicationWindow.h"
#include "Network/Connection/Connection.h"
#include "Security/NProtectGameGuardMgr.h"
#include "Utility/Hash/GGHashMgr.h"
#include "UI/Window/UIWindowMgr.h"
#include "UI/Login/UINewSelectCharWnd.h"
#include "UI/Login/UISelCharForUServerWnd.h"
#include "UI/Login/UIChangeNameWnd.h"
#include "UI/Login/UIWaitDBSaveWnd.h"
#include "Utility/Cipher/EncryptedName.h"
#include "Utility/Cipher/CryptName.h"
#include "Utility/Cipher/Obfuscate.h"
#include <cstring>
#include "lifecycle.h"
#include <emscripten.h>

#include "Utility/Threading/NSyncObject.h"
#include "Contents/InstantVar.h"
#include "Utility/Math/AffineMatrix.h"
#include "Client/Input/Mouse.h"
#include "UI/Window/UIEnums.h"
#include "UI/GameSettings/TalkType.h"
#include "Contents/Configuration/ServiceEnums.h"
#include "Contents/Configuration/ServiceConfiguration.h"
#include "mode_notifications.h"
#include "mode_guards.h"
#include "Contents/Party/AdventurerAgencyMgr.h"
#include "Contents/UserData/AccountLinkedUserDataMgr.h"
#include "Contents/UserData/CharacterLinkedUserDataMgr.h"
#include "Client/Mode/GameModeEnums.h"
#include "Utility/Text/TextTokens.h"
#include <timeapi.h>
#include "Contents/Configuration/ServiceOptions.h"
#include "Contents/Actors/RenderObject.h"
#include "Contents/Camera/Camera.h"
#include "Client/Replay/Replay.h"
#include "Render/Primitives/SpriteQuad.h"
#include "Resource/Sprites/ActionResource.h"
#include "Contents/Actors/GameActor.h"
#include "Client/Session/Session.h"
#include "UI/Navigation/NavigationLink.h"
#include "Lifetime.inc"
#include "Manager.cpp"
#include "LoginMode.inc"
#include "GameMode.inc"

EM_JS(void, report_mode_phase, (const char* name), {
    Module['onPhase'](UTF8ToString(name));
});

extern "C" void web_mouse_next();

char* g_commandLine=launchArguments;

int launchClient();
void closeClient();
static bool closed=false;

// The launcher's startup, in native order. Any failure ends it before an account,
// connection or mode exists, and leaves no manager that login would accept.
extern "C" EMSCRIPTEN_KEEPALIVE int web_start() {
    static bool passed=false;
    if (passed) return 0;
    static bool launched=false;
    if (launched) return -10; // A failed launch is not repeatable; the host starts a new worker.
    int result=0;
    if (!CNProtectGameGuardMgr::Create()) result=-1;
    else if (!CGGHashMgr::Create()) result=-2;
    else {
        launched=true;
        result=launchClient();
    }
    if (result) {
        CGGHashMgr::Destroy();
        CNProtectGameGuardMgr::Destroy();
        report_mode_phase(web::phaseName(web::Phase::Error));
        return result;
    }
    passed=true;
    return 0;
}

extern "C" EMSCRIPTEN_KEEPALIVE int web_begin_login() {
    if (!g_nProtectGameGuardMgr || !g_nProtectGameGuardMgr->m_initialized ||
        g_nProtectGameGuardMgr->HasError() || g_modeMgr.currentMode) return -1;
    g_modeMgr.Begin(MT_LOGIN, "login.rsw");
    return 0;
}
// For the dashboard's previews, before web_begin_login: start at the login form and show no tips in the map.
extern int g_window315Enabled;
extern "C" EMSCRIPTEN_KEEPALIVE void web_prepare_preview() {
    g_loginStartMode=LOGIN_STATE_LOGIN;
    g_window315Enabled=0;
}

// For the dashboard's previews: enter a map with a made-up character, as if it had just been chosen.
// The page answers the connection itself. Call it once the login mode exists.
extern CharacterInfo g_charInfo;
extern "C" EMSCRIPTEN_KEEPALIVE int web_enter_map(const char* map) {
    if (!g_modeMgr.currentMode || g_modeMgr.state!=MT_LOGIN) return -1;
    auto& login=*static_cast<CLoginMode*>(g_modeMgr.currentMode);
    CharacterInfo character{};
    character.gid=150000;
    character.level=99; character.jobLevel=50; character.job=7; character.head=1; character.speed=150; character.sex=1;
    character.hp=3400; character.maxHp=5000; character.sp=310; character.maxSp=500; character.zeny=1234567;
    std::memset(character.stats,50,sizeof(character.stats));
    std::strcpy(character.name,"Preview");
    g_session.m_aid=2000000;
    g_session.m_sex=1;
    unsigned char name[sizeof(g_session.m_playerNameKey)]="Preview";
    g_session.SetPlayerNameKey(name);
    // The service's answer for an account without saved settings.
    g_accountLinkedUserDataMgr->Reset();
    g_accountLinkedUserDataMgr->CompleteLoad(AsyncDiagnostic(true,"","",0),g_session.m_aid,"Preview","{\"Type\":2}");
    // Zooming far out is off by default, and plugins that change it only work with it on.
    g_serviceOptions.Set(TT_EXPAND_SIGHT_ON_OFF,true);
    login.characters[0]=g_charInfo=character;
    login.characterCount=1;
    login.ConnectZoneServer(character.gid,std::string(map)+".gat",0x0100007f,5121,"");
    return 0;
}

// Called by the host after successful native startup. Report state only;
// transport failure and mode selection remain decisions of the native code.
extern "C" EMSCRIPTEN_KEEPALIVE int web_step_mode(int disconnected) {
    static web::Phase previous=web::Phase::Boot;
    const auto notify=[](web::Phase next) {
        if (previous!=next) {
            report_mode_phase(web::phaseName(next));
            previous=next;
        }
    };
    if (closed) return 0;
    if (!g_nProtectGameGuardMgr || !g_nProtectGameGuardMgr->m_initialized) {
        notify(web::Phase::Error);
        return -1;
    }
    notify(web::observe(g_modeMgr,disconnected!=0));
    web_mouse_next();
    const bool running=g_modeMgr.Step();
    if (!running) {
        closed=true;
        closeClient();
    }
    notify(running ? web::observe(g_modeMgr,disconnected!=0) : web::Phase::Stopped);
    return running;
}
