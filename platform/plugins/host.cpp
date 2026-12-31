// Runs desktop plugins that are linked into the client. scripts/plugin_units.py gives every
// function they hook a slot, and all calls of that function go through its slot.
#include "RoPlugin.h"
#include <list>
#include "Render/DX7/DeviceOwnerDX7.h"
#include "Render/Renderer.h"
#include "atlconv.h"
#include "mode_files.h"
#include "mode_settings.h"
#include <cmath>
#include <cstdarg>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <map>
#include <set>
#include <span>
#include <string>
#include <string_view>
#include <tuple>
#include <emscripten.h>
#include <unistd.h>

struct HookPoint {
    const void* function; // What &Class::Function gives.
    const void* virtualTarget; // What HookVirtual passes instead, or null.
    void** slot;
    const char* name;
};
struct PluginUnit { const char* name; const char* version; const char* needs; bool (*init)(const RoHostApi*); };
struct NamedFunction { const char* decorated; const char* name; };
struct SharedFunction { const char* plugin; const char* name; void (*function)(); }; // One that other plugins look up.
struct PluginModule { const char* plugin; void* handle; }; // The __ImageBase of a plugin that uses it.
extern "C" const HookPoint web_hook_points[];
extern "C" const unsigned web_hook_count;
extern const std::span<const PluginUnit> pluginUnits;
extern const std::span<const NamedFunction> namedFunctions;
extern const std::span<const SharedFunction> sharedFunctions;
extern const std::span<const PluginModule> pluginModules;

// Module.plugins holds the plugins that are on, each with all its settings: {ActorLookup:{Verify:false}}.
EM_JS(int,pluginOn,(const char* plugin),{ return UTF8ToString(plugin) in (Module['plugins'] ?? {}) ? 1 : 0; });
// A setting as text, or element `index` of a list. The caller frees it. Null when there is none.
EM_JS(char*,pluginSetting,(const char* plugin,const char* key,int index),{
    let value=Module['plugins']?.[UTF8ToString(plugin)]?.[UTF8ToString(key)];
    if (index>=0) value=value?.[index];
    return value===undefined ? 0 : stringToNewUTF8(String(typeof value==='boolean' ? Number(value) : value));
});
// Its settings as the desktop's settings file has them. The caller frees the text.
EM_JS(char*,pluginManifest,(const char* plugin),{
    const settings=Object.entries(Module['plugins'][UTF8ToString(plugin)]);
    return stringToNewUTF8(settings.map(([key,value]) => `[settings.${key}]\ndefault = ${JSON.stringify(value)}\n`).join('\n'));
});
// A file inside a plugin's DLL, copied once into the client's memory. Null when there is none.
EM_JS(void*,pluginResource,(const char* plugin,const char* id,DWORD* size),{
    const file=Module['resources']?.[UTF8ToString(plugin)]?.[UTF8ToString(id)];
    if (!file) return 0;
    const memory=_malloc(file.length);
    HEAPU8.set(file,memory);
    HEAPU32[size>>2]=file.length;
    return memory;
});
EM_JS(int,pluginSettingCount,(const char* plugin,const char* key),{
    const value=Module['plugins']?.[UTF8ToString(plugin)]?.[UTF8ToString(key)];
    return Array.isArray(value) ? value.length : 0;
});

namespace {
std::set<std::string_view> loaded;
const PluginUnit* starting;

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

// Plugins may keep the pointer, so each text stays for the life of the page.
const char* setting(const char* plugin,const char* key,int index=-1) {
    static std::map<std::tuple<std::string,std::string,int>,std::string> texts;
    const auto [found,added]=texts.try_emplace({plugin,key,index});
    if (added) {
        if (char* text=pluginSetting(plugin,key,index)) { found->second=text; std::free(text); }
        else log("%s: no setting %s",plugin,key);
    }
    return found->second.c_str();
}

// A file in the player's client folder. The page offers its System, SystemEN, AI, data and BGM folders.
const wchar_t* settingPath(const char* plugin,const char* key,int index=-1) {
    static std::map<const char*,std::wstring> paths; // setting() gives each text one lasting address.
    const char* text=setting(plugin,key,index);
    const auto [found,added]=paths.try_emplace(text);
    if (added) found->second=ATL::CA2WEX<>(text,CP_UTF8);
    return found->second.c_str();
}

bool replace(void* target,const void* replacement,const char* plugin) {
    void* original;
    return hook(target,replacement,&original,plugin);
}
// Only the functions in SYSTEM of scripts/plugin_units.py, which have a slot like the game's own.
bool hookSystem(const char*,const char* function,const void* detour,void** original,const char* plugin) {
    if (void* target=resolve(function)) return hook(target,detour,original,plugin);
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
    .SettingBool=[](const char* plugin,const char* key) { return std::atof(setting(plugin,key))!=0; },
    .SettingInt=[](const char* plugin,const char* key) { return std::atoll(setting(plugin,key)); },
    .SettingFloat=[](const char* plugin,const char* key) { return std::atof(setting(plugin,key)); },
    .SettingString=[](const char* plugin,const char* key) { return setting(plugin,key); },
    .SettingCount=pluginSettingCount,
    .SettingItem=[](const char* plugin,const char* key,int index) { return setting(plugin,key,index); },
    .SettingItemInt=[](const char* plugin,const char* key,int index) { return std::atoll(setting(plugin,key,index)); },
    .SettingPath=[](const char* plugin,const char* key) { return settingPath(plugin,key); },
    .SettingPathItem=[](const char* plugin,const char* key,int index) { return settingPath(plugin,key,index); },
    // Like a desktop plugin that cannot unload: the page starts the client again to change them.
    .SetPlugins=[](const char* names) { log("SetPlugins: a new process is needed for %s",names); return false; },
};
}

// For the preview scenes.
const RoHostApi* webPluginApi() { return &api; }
bool webPluginLoaded(const char* name) { return loaded.contains(name); }
HMODULE webStartingPlugin() { return const_cast<PluginUnit*>(starting); }

HMODULE webPluginModule(const char* name) {
    std::string_view wanted=name;
    if (wanted.ends_with(".dll")) wanted.remove_suffix(4);
    for (const auto& unit:pluginUnits) if (wanted==unit.name) return pluginOn(unit.name) ? reinterpret_cast<HMODULE>(const_cast<PluginUnit*>(&unit)) : nullptr;
    return nullptr;
}
INT (*webPluginFunction(HMODULE module,const char* name))() {
    const auto* unit=reinterpret_cast<const PluginUnit*>(module);
    if (unit<pluginUnits.data() || unit>=pluginUnits.data()+pluginUnits.size()) return GetProcAddress(module,name);
    for (const auto& item:sharedFunctions)
        if (!std::strcmp(item.plugin,unit->name) && !std::strcmp(item.name,name)) return reinterpret_cast<INT (*)()>(item.function);
    return nullptr;
}

BOOL GetModuleHandleExW(DWORD,const void*,HMODULE* module) {
    *module=reinterpret_cast<HMODULE>(const_cast<PluginUnit*>(pluginUnits.data()));
    return TRUE;
}
DWORD GetModuleFileNameW(HMODULE,wchar_t* path,DWORD capacity) {
    constexpr std::wstring_view name=L"plugins\\Plugin.dll"; // Only its folder is used.
    if (capacity<=name.size()) return capacity;
    *std::copy(name.begin(),name.end(),path)=0;
    return static_cast<DWORD>(name.size());
}
BOOL MoveFileExW(const wchar_t* from,const wchar_t* to,DWORD) {
    const std::string source(ATL::CW2AEX<>(from,CP_ACP)), target(ATL::CW2AEX<>(to,CP_ACP));
    return std::rename(web::writablePath(source).c_str(),web::writablePath(target).c_str())==0;
}
BOOL DeleteFileW(const wchar_t* path) { return DeleteFileA(ATL::CW2AEX<>(path,CP_ACP)); }

// A plugin's .ini file holds whole numbers, which the page keeps with the game's own window settings.
static std::string profileKey(const wchar_t* section,const wchar_t* file) {
    return settingsHex(std::string(ATL::CW2AEX<>(file,CP_UTF8))+'\\'+std::string(ATL::CW2AEX<>(section,CP_UTF8)));
}
UINT GetPrivateProfileIntW(const wchar_t* section,const wchar_t* key,INT otherwise,const wchar_t* file) {
    INT value;
    const int size=ui_read(profileKey(section,file).c_str(),ATL::CW2AEX<>(key,CP_UTF8),reinterpret_cast<BYTE*>(&value),sizeof(value));
    return size==sizeof(value) ? value : otherwise;
}
BOOL WritePrivateProfileStringW(const wchar_t* section,const wchar_t* key,const wchar_t* text,const wchar_t* file) {
    const auto value=static_cast<INT>(std::wcstol(text,nullptr,10));
    if (!ui_write(profileKey(section,file).c_str(),ATL::CW2AEX<>(key,CP_UTF8),reinterpret_cast<const BYTE*>(&value),sizeof(value))) return FALSE;
    ui_flush();
    return TRUE;
}

// Module.preview holds a preview scene's choices, under the names the desktop scenes and plugins read from their environment.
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
}

EM_JS(void,pageBeep,(),{ Module['beep']?.(); });
BOOL MessageBeep(UINT) { pageBeep(); return TRUE; }

// The page names keys by their place on the keyboard, so a scan code always means the same key.
UINT MapVirtualKeyA(UINT scan,UINT) {
    switch (scan) {
        case 0x11: return 'W';
        case 0x1E: return 'A';
        case 0x1F: return 'S';
        case 0x20: return 'D';
        default: return 0;
    }
}
static double cursorX,cursorY;
extern "C" EMSCRIPTEN_KEEPALIVE void web_mouse_move(double x,double y) { cursorX+=x; cursorY+=y; }
BOOL GetClientRect(HWND,RECT* area) {
    *area={0,0,g_renderer->viewport.width,g_renderer->viewport.height};
    return TRUE;
}
BOOL GetCursorPos(POINT* place) { *place={static_cast<LONG>(std::lround(cursorX)),static_cast<LONG>(std::lround(cursorY))}; return TRUE; }
BOOL SetCursorPos(int x,int y) { cursorX=x; cursorY=y; return TRUE; }
EM_JS(void,holdPointer,(int on),{ Module['holdPointer']?.(!!on); });
BOOL ClipCursor(const RECT* area) {
    static bool held;
    if (held!=!!area) holdPointer(held=!!area);
    return TRUE;
}

struct Resource { DWORD size; void* bytes; };
static void* findResource(HMODULE module,const std::string& id) {
    static std::map<std::pair<const char*,std::string>,Resource> resources;
    for (const auto& item:pluginModules) {
        if (item.handle!=reinterpret_cast<void*>(module)) continue;
        const auto [found,added]=resources.try_emplace({item.plugin,id});
        if (added) found->second.bytes=pluginResource(item.plugin,id.c_str(),&found->second.size);
        return found->second.bytes ? &found->second : nullptr;
    }
    return nullptr;
}
// An id below 65536 is a number, any other the address of a name, whose case does not matter.
void* FindResourceA(HMODULE module,const char* id,const char*) {
    const auto number=reinterpret_cast<std::uintptr_t>(id);
    if (number<65536) return findResource(module,std::to_string(number));
    std::string name(id);
    for (char& c:name) if (c>='a' && c<='z') c-=32;
    return findResource(module,name);
}
void* FindResourceW(HMODULE module,const wchar_t* id,const wchar_t*) {
    const auto number=reinterpret_cast<std::uintptr_t>(id);
    if (number<65536) return findResource(module,std::to_string(number));
    return FindResourceA(module,ATL::CW2AEX<>(id,CP_UTF8),nullptr);
}
DWORD SizeofResource(HMODULE,void* resource) { return static_cast<const Resource*>(resource)->size; }
void* LockResource(void* resource) { return static_cast<const Resource*>(resource)->bytes; }

namespace web {
std::string keptFile(const std::string& path) {
    const auto file=writablePath(path), name=settingsHex(path);
    if (file.empty() || ::access(file.c_str(),F_OK)==0) return file;
    std::string text(ui_read(name.c_str(),"FILE",nullptr,0),0);
    if (text.empty()) return file;
    ui_read(name.c_str(),"FILE",reinterpret_cast<BYTE*>(text.data()),text.size());
    if (std::FILE* output=std::fopen(file.c_str(),"wb")) { std::fwrite(text.data(),1,text.size(),output); std::fclose(output); }
    return file;
}
void keepFile(const std::string& path) {
    std::FILE* input=openFile(path.c_str(),"rb");
    if (!input) return;
    std::string text;
    char part[4096];
    while (const auto size=std::fread(part,1,sizeof(part),input)) text.append(part,size);
    std::fclose(input);
    if (ui_write(settingsHex(path).c_str(),"FILE",reinterpret_cast<const BYTE*>(text.data()),text.size())) ui_flush();
    else log("%s: too large to keep",path.c_str());
}
}

EM_JS(void,copyText,(const char* text),{ Module['copyText']?.(UTF8ToString(text)); });
EM_JS(char*,pastedText,(),{ return stringToNewUTF8(Module['pastedText']?.() ?? ""); });
void* SetClipboardData(UINT,void* memory) {
    copyText(ATL::CW2AEX<>(static_cast<const wchar_t*>(memory),CP_UTF8));
    std::free(memory); // Windows owns it from here on.
    return memory;
}
void* GetClipboardData(UINT) {
    static std::wstring text;
    char* pasted=pastedText();
    text=ATL::CA2WEX<>(pasted,CP_UTF8);
    std::free(pasted);
    return text.empty() ? nullptr : text.data();
}

int DeviceOwnerDX7::RestoreLostSurfaces() { return 0; }

// The browser paces frames, so the game's own frame sleep does not exist here.
extern "C" void SleepDelays_SetActive(bool) {}

// Called once by the page, before web_start. Like on the desktop, a plugin that fails is reported
// and takes the ones that need it with it, and the game starts without them.
extern "C" EMSCRIPTEN_KEEPALIVE void web_start_plugins() {
    for (const auto& unit:pluginUnits) {
        if (!pluginOn(unit.name)) continue;
        std::string_view needs=unit.needs, missing;
        for (size_t end;missing.empty() && (end=needs.find(','))!=needs.npos;needs.remove_prefix(end+1))
            if (!loaded.contains(needs.substr(0,end))) missing=needs.substr(0,end);
        if (!missing.empty()) { log("%s %s: failed, needs %.*s",unit.name,unit.version,static_cast<int>(missing.size()),missing.data()); continue; }
        if (std::FILE* file=web::openFile(("plugins\\"+std::string(unit.name)+".toml").c_str(),"wb")) {
            char* text=pluginManifest(unit.name);
            std::fputs(text,file);
            std::free(text);
            std::fclose(file);
        }
        starting=&unit;
        const bool started=unit.init(&api);
        starting=nullptr;
        log("%s %s: %s",unit.name,unit.version,started ? "loaded" : "failed");
        if (started) loaded.insert(unit.name);
    }
}
