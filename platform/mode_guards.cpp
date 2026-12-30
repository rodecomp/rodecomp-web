// The launcher's checks, answered as the desktop plugins answer them, so the client runs with
// any server's files. The server has to do its own cheat checks.
#include "mode_guards.h"
#include "Security/NProtectGameMon.h"
#include "Utility/Hash/GGHash.h"
#include <cstdarg>
#include <string_view>

// SystemTweaks starts the game without the patcher's switch. A page has no command line.
char launchArguments[]="1rag1";

// The launcher looks for its own executable among the running processes, which a page cannot list.
bool checkClientProcess() { return true; }
// ClientInfo sends the login to the server instead of Gravity's agency.
bool usePlainAccountLogin() { return true; }

// This client has no GameGuard. The native manager stays, because other checks report
// their errors through it, but nothing is monitored.
void PreInitNPGameMonA(const char*) {}
int InitNPGameMon() { return NPGAMEMON_SUCCESS; }
int CheckNPGameMon() { return NPGAMEMON_SUCCESS; }
void CloseNPGameMon() {}
void SetCallbackToGameMon(int (*)(int,const int*)) {}
int Send_CSAuth3ToGameMon(const unsigned char*,unsigned long,unsigned long) { return 0; }
int SendUserIDToGameMon(const char*) { return 1; }
void SetHwndToGameMon(unsigned long) {}

// RagHash.dat lists Gravity's own files. AllowModifiedGrfs and ReadDataFolderFirst accept every file.
CGGHash::CGGHash() {m_error=0;m_size=0;m_data=nullptr;}
CGGHash::~CGGHash() = default;
BOOL CGGHash::Load(const char*) { m_size=2; return TRUE; }
int CGGHash::Check() { return 1; }
DWORD CGGHash::GetSize() const { return m_size; }
DWORD CGGHash::GetError() const { return m_error; }
int CGGHash::VerifyBuffer(const char*,const unsigned char*,unsigned int) { return 1; }
int CGGHash::VerifyFile(const char*) { return 1; }

// The libcurl entry points of CCURLMgr. Without a web service every request fails to
// connect, which the client handles as an unavailable service.
struct curl_slist;
struct curl_httppost;
namespace {
constexpr int couldNotConnect=7;
int globalInit(long) { return 0; }
void globalCleanup() {}
curl_slist* slistAppend(curl_slist* list,const char*) { return list; }
int formAdd(curl_httppost**,curl_httppost**,...) { return 0; }
void* easyInit() { static char handle; return &handle; }
int easySetopt(void*,int,...) { return 0; }
int easyPerform(void*) { return couldNotConnect; }
void easyCleanup(void*) {}
void formFree(curl_httppost*) {}
void slistFreeAll(curl_slist*) {}
// The client only asks for the response code; no response arrived.
int easyGetinfo(void*,int info,...) {
    va_list arguments;
    va_start(arguments,info);
    *va_arg(arguments,long*)=0;
    va_end(arguments);
    return 0;
}
using Function=INT (*)();
}

extern "C" int RendererCore_GpuFps(); // in WebGLDevice.cpp
static char curlLibrary,rendererLibrary;
HMODULE LoadLibraryA(LPCSTR name) {
    const std::string_view wanted(name);
    return wanted=="libcurl.dll" ? reinterpret_cast<HMODULE>(&curlLibrary) : wanted=="RendererCore.dll" ? reinterpret_cast<HMODULE>(&rendererLibrary) : nullptr;
}
BOOL FreeLibrary(HMODULE) { return TRUE; }
INT (*GetProcAddress(HMODULE library,LPCSTR name))() {
    if (!library) return nullptr;
    const std::string_view wanted(name);
    if (library==reinterpret_cast<HMODULE>(&rendererLibrary))
        return wanted=="RendererCore_GpuFps" ? reinterpret_cast<Function>(RendererCore_GpuFps) : nullptr;
#define CURL_FUNCTION(symbol,function) if (wanted==symbol) return reinterpret_cast<Function>(function)
    CURL_FUNCTION("curl_global_init",globalInit);
    CURL_FUNCTION("curl_global_cleanup",globalCleanup);
    CURL_FUNCTION("curl_slist_append",slistAppend);
    CURL_FUNCTION("curl_formadd",formAdd);
    CURL_FUNCTION("curl_easy_init",easyInit);
    CURL_FUNCTION("curl_easy_setopt",easySetopt);
    CURL_FUNCTION("curl_easy_perform",easyPerform);
    CURL_FUNCTION("curl_easy_cleanup",easyCleanup);
    CURL_FUNCTION("curl_formfree",formFree);
    CURL_FUNCTION("curl_slist_free_all",slistFreeAll);
    CURL_FUNCTION("curl_easy_getinfo",easyGetinfo);
#undef CURL_FUNCTION
    return nullptr;
}
