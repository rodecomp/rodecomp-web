// SmoothText: text on a control without a background, such as the lines of an NPC dialog, is drawn on a surface where a
// pixel is either empty (opaque magenta) or filled, and that surface is copied onto the window. The edges of letters are
// lost there, while text drawn straight on a background has them.
// - keepSoftText (platform/mode_text.cpp): remembers how much of each empty pixel a text covers.
// - CDCBitmap::CopyFrom and BlendFrom: after the game's copy, blends those pixels with what was under them. Where the
//   target is empty too, they are remembered for its own copy.
// - CDCBitmap::Fill and web::freeBitmap: forget the pixels that are gone.
// A remembered pixel only counts while the surface still has what the text left there, so drawing over it is safe.
// Surfaces that reach the screen without being copied keep their hard edges: their textures have one bit of alpha.
// Strength: browsers draw small letters with little coverage, Chromium less than Firefox. It raises the middle values.
#include "RoPlugin.h"
#include "mode_images.h"
#include "text_style.h"

#include "Render/DeviceContext/DCBitmap.h"

#include <array>
#include <cmath>
#include <unordered_map>

namespace {
constexpr const char* kName="SmoothText";
constexpr std::uint32_t kEmpty=0xffff00ff, kOpaque=0xff000000;

struct Soft { std::uint32_t left, color, coverage; }; // left: what the surface has there
struct Mixed { std::uint32_t under, result; };
struct Surface {
    std::unordered_map<std::uint32_t,Soft> soft;
    std::unordered_map<std::uint32_t,Mixed> mixed; // A control may be copied again without its window being painted again.
};
std::unordered_map<const std::uint32_t*,Surface> g_surfaces;
std::array<std::uint32_t,256> g_strength; // The coverage to draw with, by the browser's.

void (CDCBitmap::*g_copy)(int,int,int,int,int,int,const CDCBitmap&);
void (CDCBitmap::*g_blend)(std::uint32_t,std::uint32_t,int,int,const CDCBitmap&);
void (CDCBitmap::*g_fill)(const RECT*,std::uint32_t);

// The game changes the alpha of finished pixels, which has no meaning in these surfaces.
bool same(std::uint32_t left,std::uint32_t right) { return ((left^right)&0xffffff)==0; }

const Soft* softAt(const Surface& surface,const std::uint32_t* pixels,std::uint32_t index) {
    const auto found=surface.soft.find(index);
    return found!=surface.soft.end() && same(pixels[index],found->second.left) ? &found->second : nullptr;
}

std::uint32_t mix(std::uint32_t under,std::uint32_t color,std::uint32_t coverage) {
    std::uint32_t result=kOpaque;
    for (int shift=0;shift<24;shift+=8)
        result|=(((color>>shift&255)*coverage+(under>>shift&255)*(255-coverage)+127)/255)<<shift;
    return result;
}

void Keep(const std::uint32_t* pixels,std::uint32_t color,const std::vector<SoftPixel>& touched) {
    auto& soft=g_surfaces[pixels].soft;
    for (const auto [index,drawn]:touched) {
        const auto coverage=g_strength[std::min(drawn,255u)];
        const auto found=soft.find(index);
        // Two letters may share a pixel that both leave empty.
        const auto before=found!=soft.end() && same(pixels[index],found->second.left) && same(color,found->second.color) ? found->second.coverage : 0;
        soft[index]={pixels[index],color,std::max(before,coverage)};
    }
}
void Freed(const std::uint32_t* pixels) { g_surfaces.erase(pixels); }

struct Hook : CDCBitmap {
    // `copy` is the game's. The area is the one it copies, from the source's sourceX, sourceY to x, y here.
    template<class Copy> void Blended(int x,int y,int sourceX,int sourceY,int width,int height,const CDCBitmap& source,Copy copy) {
        const auto& from=source.m_bitmap;
        const auto& to=this->m_bitmap;
        const auto found=g_surfaces.find(from.pixels);
        if (found==g_surfaces.end() || found->second.soft.empty() || source.m_alpha || this->m_alpha || !to.pixels || to.pixels==from.pixels) return copy();
        struct Change { std::uint32_t index, under; Soft soft; };
        std::vector<Change> changes;
        // References into the map stay valid when it grows.
        const Surface& known=found->second;
        Surface& target=g_surfaces[to.pixels];
        for (const auto& [index,soft]:known.soft) {
            const int column=index%from.width-sourceX, row=index/from.width-sourceY;
            const int left=x+column, top=y+row;
            if (column<0 || row<0 || column>=width || row>=height || left<0 || top<0 || left>=int(to.width) || top>=int(to.height)) continue;
            if (!same(from.pixels[index],soft.left)) continue;
            const std::uint32_t at=top*to.width+left;
            std::uint32_t under=to.pixels[at];
            if (softAt(target,to.pixels,at)) under=kEmpty;
            else if (const auto again=target.mixed.find(at); again!=target.mixed.end() && same(under,again->second.result)) under=again->second.under;
            changes.push_back({at,under,soft});
        }
        copy();
        for (const auto& [at,under,soft]:changes) {
            if (same(under,kEmpty)) target.soft[at]={to.pixels[at],soft.color,soft.coverage};
            else {
                const auto result=mix(under,soft.color,soft.coverage);
                to.pixels[at]=result;
                target.mixed[at]={under,result};
            }
        }
    }
    void CopyDetour(int x,int y,int sourceX,int sourceY,int width,int height,const CDCBitmap& source) {
        Blended(x,y,sourceX,sourceY,width,height,source,[&] { (this->*g_copy)(x,y,sourceX,sourceY,width,height,source); });
    }
    void BlendDetour(std::uint32_t x,std::uint32_t y,int width,int height,const CDCBitmap& source) {
        // The game draws nothing that starts outside.
        const bool inside=x<this->m_bitmap.width && y<this->m_bitmap.height;
        Blended(x,y,0,0,inside ? width : 0,inside ? height : 0,source,[&] { (this->*g_blend)(x,y,width,height,source); });
    }
    void FillDetour(const RECT* area,std::uint32_t color) {
        if (const auto found=g_surfaces.find(this->m_bitmap.pixels); found!=g_surfaces.end()) {
            if (!area) g_surfaces.erase(found);
            else {
                const auto gone=[&](const auto& entry) {
                    const LONG column=entry.first%this->m_bitmap.width, row=entry.first/this->m_bitmap.width;
                    return column>=area->left && column<area->right && row>=area->top && row<area->bottom;
                };
                std::erase_if(found->second.soft,gone);
                std::erase_if(found->second.mixed,gone);
            }
        }
        (this->*g_fill)(area,color);
    }
};
}

RO_PLUGIN_EXPORT bool RoPlugin_Init(const RoHostApi* host) {
    const double power=1/(1+host->SettingInt(kName,"Strength")/100.);
    for (int i=0;i<256;++i) g_strength[i]=std::lround(255*std::pow(i/255.,power));
    keepSoftText=&Keep;
    web::bitmapFreed=&Freed;
    return ro::HookVirtual<&CDCBitmap::CopyFrom>(host,&Hook::CopyDetour,g_copy,kName) &&
           ro::HookVirtual<&CDCBitmap::BlendFrom>(host,&Hook::BlendDetour,g_blend,kName) &&
           ro::HookVirtual<&CDCBitmap::Fill>(host,&Hook::FillDetour,g_fill,kName);
}
