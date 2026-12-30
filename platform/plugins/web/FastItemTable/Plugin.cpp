// FastItemTable: CItemInfoMgr::Load runs the item table in a Lua state of its own and closes that
// state before it returns. The table stays reachable until then, so collecting garbage meanwhile
// walks it again and again and frees little.
// - CItemInfoMgr::Load: marks the time in which its state is created.
// - luaL_openlibs, the first call on that state: stops its collector. Other states keep theirs.
#include "RoPlugin.h"

#include "Contents/Items/ItemInfoMgr.h"

extern "C" {
#include <lua.h>
#include <lualib.h>
}

namespace {
constexpr const char* kName="FastItemTable";

bool (CItemInfoMgr::*g_load)();
void (*g_openLibraries)(lua_State*);
bool g_loading;

struct Hook : CItemInfoMgr {
    bool LoadDetour() {
        g_loading=true;
        const bool loaded=(this->*g_load)();
        g_loading=false;
        return loaded;
    }
};

void OpenLibraries(lua_State* state) {
    g_openLibraries(state);
    if (g_loading) lua_gc(state,LUA_GCSTOP,0);
}
}

RO_PLUGIN_EXPORT bool RoPlugin_Init(const RoHostApi* host) {
    return ro::Hook(host,&CItemInfoMgr::Load,&Hook::LoadDetour,g_load,kName)
        && ro::Hook(host,&luaL_openlibs,&OpenLibraries,g_openLibraries,kName);
}
