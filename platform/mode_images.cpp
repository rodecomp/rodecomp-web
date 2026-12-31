#include "Resource/Bitmap/IJL15Runtime.h"
#include "mode_images.h"
#include <emscripten.h>
#include <cstdint>
#include <cstdlib>
#include <cstring>

// The worker's own decoder replaces IJL 1.5. The result is packed BGR, or null on failure.
EM_ASYNC_JS(unsigned char*,decodeJpegPixels,(const unsigned char* data,int size,int* dimensions),{
    let image;
    try {
        // IJL ignores Exif orientation, but browsers always apply it: blank the block's name.
        const bytes=HEAPU8.slice(data,data+size);
        for (let at=2;at+4<size && bytes[at]===0xff && bytes[at+1]!==0xda;at+=2+(bytes[at+2]<<8|bytes[at+3]))
            if (bytes[at+1]===0xe1) bytes[at+4]=0;
        image=await createImageBitmap(new Blob([bytes],{type:'image/jpeg'}),
            {colorSpaceConversion:'none',premultiplyAlpha:'none'});
        const {width,height}=image;
        if (width*height>16777216) return 0;
        const context=new OffscreenCanvas(width,height).getContext('2d',{willReadFrequently:true});
        context.drawImage(image,0,0);
        const rgba=context.getImageData(0,0,width,height).data;
        const result=_malloc(width*height*3);
        if (!result) return 0;
        for (let from=0,to=result;from<rgba.length;from+=4,to+=3) {
            HEAPU8[to]=rgba[from+2];
            HEAPU8[to+1]=rgba[from+1];
            HEAPU8[to+2]=rgba[from];
        }
        HEAP32[dimensions>>2]=width;
        HEAP32[(dimensions>>2)+1]=height;
        return result;
    } catch {
        return 0;
    } finally {
        image?.close();
    }
});

EM_ASYNC_JS(int,encodeScreen,(const char* path,int length,unsigned char* pixels,int width,int height,int quality),{
    try {
        await Module['saveScreenshot'](HEAPU8.slice(path,path+length),
            HEAPU8.subarray(pixels,pixels+width*height*4),width,height,quality);
        return 1;
    } catch (error) {
        console.error(error);
        return 0;
    }
});

namespace {
constexpr int IJL_OK=0, IJL_FAILED=-1;
constexpr int readHeader=1, readPixels=3, writeImage=8;

unsigned char* pixels(const IJL15Properties* properties) {
    unsigned char* value;
    std::memcpy(&value,properties->privateProperties,sizeof(value));
    return value;
}
void store(IJL15Properties* properties,unsigned char* value) {
    std::memcpy(properties->privateProperties,&value,sizeof(value));
}
}

int ijlInit(IJL15Properties* properties) {
    store(properties,nullptr);
    return IJL_OK;
}
int ijlRead(IJL15Properties* properties,int operation) {
    if (operation==readHeader) {
        // Browsers have no header-only decode, so keep the pixels for the second call.
        if (!properties->jpegBytes || properties->jpegSize<=0) return IJL_FAILED;
        int dimensions[2]{};
        auto* decoded=decodeJpegPixels(properties->jpegBytes,properties->jpegSize,dimensions);
        if (!decoded) return IJL_FAILED;
        std::free(pixels(properties));
        store(properties,decoded);
        properties->jpegWidth=dimensions[0];
        properties->jpegHeight=dimensions[1];
        return IJL_OK;
    }
    if (operation!=readPixels || !pixels(properties) || !properties->dibBytes || properties->dibChannels!=3 ||
        properties->dibPadding || properties->dibWidth!=properties->jpegWidth || properties->dibHeight!=properties->jpegHeight)
        return IJL_FAILED;
    std::memcpy(properties->dibBytes,pixels(properties),std::size_t(properties->dibWidth)*properties->dibHeight*3);
    return IJL_OK;
}
// Plugins hook it to change the quality.
int ijlWrite(IJL15Properties* properties,int operation) {
    if (operation!=writeImage || properties->dibChannels!=4) return IJL_FAILED;
    return encodeScreen(properties->jpegFile,std::strlen(properties->jpegFile),properties->dibBytes,properties->dibWidth,properties->dibHeight,
                        properties->quality) ? IJL_OK : IJL_FAILED;
}
bool web::saveScreenshot(const char* path,std::uint32_t* pixels,int width,int height) {
    static IJL15Properties properties;
    properties.jpegFile=path;
    properties.dibBytes=reinterpret_cast<unsigned char*>(pixels);
    properties.dibWidth=width; properties.dibHeight=height; properties.dibChannels=4;
    properties.quality=92;
    return ijlWrite(&properties,writeImage)==IJL_OK;
}
int ijlFree(IJL15Properties* properties) {
    std::free(pixels(properties));
    store(properties,nullptr);
    return IJL_OK;
}
