#include "runtime.h"
#include "platform/mode_platform.h"
#include "File/File.h"
#include <array>

UINT g_textCodePage=949;

// The worker stages only digest-verified records, never an entire archive.
// Each CFile owns its backing bytes through decoding and frees them on return.
extern "C" int web_load_ready(const uint8_t* label,uint32_t length) {
    constexpr std::array names={"texture/corners.bmp","sprite/probe.spr","sprite/probe.act",
                                "probe.rsw","model/marker.rsm","probe.gnd","probe.gat"};
    std::array<CFile,names.size()> files;
    std::array<const uint8_t*,names.size()> bytes{};
    uint32_t remaining=32*1024*1024;
    for (size_t i=0;i<names.size();++i) {
        auto& file=files[i];
        if (!file.Open(names[i],0,true,false) || !file.GetSize() || file.GetSize()>remaining) return -3;
        remaining-=file.GetSize();
        bytes[i]=static_cast<const uint8_t*>(file.ReadPtr(file.GetSize()));
        if (!bytes[i]) return -3;
    }
    return web_load(bytes[0],files[0].GetSize(),bytes[1],files[1].GetSize(),bytes[2],files[2].GetSize(),
                    bytes[3],files[3].GetSize(),bytes[4],files[4].GetSize(),bytes[5],files[5].GetSize(),
                    bytes[6],files[6].GetSize(),label,length);
}
