#include "mode_platform.h"
#include "Resource/Bitmap/BitmapResource.h"
#include <emscripten.h>

// The decoders are the native units; only the resource manager around them is absent.
CBitmapRes::CBitmapRes() { image.alpha=0; image.pixels=nullptr; image.auxiliary=nullptr; }
CBitmapRes* CBitmapRes::Create() { return new CBitmapRes; }
bool CBitmapRes::Load(const char*) { return false; }
void CBitmapRes::Unload() { image.Clear(); }
bool CBitmapRes::Decode(const char*,const void*,int,bool) { return false; }

int ShowErrorDialog(const char*,unsigned) { std::abort(); }

static CBitmapRes* bitmap;
extern "C" {
EMSCRIPTEN_KEEPALIVE int decode(int format,const unsigned char* data,int size) {
    delete bitmap;
    bitmap=new CBitmapRes;
    switch (format) {
    case 0: return bitmap->DecodeBitmap(data,size,false);
    case 1: return bitmap->DecodeTga(data,size);
    case 2: return bitmap->DecodePng(data,size,"");
    default: return bitmap->DecodeJpeg(data,size);
    }
}
EMSCRIPTEN_KEEPALIVE int width() { return bitmap->image.width; }
EMSCRIPTEN_KEEPALIVE int height() { return bitmap->image.height; }
EMSCRIPTEN_KEEPALIVE const std::uint32_t* pixels() { return bitmap->image.pixels; }
}
