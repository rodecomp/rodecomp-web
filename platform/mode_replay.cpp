#include "mode_platform.h"
#include <cerrno>
#include <dirent.h>
#include <memory>
#include <string_view>
#include <sys/stat.h>
constexpr std::uint16_t MAKEWORD(std::uint8_t lo,std::uint8_t hi) {return lo | (hi<<8);}
constexpr std::uint32_t MAKELONG(std::uint16_t lo,std::uint16_t hi) {return lo | (std::uint32_t(hi)<<16);}
#include "Replay.inc"

bool ReplayFileList::Refresh() {
    Clear();
    std::unique_ptr<DIR,decltype(&closedir)> folder(opendir("/Replay"),closedir);
    if (!folder) return errno==ENOENT;
    std::vector<ReplayFileEntry> found;
    for (;;) {
        errno=0;
        auto* entry=readdir(folder.get());
        if (!entry) {
            if (errno) return false;
            break;
        }
        std::string_view name(entry->d_name);
        if (!name.ends_with(".rrf") || name.size()>=sizeof(ReplayFileEntry::name) ||
            name.find('\\')!=name.npos) continue;
        struct stat info{};
        if (lstat((std::string("/Replay/")+entry->d_name).c_str(),&info)!=0) return false;
        if (!S_ISREG(info.st_mode)) continue;
        auto& item=found.emplace_back();
        std::memcpy(item.name,entry->d_name,name.size()+1);
        if (name.size()==23) {
            char number[5]{};
            std::memcpy(number,item.name+15,4);
            item.index=std::atoi(number);
        }
    }
    files.swap(found);
    return true;
}
