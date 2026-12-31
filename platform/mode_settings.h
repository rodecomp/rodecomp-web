#pragma once
#include <string>
#include <string_view>
#include <cstring>

extern "C" {
int ui_read(const char* path,const char* key,unsigned char* dst,unsigned capacity);
int ui_write(const char* path,const char* key,const unsigned char* src,unsigned length);
void ui_flush();
int ui_exists(const char* path);
}

// Only the client's own preference namespaces exist, never arbitrary HKLM paths.
struct WindowKey {std::string name; bool writable, encoded;};
using HKEY=WindowKey*;
constexpr auto HKEY_LOCAL_MACHINE=nullptr;
constexpr DWORD KEY_ALL_ACCESS=0xf003f, KEY_QUERY_VALUE=1, REG_DWORD=4, REG_SZ=1, REG_BINARY=3, REG_OPTION_NON_VOLATILE=0;
constexpr LSTATUS ERROR_SUCCESS=0;
std::string settingsHex(std::string_view input);
// Defined once, in mode_settings.cpp, so that plugins can hook them.
LSTATUS RegOpenKeyExA(HKEY root,const char* path,DWORD options,DWORD access,HKEY* key);
LSTATUS RegCreateKeyExA(HKEY root,const char* path,DWORD,void*,DWORD options,DWORD access,void*,HKEY* key,DWORD* disposition);
LSTATUS RegSetValueExA(HKEY key,const char* name,DWORD,DWORD type,const BYTE* data,DWORD size);
LSTATUS RegQueryValueExA(HKEY key,const char* name,DWORD*,DWORD* type,BYTE* data,DWORD* size);
LSTATUS RegCloseKey(HKEY key);
