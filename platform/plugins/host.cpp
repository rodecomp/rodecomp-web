// Runs desktop plugins that are linked into the client. scripts/plugin_units.py gives every
// function they hook a slot, and all calls of that function go through its slot.
#include "RoPlugin.h"
#include "Render/DX7/DeviceOwnerDX7.h"
#include <cstdarg>
#include <cstdio>
#include <cstring>
#include <span>
#include <emscripten.h>

struct HookPoint {
    const void* function; // What &Class::Function gives.
    const void* virtualTarget; // What HookVirtual passes instead, or null.
    void** slot;
    const char* name;
};
struct PluginSetting { const char* plugin; const char* key; double value; };
struct PluginUnit { const char* name; const char* version; bool (*init)(const RoHostApi*); };
struct NamedFunction { const char* decorated; const char* name; };
extern "C" const HookPoint web_hook_points[];
extern "C" const unsigned web_hook_count;
extern const std::span<const PluginSetting> pluginSettings;
extern const std::span<const PluginUnit> pluginUnits;
extern const std::span<const NamedFunction> namedFunctions;

// The page's choice for a setting, or for the whole plugin when the key is empty; -1 when it has none.
EM_JS(double,pluginChoice,(const char* plugin,const char* key),{
    const name=UTF8ToString(plugin), setting=UTF8ToString(key);
    return Module['pluginChoices']?.[setting ? name+'.'+setting : name] ?? -1;
});

namespace {
void log(const char* format,...) {
    va_list arguments;
    va_start(arguments,format);
    std::vprintf(format,arguments);
    va_end(arguments);
    std::putchar('\n');
}

bool hook(void* target,const void* detour,void** original,const char* plugin) {
    const HookPoint* found=nullptr;
    for (const auto& point:std::span(web_hook_points,web_hook_count)) {
        if (target!=point.function && target!=point.virtualTarget) continue;
        if (found) { log("%s: hook target is ambiguous",plugin); return false; }
        found=&point;
    }
    if (!found) { log("%s: hook target is not in this build",plugin); return false; }
    *original=*found->slot;
    *found->slot=const_cast<void*>(detour);
    log("%s: hooked %s",plugin,found->name);
    return true;
}

// Only functions that a selected plugin hooks by name.
void* resolve(const char* decorated) {
    for (const auto& item:namedFunctions) {
        if (std::strcmp(item.decorated,decorated)) continue;
        for (const auto& point:std::span(web_hook_points,web_hook_count))
            if (!std::strcmp(point.name,item.name)) return const_cast<void*>(point.function);
    }
    return nullptr;
}

double setting(const char* plugin,const char* key) {
    if (const auto choice=pluginChoice(plugin,key);choice>=0) return choice;
    for (const auto& item:pluginSettings)
        if (!std::strcmp(item.plugin,plugin) && !std::strcmp(item.key,key)) return item.value;
    log("%s: no setting %s",plugin,key);
    return 0;
}

bool replace(void*,const void*,const char* plugin) { log("%s: Replace is not supported",plugin); return false; }
bool hookSystem(const char*,const char* function,const void*,void**,const char* plugin) {
    log("%s: there is no system function %s",plugin,function);
    return false;
}
const char* version(const char* name) {
    for (const auto& unit:pluginUnits) if (!std::strcmp(unit.name,name)) return unit.version;
    return nullptr;
}

const RoHostApi api={
    .version=RoHostApiVersion,
    .Resolve=resolve,
    .Replace=replace,
    .Log=log,
    .PluginVersion=version,
    .PluginStatus=[] { return ""; },
    .Hook=hook,
    .HookSystem=hookSystem,
    .SettingBool=[](const char* plugin,const char* key) { return setting(plugin,key)!=0; },
    .SettingInt=[](const char* plugin,const char* key) { return static_cast<long long>(setting(plugin,key)); },
    .SettingFloat=setting,
    .SettingString=[](const char*,const char*) { return ""; },
    .SettingCount=[](const char*,const char*) { return 0; },
    .SettingItem=[](const char*,const char*,int) { return ""; },
    .SettingItemInt=[](const char*,const char*,int) { return 0LL; },
    .SettingPath=[](const char*,const char*) { return L""; },
    .SettingPathItem=[](const char*,const char*,int) { return L""; },
};
}

int DeviceOwnerDX7::RestoreLostSurfaces() { return 0; }

// The browser paces frames, so the game's own frame sleep does not exist here.
extern "C" void SleepDelays_SetActive(bool) {}

// Called once by the page, before web_start. Returns the number of plugins that failed.
extern "C" EMSCRIPTEN_KEEPALIVE int web_start_plugins() {
    int failed=0;
    for (const auto& unit:pluginUnits) {
        if (pluginChoice(unit.name,"")==0) { log("%s %s: off",unit.name,unit.version); continue; }
        const bool loaded=unit.init(&api);
        log("%s %s: %s",unit.name,unit.version,loaded ? "loaded" : "failed");
        failed+=!loaded;
    }
    return failed;
}
