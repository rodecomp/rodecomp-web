#include "mode_files.h"
#include "atlconv.h"
#include <path_encoding.h>
#include <dirent.h>
#include <fnmatch.h>
#include <sys/stat.h>
#include <unistd.h>
#include <map>
#include <vector>

// Native code builds absolute paths from this prefix; the client directory is the root.
char g_applicationDirectory[0x80]=".";

namespace {
constexpr std::string_view saves="/saves/", loose="/loose/";

// Names that are not valid CP949 map each byte to one character, so they stay distinct.
std::string encodeName(std::string_view name) {
    if (auto converted=platform::cp949_to_utf8(name)) return *converted;
    std::string out;
    for (const unsigned char c:name) {
        if (c<128) out+=static_cast<char>(c);
        else {out+=static_cast<char>(0xc0|(c>>6));out+=static_cast<char>(0x80|(c&63));}
    }
    return out;
}
std::string decodeName(std::string_view name) {
    if (auto converted=platform::utf8_to_cp949(name)) return *converted;
    std::string out;
    for (size_t i=0;i<name.size();++i) {
        const auto c=static_cast<unsigned char>(name[i]);
        if (c<128 || i+1==name.size()) out+=name[i];
        else out+=static_cast<char>(((c&3)<<6)|(name[++i]&63));
    }
    return out;
}
std::string within(std::string_view root,const std::string& path) { return std::string(root)+path; }
bool exists(const std::string& path) { return ::access(path.c_str(),F_OK)==0; }
bool makeParents(const std::string& path) {
    for (auto end=path.find('/',1);end!=path.npos;end=path.find('/',end+1))
        if (::mkdir(path.substr(0,end).c_str(),0700) && errno!=EEXIST) return false;
    return true;
}
std::optional<std::string> locate(const char* path) {
    const auto name=web::nativePath(path ? path : "");
    if (!name) return std::nullopt;
    if (name->empty()) return "/saves";
    for (const auto root:{saves,loose}) if (auto file=within(root,*name);exists(file)) return file;
    return std::nullopt;
}
struct Search { std::vector<WIN32_FIND_DATAA> found; size_t next=0; };
}

std::optional<std::string> web::nativePath(std::string_view path) {
    if (path.empty() || path.find(':')!=path.npos || path.find('\0')!=path.npos) return std::nullopt;
    // Convert first: a CP949 trail byte may equal a backslash.
    const auto text=encodeName(path);
    std::vector<std::string_view> parts;
    for (size_t begin=0;begin<=text.size();) {
        const auto end=std::min(text.find_first_of("\\/",begin),text.size());
        const auto part=std::string_view(text).substr(begin,end-begin);
        if (part=="..") {
            if (parts.empty()) return std::nullopt;
            parts.pop_back();
        } else if (!part.empty() && part!=".") parts.push_back(part);
        begin=end+1;
    }
    std::string out;
    for (const auto part:parts) {
        if (!out.empty()) out+='/';
        out+=part;
    }
    return out;
}

std::FILE* web::openFile(const char* path,const char* mode) {
    if (mode[0]=='r' && !std::strchr(mode,'+')) {
        const auto file=locate(path);
        struct stat status{};
        // Unlike Windows, the C library would open a directory.
        return file && ::stat(file->c_str(),&status)==0 && S_ISREG(status.st_mode) ? std::fopen(file->c_str(),mode) : nullptr;
    }
    const auto file=writablePath(path ? path : "");
    return file.empty() ? nullptr : std::fopen(file.c_str(),mode);
}
std::string web::readablePath(const std::string& path) { return locate(path.c_str()).value_or(""); }
std::string web::writablePath(std::string_view path) {
    const auto name=nativePath(path);
    if (!name || name->empty()) return {};
    auto file=within(saves,*name);
    return makeParents(file) ? file : std::string();
}

extern "C" std::FILE* webOpenFile(const char* path,const char* mode) { return web::openFile(path,mode); }
extern "C" std::FILE* webReopenFile(const char* path,const char* mode,std::FILE* file) {
    std::fclose(file);
    return web::openFile(path,mode);
}
void splitNativePath(const char* path,char* directory,size_t directorySize,char* name,size_t nameSize,char* extension,size_t extensionSize) {
    const std::string_view text(path);
    const auto copy=[](char* out,size_t capacity,std::string_view part) {
        if (part.size()>=capacity) throw std::length_error("Native path component too long");
        std::memcpy(out,part.data(),part.size());
        out[part.size()]=0;
    };
    // CP949 trail bytes may equal a separator, so walk whole characters.
    size_t base=0,dot=text.npos;
    for (size_t i=0;i<text.size();++i) {
        const auto c=static_cast<unsigned char>(text[i]);
        if (c>=0x81 && c<=0xfe && i+1<text.size()) ++i;
        else if (c=='\\' || c=='/') {base=i+1;dot=text.npos;}
        else if (c=='.') dot=i;
    }
    dot=std::min(dot,text.size());
    copy(directory,directorySize,text.substr(0,base));
    copy(name,nameSize,text.substr(base,dot-base));
    copy(extension,extensionSize,text.substr(dot));
}

int _access(const char* path,int) { return locate(path) ? 0 : -1; }
int _access_s(const char* path,int) { return locate(path) ? 0 : ENOENT; }
int _mkdir(const char* path) {
    const auto name=web::nativePath(path ? path : "");
    if (!name || locate(path)) return -1;
    const auto directory=within(saves,*name);
    return makeParents(directory) ? ::mkdir(directory.c_str(),0700) : -1;
}
int _unlink(const char* path) {
    const auto name=web::nativePath(path ? path : "");
    return name ? ::unlink(within(saves,*name).c_str()) : -1;
}
int _rmdir(const char* path) {
    const auto name=web::nativePath(path ? path : "");
    return name && !name->empty() ? ::rmdir(within(saves,*name).c_str()) : -1;
}
std::FILE* _wfopen(const wchar_t* path,const wchar_t* mode) {
    // Names are CP949 whatever language the client shows. Others keep the client's own code page.
    const ATL::CW2AEX<> korean(path,949);
    const bool exact=std::wstring_view(ATL::CA2WEX<>(korean,949))==path;
    return web::openFile(exact ? korean : ATL::CW2AEX<>(path,CP_ACP),ATL::CW2AEX<>(mode,CP_ACP));
}

HANDLE FindFirstFileA(const char* pattern,WIN32_FIND_DATAA* output) {
    const auto name=web::nativePath(pattern ? pattern : "");
    if (!name || name->empty()) return INVALID_HANDLE_VALUE;
    const auto split=name->rfind('/');
    const auto directory=split==name->npos ? std::string() : name->substr(0,split);
    auto match=split==name->npos ? *name : name->substr(split+1);
    if (match=="*.*") match="*";
    std::map<std::string,bool> names;
    for (const auto root:{saves,loose}) {
        const auto base=within(root,directory);
        auto* entries=::opendir(base.c_str());
        if (!entries) continue;
        while (const auto* entry=::readdir(entries)) {
            const std::string_view text=entry->d_name;
            if (text!="." && text!=".." && ::fnmatch(match.c_str(),entry->d_name,FNM_CASEFOLD|FNM_NOESCAPE)==0)
                names.emplace(text,entry->d_type==DT_DIR);
        }
        ::closedir(entries);
    }
    auto search=std::make_unique<Search>();
    for (const auto& [file,isDirectory]:names) {
        const auto native=decodeName(file);
        WIN32_FIND_DATAA found{isDirectory ? FILE_ATTRIBUTE_DIRECTORY : FILE_ATTRIBUTE_NORMAL,{}};
        if (native.size()>=sizeof(found.cFileName)) continue;
        std::memcpy(found.cFileName,native.data(),native.size());
        search->found.push_back(found);
    }
    if (!FindNextFileA(search.get(),output)) return INVALID_HANDLE_VALUE;
    return search.release();
}
BOOL FindNextFileA(HANDLE handle,WIN32_FIND_DATAA* output) {
    auto* search=static_cast<Search*>(handle);
    if (search->next==search->found.size()) return FALSE;
    *output=search->found[search->next++];
    return TRUE;
}
BOOL FindClose(HANDLE handle) {
    if (handle==INVALID_HANDLE_VALUE) return FALSE;
    delete static_cast<Search*>(handle);
    return TRUE;
}
BOOL CreateDirectoryA(const char* path,void*) { return _mkdir(path)==0; }
BOOL CopyFileA(const char* from,const char* to,BOOL failIfExists) {
    if (failIfExists && _access(to,0)==0) return FALSE;
    auto* input=web::openFile(from,"rb");
    if (!input) return FALSE;
    auto* output=web::openFile(to,"wb");
    bool copied=output!=nullptr;
    char buffer[4096];
    while (copied) {
        const auto size=std::fread(buffer,1,sizeof(buffer),input);
        if (!size) break;
        copied=std::fwrite(buffer,1,size,output)==size;
    }
    copied=copied && !std::ferror(input);
    std::fclose(input);
    if (output && std::fclose(output)) copied=false;
    return copied;
}
BOOL DeleteFileA(const char* path) { return _unlink(path)==0; }
