#include "mode_platform.h"
#include "Render/DeviceContext/DeviceContext.h"
#include "Render/Textures/BitmapPixels.h"
#include "Render/Text/TextContext.h"
#include <emscripten.h>
#include <algorithm>
#include <cmath>
#include <stdexcept>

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
double letters(const Face& face,int height) {
    if (!*face.name) return height;
    return height>=8 && height<=32 ? face.letters[height-8] : std::max(1.,std::floor(height*face.ratio));
}

// Worker DC handles are borrowed BitmapPixels, never native GDI objects.
EM_JS(int, layoutText, (const char* text,int length,double size,const char* face,int bold,int italic,unsigned page,
                         int x,int y,unsigned color,unsigned* dst,unsigned width,unsigned height,LONG* result), {
    const value=Module['textRun'](HEAPU8.subarray(text,text+length),page,{size,face:UTF8ToString(face),bold:!!bold,italic:!!italic});
    if (result) {
        HEAP32[result>>2]=Math.ceil(value.width);
        HEAP32[(result>>2)+1]=Math.ceil(value.height);
    }
    if (!dst) return 0;
    return !!value.draw({pixels:HEAPU8.subarray(dst,dst+width*height*4),width,height},
                        {x,y,color:[color&255,(color>>8)&255,(color>>16)&255,255],key:true});
});
}

TextContext::TextContext(CDC& surface):m_dc(nullptr),m_background(0xffffff),m_surface(&surface),
    m_family(0),m_height(12),m_charset(949),m_color(0),m_opaque(false),m_bold(0),m_italic(0) {
    if (!surface.GetDC(&m_dc) || !m_dc) throw std::runtime_error("Text surface unavailable");
}
TextContext::~TextContext() {m_surface->ReleaseDC(m_dc);}
void TextContext::SetFont(int family,int height,unsigned char bold,unsigned char italic) {
    if (height < -512 || height>512) throw std::invalid_argument("Invalid font size");
    m_family=family; m_height=height?std::abs(height):12; m_bold=bold; m_italic=italic;
}
void TextContext::SetColor(COLORREF color) {m_color=static_cast<int>(color&0xffffff);}
void TextContext::SetBackgroundColor(COLORREF color) {m_background=color&0xffffff;}
void TextContext::SetBackgroundMode(int mode) {m_opaque=mode==2;}
void TextContext::Measure(const char* text,int bytes,SIZE* size) {
    if (!text || bytes<0 || !size) throw std::invalid_argument("Invalid text measurement");
    const Face& font=face(m_family);
    layoutText(text,bytes,letters(font,m_height),font.name,m_bold,m_italic,m_charset,0,0,0,nullptr,0,0,&size->cx);
}
void TextContext::Draw(int x,int y,const char* text,int bytes) {
    if (!text || bytes<0) throw std::invalid_argument("Invalid text draw");
    auto& bitmap=*static_cast<BitmapPixels*>(m_dc);
    if (!bitmap.pixels || uint64_t(bitmap.width)*bitmap.height>16777216) throw std::invalid_argument("Invalid text bitmap");
    if (m_opaque && bytes) {
        SIZE extent{};
        Measure(text,bytes,&extent);
        RECT bounds{x,y,x+extent.cx,y+extent.cy};
        m_surface->Fill(&bounds,m_background);
    }
    const Face& font=face(m_family);
    if (layoutText(text,bytes,letters(font,m_height),font.name,m_bold,m_italic,m_charset,x,y,m_color,bitmap.pixels,bitmap.width,bitmap.height,nullptr)) bitmap.dirty=true;
}

extern "C" EMSCRIPTEN_KEEPALIVE int web_map_label(unsigned* pixels) {
    if (!pixels) return -1;
    std::memset(pixels,0,128*32*4);
    return layoutText("Test map",8,16,"",0,0,65001,8,4,0xffffff,pixels,128,32,nullptr)?0:-1;
}
