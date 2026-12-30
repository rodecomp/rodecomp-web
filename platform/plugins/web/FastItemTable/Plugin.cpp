// FastItemTable: CItemInfoMgr::Load runs the item table in a Lua state of its own and closes that
// state before it returns. The table stays reachable until then, so collecting garbage meanwhile
// walks it again and again and frees little.
// - CItemInfoMgr::Load: marks the time in which its state is created.
// - luaL_openlibs, the first call on that state: stops its collector. Other states keep theirs.
// - luaS_newlstr: Lua hashes only some characters of a string of 32 or more. Lines that differ in an
//   item number, such as database links, then share a few hashes and are compared with each other.
//   In that state such strings are hashed whole. Shorter ones, and other states, are left alone.
#include "RoPlugin.h"

#include "Contents/Items/ItemInfoMgr.h"

extern "C" {
#include <lua.h>
#include <lualib.h>
#include <lgc.h>
#include <lmem.h>
#include <lstate.h>
#include <lstring.h>
}
#include <cstring>

namespace {
constexpr const char* kName="FastItemTable";

bool (CItemInfoMgr::*g_load)();
void (*g_openLibraries)(lua_State*);
TString* (*g_newString)(lua_State*,const char*,size_t);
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

// luaS_newlstr with every character in the hash.
TString* NewString(lua_State* L,const char* text,size_t length) {
    if (!g_loading || length<32) return g_newString(L,text,length);
    auto hash=static_cast<unsigned>(length);
    for (size_t i=length;i;--i) hash^=(hash<<5)+(hash>>2)+static_cast<unsigned char>(text[i-1]);
    auto& strings=G(L)->strt;
    for (GCObject* object=strings.hash[lmod(hash,strings.size)];object;object=object->gch.next) {
        TString* found=rawgco2ts(object);
        if (found->tsv.hash==hash && found->tsv.len==length && !std::memcmp(text,getstr(found),length)) {
            if (isdead(G(L),object)) changewhite(object);
            return found;
        }
    }
    if (length+1>(MAX_SIZET-sizeof(TString))/sizeof(char)) luaM_toobig(L);
    auto* made=static_cast<TString*>(luaM_malloc(L,length+1+sizeof(TString)));
    made->tsv.len=length;
    made->tsv.hash=hash;
    made->tsv.marked=luaC_white(G(L));
    made->tsv.tt=LUA_TSTRING;
    made->tsv.reserved=0;
    auto* copy=reinterpret_cast<char*>(made+1);
    std::memcpy(copy,text,length);
    copy[length]=0;
    auto*& first=strings.hash[lmod(hash,strings.size)];
    made->tsv.next=first;
    first=obj2gco(made);
    if (++strings.nuse>static_cast<lu_int32>(strings.size) && strings.size<=MAX_INT/2) luaS_resize(L,strings.size*2);
    return made;
}
}

RO_PLUGIN_EXPORT bool RoPlugin_Init(const RoHostApi* host) {
    return ro::Hook(host,&CItemInfoMgr::Load,&Hook::LoadDetour,g_load,kName)
        && ro::Hook(host,&luaL_openlibs,&OpenLibraries,g_openLibraries,kName)
        && ro::Hook(host,&luaS_newlstr,&NewString,g_newString,kName);
}
