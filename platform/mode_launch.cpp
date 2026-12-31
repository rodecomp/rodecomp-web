// The launcher's steps after its integrity checks, in native order (Launcher.cpp, WinMain).
// A failed step leaves the client unusable: the host reports it and discards the worker.
#include "mode_platform.h"
#include "mode_files.h"
#include "mode_guards.h"
#include "mode_settings.h"
#include "Client/Application/ApplicationWindow.h"
#include "Client/Application/Launcher.h"
#include "Client/Application/Registry.h"
#include "Client/Application/Timer.h"
#include "Client/Input/InputCharset.h"
#include "Client/Mode/CLoginMode.h"
#include "Client/Replay/Replay.h"
#include "Client/Session/Session.h"
#include "Contents/Configuration/ServiceConfiguration.h"
#include "Contents/Configuration/ServiceEnums.h"
#include "Contents/Map/MapInfoMgr.h"
#include "Contents/Navigation/NavigationManager.h"
#include "Contents/Skin/SkinMgr.h"
#include "Contents/Sound/SoundConfiguration.h"
#include "Contents/Sound/SoundMgr.h"
#include "Network/Connection/Connection.h"
#include "Render/DeviceContext/DCSurface.h"
#include "Render/DX7/RenderSystemDX7.h"
#include "Render/Renderer.h"
#include "Render/Textures/TextureCache.h"
#include "Resource/Models/GrannyModelResource.h"
#include "Resource/ResourceMgr.h"
#include "Security/NProtectGameGuardMgr.h"
#include "UI/GameSettings/GameSettingsUI.h"
#include "UI/Window/UIWindowMgr.h"
#include "Utility/Math/AffineMatrix.h"
#include <emscripten.h>
#include <emscripten/html5_webgl.h>
#include <string>
#include <utility>

std::pair<bool,std::string> InitializeManagers();
void ShutdownManagers();

// A page cannot confine the pointer to its canvas.
BOOL ClipApplicationCursor() { return FALSE; }
BOOL ReleaseApplicationCursor() { return FALSE; }

// The page transfers its canvas to this worker, where no element lookup exists.
EM_JS(int, createClientContext, (), {
    return GL.createContext(Module['canvas'], {majorVersion:2, minorVersion:0, alpha:false, antialias:false, depth:false, stencil:false});
});

namespace {
EMSCRIPTEN_WEBGL_CONTEXT_HANDLE context;

// The desktop client refuses to start without one of these switches from its patcher.
bool hasLaunchProfile() {
    for (const char* profile:{"1rag1","1sak1","1gld1","2rag2","1eve1","1pk1"})
        if (std::strstr(g_commandLine,profile)) return true;
    return false;
}

// Setup.exe writes these keys on the desktop. A new browser profile gets positional sound.
bool readSettings() {
    if (ReadSetup()) return true;
    for (const char* path:{"Software\\Gravity Soft\\RenewSetup",g_subKey}) {
        HKEY key;
        if (RegCreateKeyExA(HKEY_LOCAL_MACHINE,path,0,nullptr,0,KEY_ALL_ACCESS,nullptr,&key,nullptr)!=ERROR_SUCCESS) return false;
        const DWORD mode=SOUND_MODE_3D;
        const auto result=RegSetValueExA(key,"SOUNDMODE",0,REG_DWORD,reinterpret_cast<const BYTE*>(&mode),sizeof(mode));
        RegCloseKey(key);
        if (result!=ERROR_SUCCESS) return false;
    }
    return ReadSetup()!=0;
}

// The canvas is the client's window, so any non-null handle identifies it.
bool openWindow() {
    static char window;
    context=createClientContext();
    if (context<=0 || emscripten_webgl_make_context_current(context)!=EMSCRIPTEN_RESULT_SUCCESS) return false;
    // The page chose the size, not the saved options. Some windows place themselves by these.
    if (emscripten_webgl_get_drawing_buffer_size(context,&g_configuredScreenWidth,&g_configuredScreenHeight)!=EMSCRIPTEN_RESULT_SUCCESS) return false;
    g_viewportWidth=g_configuredScreenWidth;
    g_viewportHeight=g_configuredScreenHeight;
    hWnd=&window;
    return true;
}

int firstLoginState() {
    const bool primary=g_serviceMode==ServerPrimary;
    switch (g_serviceType) {
    case ServiceTaiwan: case ServiceMalaysia: case ServiceSingapore: case ServiceBrazil:
        return LOGIN_STATE_LICENSE;
    case ServiceIndonesia:
        return primary ? LOGIN_STATE_LICENSE : g_serviceMode==ServerPk ? LOGIN_STATE_SELECT_ACCOUNT : LOGIN_STATE_WARNING;
    case ServiceKorea:
        return LOGIN_STATE_WARNING;
    case ServiceJapan: case ServiceChina: case ServiceUae:
        return LOGIN_STATE_SELECT_ACCOUNT;
    default:
        return primary || g_serviceMode==ServerPk ? LOGIN_STATE_SELECT_ACCOUNT : LOGIN_STATE_WARNING;
    }
}
}

// Returns zero, or a negative code naming the step that failed.
int launchClient() {
    Replay::Instance().SetState(REPLAY_STATE_IDLE);
    g_session.SetOption(18,std::strstr(g_commandLine,"1roc1")!=nullptr);
    g_session.m_launchAccountEnabled=false;
    if (!hasLaunchProfile()) return -3;
    char protection[64]={};
    InitializeServiceStrings(protection);
    if (!g_serverLanguage) return -11;
    g_session.Init();
    if (!readSettings()) return -4;
    CreateDirectoryA("savedata",nullptr);
    ResetTimer();
    if (!CSoundMgr::Create()) return -5;
    g_session.InitClientData();
    if (!checkClientProcess()) return -6;
    static const char aliases[]="resNameTable.txt";
    ResourceMgr::Instance().LoadAliases(reinterpret_cast<int>(aliases));
    if (!openWindow()) return -7;
    const auto managers=InitializeManagers();
    if (!managers.first) {
        MessageBoxA(nullptr,managers.second.c_str(),"ERROR",MB_OK);
        return -8;
    }
    if (GetRenderSystemHolder()->Initialize(g_configuredRenderBackend,hWnd)<0) return -9;
    g_renderer=GetRenderSystemHolder()->CreateRenderer();
    InitTimer(60);
    g_nProtectGameGuardMgr->SetHwnd(hWnd);
    g_windowMgr.SetScreenSize(g_renderer->viewport.width,g_renderer->viewport.height);
    g_windowMgr.LoadUIRectInfo();
    // The launcher also ignores a failure of this load.
    g_grannyAnimationLibrary.Initialize();
    g_grannyAnimationLibrary.Load("model\\3dmob\\guildflag90_1.gr2",5,0);
    g_skinInfo.Refresh();
    CreateTrigonometricTable();
    g_loginStartMode=firstLoginState();
    for (const char* directory:{"memo","Replay","Navigationdata"}) CreateDirectoryA(directory,nullptr);
    g_navigationManager.LoadSettings();
    return 0;
}

// Runs once, after the mode manager has stopped. Waits for pending work, so the call is asynchronous.
void closeClient() {
    g_windowMgr.DestroyBackgroundSurface();
    GetRagConnection().Close();
    g_windowMgr.DestroyAllWindows();
    g_windowMgr.SaveUIRectInfo();
    g_navigationManager.SaveSettings();
    g_session.SaveOptionInfo();
    g_windowMgr.DestroyPersistentWindows();
    CMapInfoMgr::Destroy();
    ResourceMgr::Instance().UnloadAll();
    g_texMgr.Clear();
    GetRenderSystemHolder()->DestroyRenderer(g_renderer);
    g_renderer=nullptr;
    GetRenderSystemHolder()->Close();
    ShutdownManagers();
    CSoundMgr::Destroy();
    emscripten_webgl_destroy_context(context);
    context=0;
    hWnd=nullptr;
}
