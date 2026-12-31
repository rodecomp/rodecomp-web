#include "mode_files.h"
#include "Archive/PakRegistry.h"
#include "File/File.h"
#include "File/ResourcePath.h"
#include <cerrno>
#include <algorithm>
#include <string_view>
#include <sys/stat.h>

namespace {
constexpr std::uint32_t limit=64u*1024*1024;
// The content owner stages ready files under /archive and /loose. The two
// roots are private MEMFS directories, never host mounts. Writes stay separate.
bool normalize(std::string& path) {
    std::replace(path.begin(),path.end(),'\\','/');
    if (path.empty() || path.front()=='/' || path.find(':')!=path.npos) return false;
    for (size_t pos=0;;) {
        auto end=path.find('/',pos);
        auto part=std::string_view(path).substr(pos,end-pos);
        if (part.empty() || part=="." || part=="..") return false;
        if (end==path.npos) return true;
        pos=end+1;
    }
}
std::FILE* file(HANDLE handle) {return static_cast<std::FILE*>(handle);}
std::FILE* readReady(const std::string& path,bool loose) {
    if (!loose) {
        if (auto* f=std::fopen(("/archive/"+path).c_str(),"rb")) return f;
        if (errno!=ENOENT) return nullptr;
    }
    return std::fopen(("/loose/"+path).c_str(),"rb");
}
}

// The content store mounts and decodes archives before the client starts, so the
// native registry stays empty and answers from the mounted files.
PakRegistry g_pakRegistry;
PakRegistry::~PakRegistry() = default;
bool PakRegistry::Add(const char*) { return false; }
void PakRegistry::ApplyAuxiliary(const void*,std::uint32_t) {}
bool ResourceExists(const char* filename,bool looseOnly) {
    return filename && g_pakRegistry.Exists((std::string("data/")+filename).c_str(),looseOnly);
}
bool PakRegistry::Exists(const char* filename,bool looseOnly) const {
    const auto path=web::nativePath(filename);
    if (!path) return false;
    auto* f=readReady(*path,looseOnly);
    if (!f) return false;
    LARGE_INTEGER size{};
    const bool valid=GetFileSizeEx(f,&size);
    std::fclose(f);
    return valid;
}

static void* readAll(std::FILE* f,std::uint32_t* size) {
    if (!f) return nullptr;
    LARGE_INTEGER bytes{};
    void* data=GetFileSizeEx(f,&bytes) ? std::malloc(bytes.LowPart+8) : nullptr;
    if (data && std::fread(data,1,bytes.LowPart,f)!=bytes.LowPart) { std::free(data); data=nullptr; }
    std::fclose(f);
    if (data && size) *size=bytes.LowPart;
    return data;
}
void* PakRegistry::Read(const char* filename,std::uint32_t* size,bool looseOnly) {
    const auto path=web::nativePath(filename);
    return path ? readAll(readReady(*path,looseOnly),size) : nullptr;
}
void* PakRegistry::ReadLooseResource(const char* filename,std::uint32_t* size) { return Read(filename,size,true); }
BOOL PakRegistry::Free(void* data) { std::free(data); return TRUE; }

HANDLE CreateFileA(const char* path,DWORD access,DWORD,void*,DWORD disposition,DWORD,HANDLE) {
    const auto name=web::nativePath(path);
    if (access!=GENERIC_READ || disposition!=OPEN_EXISTING || !name) return INVALID_HANDLE_VALUE;
    auto* f=readReady(*name,true);
    if (!f) return INVALID_HANDLE_VALUE;
    LARGE_INTEGER size{};
    if (!GetFileSizeEx(f,&size)) {std::fclose(f);return INVALID_HANDLE_VALUE;}
    return f;
}
BOOL GetFileSizeEx(HANDLE handle,LARGE_INTEGER* result) {
    struct stat status{};
    if (fstat(fileno(file(handle)),&status) || !S_ISREG(status.st_mode) || status.st_size<0 || status.st_size>limit) return FALSE;
    result->QuadPart=status.st_size;
    return TRUE;
}

bool CFile::OpenWrite(const char* path,CRenderSystemBase*) {return Open(path,1,false,false);}
bool CFile::Open(const char* path,int mode,bool resource,bool loose) {
    Close();
    m_position=m_size=0;
    if (!path || (mode!=0 && !(mode&1))) return false;
    std::string name(path);
    if (mode && !normalize(name)) return false;
    if (!mode && resource) name.insert(0,"data/");
    const auto resolved=web::nativePath(name);
    if (!resolved) return false;
    name=*resolved;
    if (mode) {
        const auto output="/saves/"+name;
        for (auto end=output.find('/',1);end!=output.npos;end=output.find('/',end+1)) {
            if (mkdir(output.substr(0,end).c_str(),0700) && errno!=EEXIST) return false;
        }
        auto* f=std::fopen(output.c_str(),"w+b");
        if (!f) return false;
        m_handle=f;
    } else {
        auto* f=readReady(name,loose);
        if (!f && errno==ENOENT) f=std::fopen(("/saves/"+name).c_str(),"rb");
        if (!f) return false;
        LARGE_INTEGER size{};
        if (!GetFileSizeEx(f,&size)) {std::fclose(f);return false;}
        auto* data=std::malloc(std::max<DWORD>(1,size.LowPart));
        const bool ok=data && std::fread(data,1,size.LowPart,f)==size.LowPart;
        std::fclose(f);
        if (!ok) {std::free(data);return false;}
        m_data=data; m_size=size.LowPart;
    }
    m_path=std::move(name);
    return true;
}
void CFile::Close() {
    if (m_handle!=INVALID_HANDLE_VALUE) std::fclose(file(m_handle));
    m_handle=INVALID_HANDLE_VALUE;
    // Native callers still read the size after closing.
    std::free(m_data); m_data=nullptr;
}
bool CFile::Write(const void* data,std::uint32_t bytes) {
    if (m_handle==INVALID_HANDLE_VALUE || bytes>limit-m_position || (!data && bytes)) return false;
    if (bytes && std::fwrite(data,1,bytes,file(m_handle))!=bytes) return false;
    m_position+=bytes; m_size=std::max(m_size,m_position);return true;
}
bool CFile::Read(void* data,std::uint32_t bytes) {
    if (bytes>m_size-m_position || (!data && bytes)) return false;
    if (m_data) {if (bytes) std::memcpy(data,static_cast<char*>(m_data)+m_position,bytes);}
    else if (m_handle==INVALID_HANDLE_VALUE || (bytes && std::fread(data,1,bytes,file(m_handle))!=bytes)) return false;
    m_position+=bytes; return true;
}
bool CFile::Peek(void* data,std::uint32_t bytes) {
    const auto position=m_position;
    return Read(data,bytes) && Seek(position,SEEK_SET);
}
bool CFile::Seek(std::uint32_t distance,DWORD origin) {
    if (origin>SEEK_END || (!m_data && m_handle==INVALID_HANDLE_VALUE)) return false;
    const std::int64_t base=origin==SEEK_END?m_size:origin==SEEK_CUR?m_position:0;
    const auto next=base+static_cast<std::int32_t>(distance);
    if (next<0 || next>m_size || (!m_data && std::fseek(file(m_handle),next,SEEK_SET))) return false;
    m_position=next;return true;
}
void* CFile::ReadPtr(std::uint32_t bytes) {
    if (!m_data || bytes>m_size-m_position) return nullptr;
    auto* result=static_cast<char*>(m_data)+m_position;
    m_position+=bytes;return result;
}
bool CFile::IsEOF() const {return m_position>=m_size;}
