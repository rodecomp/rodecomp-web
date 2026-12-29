// LOCAL TEST BUILD ONLY. Stand-ins for the launcher's checks, approved by the operator of
// the loopback rAthena server on 2026-12-24 for that server alone. They verify nothing.
// They work only on a page served from 127.0.0.1; link_modes.py --local is the only user.
#include "mode_guards.h"
#include "Security/NProtectGameMon.h"
#include "Utility/Hash/GGHash.h"
#include <emscripten.h>
#include <cstdarg>
#include <string_view>

EM_JS(int, isLocalHost, (), { return self.location.protocol==='https:' && self.location.hostname==='127.0.0.1' ? 1 : 0; });

// The switch the official patcher passes for the primary service.
char launchArguments[]="1rag1";

bool checkClientProcess() { return isLocalHost(); }
bool usePlainAccountLogin() { return isLocalHost(); }

void PreInitNPGameMonA(const char*) {}
int InitNPGameMon() { return isLocalHost() ? NPGAMEMON_SUCCESS : NPGAMEMON_INIT_ERROR; }
int CheckNPGameMon() { return isLocalHost() ? NPGAMEMON_SUCCESS : NPGAMEMON_COMM_CLOSE; }
void CloseNPGameMon() {}
void SetCallbackToGameMon(int (*)(int,const int*)) {}
int Send_CSAuth3ToGameMon(const unsigned char*,unsigned long,unsigned long) { return 0; }
int SendUserIDToGameMon(const char*) { return 1; }
void SetHwndToGameMon(unsigned long) {}

CGGHash::CGGHash() {m_error=0;m_size=0;m_data=nullptr;}
CGGHash::~CGGHash() = default;
BOOL CGGHash::Load(const char*) { m_size=2; return isLocalHost(); }
int CGGHash::Check() { return isLocalHost(); }
DWORD CGGHash::GetSize() const { return m_size; }
DWORD CGGHash::GetError() const { return m_error; }
int CGGHash::VerifyBuffer(const char*,const unsigned char*,unsigned int) { return isLocalHost(); }
int CGGHash::VerifyFile(const char*) { return isLocalHost(); }

// The libcurl entry points of CCURLMgr. The local server runs no web service, so every
// request fails to connect, which the client handles as an unavailable service.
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

HMODULE LoadLibraryA(LPCSTR name) {
    static char library;
    return std::string_view(name)=="libcurl.dll" ? reinterpret_cast<HMODULE>(&library) : nullptr;
}
BOOL FreeLibrary(HMODULE) { return TRUE; }
INT (*GetProcAddress(HMODULE library,LPCSTR name))() {
    if (!library) return nullptr;
    const std::string_view wanted(name);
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
