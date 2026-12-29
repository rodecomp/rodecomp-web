// Proprietary services with no approved browser build. Each reports its native
// failure, so the client's own checks reject startup or skip the content.
#include "mode_platform.h"
#include "Client/Stove/StoveMgr.h"
#include "Resource/Audio/BinkRuntime.h"
#include <cstdio>
#include <cstring>
#include <stdexcept>
#include <string_view>
#include <strings.h>

// The launcher rejects an uninitialized Stove manager, so no session reaches the other calls.
[[noreturn]] static void stoveUnavailable() {
    throw std::runtime_error("Stove requires an approved browser identity provider");
}
CStoveMgr* g_stoveMgr=nullptr;
CStoveMgr::CStoveMgr() : m_initialized(false),m_pendingOperation(0),m_environment(0),m_purchaseId(0),
    m_accessToken{},m_memberNumber{},m_gameUserId{} {}
CStoveMgr::~CStoveMgr() = default;
const char* CStoveMgr::GetAccessToken() { stoveUnavailable(); }
void CStoveMgr::FetchAllProducts() { stoveUnavailable(); }
void CStoveMgr::FetchStoveTermsAgreement() { stoveUnavailable(); }
void CStoveMgr::RunCallback() { stoveUnavailable(); }
void CStoveMgr::StartPurchase(const std::vector<ITEM_INFO>&) { stoveUnavailable(); }

// No movie opens, so the playback calls below never receive a handle.
extern "C" {
BinkHandle* BinkOpen(const char*,std::uint32_t) { return nullptr; }
char* BinkGetError() {
    static char message[]="Bink video is unavailable in the browser.";
    return message;
}
void BinkClose(BinkHandle*) {}
std::int32_t BinkWait(BinkHandle*) { return 1; }
std::int32_t BinkDoFrame(BinkHandle*) { return 1; }
std::int32_t BinkShouldSkip(BinkHandle*) { return 0; }
void BinkNextFrame(BinkHandle*) {}
std::int32_t BinkCopyToBuffer(BinkHandle*,void*,std::int32_t,std::uint32_t,std::uint32_t,std::uint32_t,std::uint32_t) { return 1; }
std::int32_t BinkPause(BinkHandle*,std::int32_t) { return 0; }
void BinkSetVolume(BinkHandle*,std::uint32_t,std::int32_t) {}
}

// Sprites that stand in for actors whose Granny model is missing from the content. They keep
// the actor visible and selectable.
void useGrannyPlaceholder(const char* job,char (&sprite)[128],char (&action)[128]) {
    if (!job || !std::strstr(job,".gr2")) return;
#define MONSTER "\270\363\275\272\305\315\\" // The native monster folder, in CP949.
    constexpr struct { std::string_view model; const char* sprite; } placeholders[]={
        {"guildflag","NPC\\1_flag_lion"},{"empelium",MONSTER "s_empel_1"},{"treasurebox",MONSTER "treasure_mimic"},
        {"dragon",MONSTER "detale"},{"aguardian",MONSTER "raydric_archer"}};
    const char* name=MONSTER "raydric";
#undef MONSTER
    for (const auto& entry:placeholders)
        if (strncasecmp(job,entry.model.data(),entry.model.size())==0) name=entry.sprite;
    std::snprintf(sprite,sizeof(sprite),"%s.spr",name);
    std::snprintf(action,sizeof(action),"%s.act",name);
}

