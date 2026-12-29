// The launcher's checks as the released build answers them. The owner does not want
// GameGuard in it. The other checks have no approved provider, so each one fails
// natively and the client stops before login.
#include "mode_guards.h"
#include "Security/NProtectGameMon.h"
#include "Utility/Hash/GGHash.h"

// A page passes no launcher switches.
char launchArguments[]="";

// No desktop library exists here, so the client's own checks report each one as missing.
HMODULE LoadLibraryA(LPCSTR) { return nullptr; }
BOOL FreeLibrary(HMODULE) { return FALSE; }
INT (*GetProcAddress(HMODULE,LPCSTR))() { return nullptr; }

// The launcher looks for its own executable among the running processes. A page cannot
// list processes, so the check fails as it does natively without that access.
bool checkClientProcess() { return false; }
bool usePlainAccountLogin() { return false; }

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

// The hash table's signature needs the Windows crypto provider. An unsigned table is
// never trusted: loading reports the native signature error and no file verifies.
constexpr DWORD invalidSignature=5;
CGGHash::CGGHash() {m_error=invalidSignature;m_size=0;m_data=nullptr;}
CGGHash::~CGGHash() = default;
BOOL CGGHash::Load(const char*) { return FALSE; }
int CGGHash::Check() { return 0; }
DWORD CGGHash::GetSize() const { return 0; }
DWORD CGGHash::GetError() const { return m_error; }
int CGGHash::VerifyBuffer(const char*,const unsigned char*,unsigned int) { return 0; }
int CGGHash::VerifyFile(const char*) { return 0; }
