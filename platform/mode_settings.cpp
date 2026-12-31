#include <emscripten.h>

EM_JS(int, ui_read, (const char* path,const char* key,unsigned char* dst,unsigned capacity), {
    const bytes=Module['uiSettings'].read(UTF8ToString(path),UTF8ToString(key));
    if (!bytes) return 0;
    if (bytes.length<=capacity) HEAPU8.set(bytes,dst);
    return bytes.length;
});
EM_JS(int, ui_write, (const char* path,const char* key,const unsigned char* src,unsigned length), {
    return Module['uiSettings'].write(UTF8ToString(path),UTF8ToString(key),HEAPU8.subarray(src,src+length));
});
EM_JS(int, saveChatDownload, (const char* name,unsigned nameSize,unsigned page,const char* text,unsigned size), {
    return Module['saveChat'](HEAPU8.slice(name,name+nameSize),page,HEAPU8.slice(text,text+size)) ? 1 : 0;
});
EM_JS(void, ui_flush, (), {Module['uiSettings'].flush();});
EM_JS(int, ui_exists, (const char* path), {return Module['uiSettings'].has(UTF8ToString(path));});

#include "mode_platform.h"
#include "mode_settings.h"

std::string settingsHex(std::string_view input) {
    std::string name;
    name.reserve(input.size()*2);
    for (unsigned char c:input) {
        constexpr char hex[]="0123456789abcdef";
        name+=hex[c>>4];name+=hex[c&15];
    }
    return name;
}
static LSTATUS openWindowKey(const char* path,HKEY* out,bool write,DWORD* disposition) {
    // Native callers may close the handle of a key that failed to open.
    *out=nullptr;
    std::string_view input(path);
    // Startup sets this root key. Before that, native paths have no prefix.
    constexpr std::string_view root="Software\\Gravity Soft\\Ragnarok";
    if (input.starts_with(root) && (input.size()==root.size() || input[root.size()]=='\\')) input.remove_prefix(root.size());
    const bool bookmarks=input.starts_with("\\BookMark\\");
    if (!input.empty() && input!="Software\\Gravity Soft\\RenewSetup" && input!="\\UIRectInfo" && input!="\\NeoCash" && input!="\\Navigation" &&
        !input.starts_with("\\ShortcutItem\\") && !bookmarks) return 5;
    if (input.size()>480) return 87;
    // The client's root key has an empty path, which the store cannot hold.
    auto name=settingsHex(input.empty() ? "\\" : input);
    const bool exists=ui_exists(name.c_str());
    if (!write && !exists) return 2;
    if (disposition) *disposition=exists?2:1;
    // Bookmark values are named after books, in the game's encoding.
    *out=new WindowKey{std::move(name),write,bookmarks};
    return ERROR_SUCCESS;
}
LSTATUS RegOpenKeyExA(HKEY,const char* path,DWORD,DWORD,HKEY* key) {
    return openWindowKey(path,key,false,nullptr);
}
LSTATUS RegCreateKeyExA(HKEY,const char* path,DWORD,void*,DWORD,DWORD,void*,HKEY* key,DWORD* disposition) {
    return openWindowKey(path,key,true,disposition);
}
LSTATUS RegSetValueExA(HKEY key,const char* name,DWORD,DWORD type,const BYTE* data,DWORD size) {
    if (!key->writable || !((type==REG_DWORD && size==4)||(type==REG_SZ && size==32))) return 87;
    const auto value=key->encoded ? settingsHex(name) : std::string(name);
    return ui_write(key->name.c_str(),value.c_str(),data,size)?ERROR_SUCCESS:112;
}
LSTATUS RegQueryValueExA(HKEY key,const char* name,DWORD*,DWORD* type,BYTE* data,DWORD* size) {
    const auto value=key->encoded ? settingsHex(name) : std::string(name);
    auto count=static_cast<DWORD>(ui_read(key->name.c_str(),value.c_str(),data,*size));
    if (!count) return 2;
    auto capacity=*size;
    *size=count;
    if (type) *type=count==4?REG_DWORD:REG_SZ;
    return count>capacity?234:ERROR_SUCCESS;
}
LSTATUS RegCloseKey(HKEY key) {
    if (!key) return 6;
    if (key->writable) ui_flush();
    delete key;
    return ERROR_SUCCESS;
}
