#pragma once
#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <windows.h>

#pragma pack(push,2)
struct BITMAPFILEHEADER { WORD bfType; DWORD bfSize; WORD bfReserved1,bfReserved2; DWORD bfOffBits; };
#pragma pack(pop)
struct BITMAPINFOHEADER {
    DWORD biSize;
    LONG biWidth,biHeight;
    WORD biPlanes,biBitCount;
    DWORD biCompression,biSizeImage;
    LONG biXPelsPerMeter,biYPelsPerMeter;
    DWORD biClrUsed,biClrImportant;
};
constexpr DWORD BI_RGB=0;
struct RGBQUAD { BYTE rgbBlue,rgbGreen,rgbRed,rgbReserved; };
struct BITMAPINFO { BITMAPINFOHEADER bmiHeader; RGBQUAD bmiColors[1]; };
static_assert(sizeof(BITMAPFILEHEADER)==14 && sizeof(BITMAPINFOHEADER)==40 && sizeof(RGBQUAD)==4);

// The native decoders ignore the input size. These checks accept only files whose
// pixels, palettes and runs stay inside both the input and the decoded image.
namespace web {
constexpr std::int64_t imagePixels=16777216;

// Zeroed like a DIB section, and null for dimensions that GDI would also refuse.
inline std::uint32_t* newBitmap(std::int64_t width,std::int64_t height) {
    return width>0 && height>0 && width<=imagePixels/height ? new std::uint32_t[width*height]() : nullptr;
}

// Told before the pixels of a bitmap go. A plugin that remembers bitmaps sets it.
inline void (*bitmapFreed)(const std::uint32_t* pixels)=nullptr;
inline void freeBitmap(std::uint32_t* pixels) {
    if (bitmapFreed && pixels) bitmapFreed(pixels);
    delete[] pixels;
}

// Encode top-down BGRA pixels as JPEG and offer the file to the user. The pixels are modified.
bool saveScreenshot(const char* path,std::uint32_t* pixels,int width,int height);

// Fill the pixels whose centers lie inside the triangle, clipped to the bitmap.
inline void fillTriangle(std::uint32_t* pixels,int width,int height,const POINT (&points)[3],std::uint32_t color) {
    const auto [left,right]=std::minmax({points[0].x,points[1].x,points[2].x});
    const auto [top,bottom]=std::minmax({points[0].y,points[1].y,points[2].y});
    for (int y=std::max<int>(top,0);y<std::min<int>(bottom,height);++y) {
        for (int x=std::max<int>(left,0);x<std::min<int>(right,width);++x) {
            bool positive=false,negative=false;
            for (int i=0;i<3;++i) {
                const auto& a=points[i];
                const auto& b=points[(i+1)%3];
                const auto side=(std::int64_t{b.x}-a.x)*(2*std::int64_t{y}+1-2*std::int64_t{a.y})-
                                (std::int64_t{b.y}-a.y)*(2*std::int64_t{x}+1-2*std::int64_t{a.x});
                positive|=side>0;
                negative|=side<0;
            }
            if (positive!=negative) pixels[std::size_t(y)*width+x]=color;
        }
    }
}

template<class T>
T imageField(const unsigned char* data,int offset) {
    T value;
    std::memcpy(&value,data+offset,sizeof(value));
    return value;
}

inline bool validBitmap(const void* input,int size) {
    const auto* data=static_cast<const unsigned char*>(input);
    constexpr std::int64_t rowBuffer=4096;
    if (!data || size<17) return false;
    const auto fits=[&](std::int64_t offset,std::int64_t width,std::int64_t height,std::int64_t row) {
        return width>0 && height>0 && width<=imagePixels/height && offset+row*height<=size;
    };
    if (data[0]!='B' || data[1]!='M') {
        // Packed layout: signature, dimensions, format, then palette and pixels.
        const std::uint32_t dimensions=(imageField<std::uint32_t>(data,12)>>1)-0x01929300u;
        const std::int64_t width=dimensions>>16, height=std::int64_t(dimensions&0xffff)-1;
        if (data[16]!=1) return fits(17,width,height,width*3);
        if (size<21) return false;
        const auto count=imageField<std::uint32_t>(data,17);
        const std::int64_t padded=(width+3)&~3;
        return count<=256 && padded<=rowBuffer && fits(21+(count ? count : 256)*4,width,height,padded);
    }
    if (size<54) return false;
    const std::int64_t offset=imageField<std::uint32_t>(data,10);
    const std::int64_t width=imageField<std::int32_t>(data,18), height=imageField<std::int32_t>(data,22);
    const int bits=imageField<std::uint16_t>(data,28);
    if (bits==8) {
        const auto used=imageField<std::uint32_t>(data,46);
        const std::int64_t padded=(width+3)&~std::int64_t{3};
        if (used>256) return false;
        const std::int64_t colors=54+std::int64_t(used ? used : 256)*4;
        return colors<=size && offset<=colors && padded<=rowBuffer && fits(offset,width,height,padded);
    }
    // The last row may omit its padding.
    return bits==24 && offset<=54 && fits(offset-width%4,width,height,width*3+width%4);
}

inline bool validTga(const void* input,int size) {
    const auto* data=static_cast<const unsigned char*>(input);
    if (!data || size<18) return false;
    const int type=data[2], bytes=data[16]==32 ? 4 : 3;
    const std::int64_t width=imageField<std::uint16_t>(data,12), height=imageField<std::uint16_t>(data,14);
    if (data[1] || (type!=2 && type!=10) || (data[16]!=24 && data[16]!=32) || !width || !height || width*height>imagePixels)
        return false;
    std::int64_t offset=18+data[0];
    if (type==2) return offset+width*height*bytes<=size;
    for (std::int64_t y=0;y<height;++y) {
        // A run that crosses a row would be written past it.
        for (std::int64_t x=0;x<width;) {
            if (offset>=size) return false;
            const int packet=data[offset++], count=(packet&127)+1;
            offset+=packet&128 ? bytes : count*bytes;
            x+=count;
            if (x>width || offset>size) return false;
        }
    }
    return true;
}
}
