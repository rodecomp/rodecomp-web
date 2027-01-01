#include "mode_platform.h"
#include "Render/DeviceContext/DeviceContext.h"
#include "Render/Textures/BitmapPixels.h"
#include "Render/Text/TextContext.h"
#include "text_style.h"
#include "mode_charset.h"
#include <emscripten.h>
#include <algorithm>
#include <cmath>
#include <map>
#include <stdexcept>
#include <string>
#include <string_view>

namespace {
// The client's font families (FontCache.cpp) that are not Korean. GDI heights cover the whole line, so the letters
// are smaller. For line heights from 8 to 32 these are the sizes Windows picks. Above that, the font's own ratio is
// close enough. Gulim, family 0, has a line as high as its letters.
struct Face { const char* name; double ratio; unsigned char letters[25]; };
constexpr Face arial{"Arial",2048./2288,{7,7,8,8,9,10,11,12,13,15,16,17,17,18,19,20,21,22,23,24,25,25,25,26,27}},
    tahoma{"Tahoma",2048./2472,{7,7,8,9,10,11,12,12,13,14,15,16,16,17,18,19,20,21,21,22,23,24,25,26,26}},
    verdana{"Verdana",2048./2489,{6,7,8,8,9,11,12,12,13,14,15,16,17,17,18,19,19,20,22,22,23,24,24,25,26}},korean{"",1,{}};
const Face& face(int family) {
    switch (family) {
    case 1: case 6: case 9: case 10: return arial;
    case 5: case 11: return tahoma;
    case 7: case 8: return verdana;
    default: return korean;
    }
}

// Worker DC handles are borrowed BitmapPixels, never native GDI objects.
EM_JS(int, layoutText, (const char* text,int length,double size,const char* face,int weight,int italic,unsigned page,
                         int x,int y,unsigned color,unsigned* dst,unsigned width,unsigned height,LONG* result,int soft), {
    const value=Module['textRun'](HEAPU8.subarray(text,text+length),page,{size,face:UTF8ToString(face),weight,italic:!!italic});
    if (result) {
        HEAP32[result>>2]=Math.ceil(value.width);
        HEAP32[(result>>2)+1]=Math.ceil(value.height);
    }
    if (!dst) return 0;
    const touched=Module['softText']=soft ? [] : undefined;
    return !!value.draw({pixels:HEAPU8.subarray(dst,dst+width*height*4),width,height},
                        {x,y,color:[color&255,(color>>8)&255,(color>>16)&255,255],key:true,soft:touched});
});
// What the last text touched, as pairs of SoftPixel. Without a place for them, only how many numbers there are.
EM_JS(unsigned, softText, (SoftPixel* out), {
    const touched=Module['softText'];
    if (out) HEAPU32.set(touched,out>>>2);
    return touched.length;
});
// How high the letters of any other font are for each pixel of its line.
EM_JS(double, letterRatio, (const char* face), {
    const run=Module['textRun'](new Uint8Array([84]),65001,{size:100,face:UTF8ToString(face),weight:400,italic:false});
    return 100/(run.ascent+run.descent);
});
double letters(const TextStyle& style) {
    const std::string_view name=style.face;
    if (style.height<0) return -style.height;
    const int height=std::max(1,style.height);
    if (name.empty()) return height;
    for (const Face* face:{&arial,&tahoma,&verdana})
        if (name==face->name) return height>=8 && height<=32 ? face->letters[height-8] : std::max(1.,std::floor(height*face->ratio));
    static std::map<std::string,double,std::less<>> ratios;
    auto found=ratios.find(name);
    if (found==ratios.end()) found=ratios.emplace(name,letterRatio(style.face)).first;
    return std::max(1.,std::floor(height*found->second));
}
TextStyle styleOf(int family,int height,bool bold,bool italic,unsigned page) {
    if (height < -512 || height>512) throw std::invalid_argument("Invalid font size");
    height=height ? std::abs(height) : 12;
    TextStyle style{face(family).name,height,bold ? 700 : 400,italic,page};
    if (adjustTextStyle) adjustTextStyle(style);
    return style;
}
}
void (*adjustTextStyle)(TextStyle&)=nullptr;
void (*keepSoftText)(const std::uint32_t*,std::uint32_t,const std::vector<SoftPixel>&)=nullptr;

TextContext::TextContext(CDC& surface):m_dc(nullptr),m_background(0xffffff),m_surface(&surface),
    m_family(0),m_height(12),m_charset(HANGUL_CHARSET),m_color(0),m_opaque(false),m_bold(0),m_italic(0) {
    if (!surface.GetDC(&m_dc) || !m_dc) throw std::runtime_error("Text surface unavailable");
}
TextContext::~TextContext() {m_surface->ReleaseDC(m_dc);}
void TextContext::SetColor(COLORREF color) {m_color=static_cast<int>(color&0xffffff);}
void TextContext::SetBackgroundColor(COLORREF color) {m_background=color&0xffffff;}
void TextContext::SetBackgroundMode(int mode) {m_opaque=mode==2;}
// Measure and Draw are the game's own (mode_language.py). They hand over texts in one alphabet each.
SIZE TextContext::MeasurePart(const char* text,int bytes,unsigned charset) {
    if (!text || bytes<0) throw std::invalid_argument("Invalid text measurement");
    const TextStyle style=styleOf(m_family,m_height,m_bold,m_italic,CodePage(charset));
    SIZE size{};
    layoutText(text,bytes,letters(style),style.face,style.weight,style.italic,style.page,0,0,0,nullptr,0,0,&size.cx,0);
    return size;
}
void TextContext::DrawPart(int x,int y,const char* text,int bytes,unsigned) {
    if (!text || bytes<0) throw std::invalid_argument("Invalid text draw");
    auto& bitmap=*static_cast<BitmapPixels*>(m_dc);
    if (!bitmap.pixels || uint64_t(bitmap.width)*bitmap.height>16777216) throw std::invalid_argument("Invalid text bitmap");
    if (m_opaque && bytes) {
        const SIZE extent=MeasurePart(text,bytes,m_charset);
        RECT bounds{x,y,x+extent.cx,y+extent.cy};
        m_surface->Fill(&bounds,m_background);
    }
    const TextStyle style=styleOf(m_family,m_height,m_bold,m_italic,CodePage(m_charset));
    if (layoutText(text,bytes,letters(style),style.face,style.weight,style.italic,style.page,x,y,m_color,bitmap.pixels,bitmap.width,bitmap.height,nullptr,keepSoftText!=nullptr)) bitmap.dirty=true;
    if (!keepSoftText) return;
    if (const unsigned count=softText(nullptr)/2) {
        std::vector<SoftPixel> touched(count);
        softText(touched.data());
        const unsigned color=m_color;
        keepSoftText(bitmap.pixels,0xff000000u|(color&255)<<16|(color&0xff00)|(color>>16&255),touched);
    }
}

extern "C" EMSCRIPTEN_KEEPALIVE int web_map_label(unsigned* pixels) {
    if (!pixels) return -1;
    std::memset(pixels,0,128*32*4);
    return layoutText("Test map",8,16,"",400,0,65001,8,4,0xffffff,pixels,128,32,nullptr,0)?0:-1;
}
