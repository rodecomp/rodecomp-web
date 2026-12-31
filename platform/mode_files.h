#pragma once
#include "mode_platform.h"
#include <cstdio>
#include <optional>
#include <string>
#include <string_view>

// Native relative paths live in private memory directories: installed loose files
// are read-only under /loose, and everything the client writes goes to /saves.
namespace web {
// Resolve separators, "." and ".." inside the client directory, then convert the
// native CP949 name to UTF-8. Paths that leave the directory have no result.
std::optional<std::string> nativePath(std::string_view path);
std::FILE* openFile(const char* path,const char* mode);
// The memory file behind a native path opened for writing, or an empty string.
std::string writablePath(std::string_view path);
// The file behind a native path that exists, or an empty string.
std::string readablePath(const std::string& path);
}

void splitNativePath(const char* path,char* directory,size_t directorySize,char* name,size_t nameSize,char* extension,size_t extensionSize);
// Native client paths never have a drive.
inline void _splitpath_s(const char* path,char* drive,size_t driveSize,char* directory,size_t directorySize,
                         char* name,size_t nameSize,char* extension,size_t extensionSize) {
    if (driveSize) drive[0]=0;
    splitNativePath(path,directory,directorySize,name,nameSize,extension,extensionSize);
}
int _access(const char* path,int mode);
int _access_s(const char* path,int mode);
int _mkdir(const char* path);
int _unlink(const char* path);
int _rmdir(const char* path);
// Saved files are always writable.
constexpr int _S_IWRITE=0x80;
inline int _chmod(const char* path,int) { return _access(path,0); }
std::FILE* _wfopen(const wchar_t* path,const wchar_t* mode);

struct WIN32_FIND_DATAA { DWORD dwFileAttributes; char cFileName[260]; };
constexpr DWORD FILE_ATTRIBUTE_DIRECTORY=16;
HANDLE FindFirstFileA(const char* pattern,WIN32_FIND_DATAA* found);
BOOL FindNextFileA(HANDLE search,WIN32_FIND_DATAA* found);
BOOL FindClose(HANDLE search);
BOOL CreateDirectoryA(const char* path,void*);
BOOL CopyFileA(const char* from,const char* to,BOOL failIfExists);
BOOL DeleteFileA(const char* path);
