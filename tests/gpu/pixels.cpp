#include <RendererWebGL/WebGLDevice.h>
#include <GLES3/gl3.h>
#include <emscripten.h>
#include <emscripten/html5_webgl.h>
#include <cassert>
#include <cstdio>

namespace {
std::unique_ptr<NativeDevice> device;
GpuResource copy{2,2};
constexpr DWORD red=0xffff0000, green=0xff00ff00, blue=0xff0000ff, white=0xffffffff;
constexpr DWORD corners[] = {red,green,blue,white};
struct Vertex {
    float x,y,z,rhw;
    DWORD color,specular;
    float u,v,s,t;
};
static_assert(sizeof(Vertex)==40 && offsetof(Vertex,color)==16 && offsetof(Vertex,specular)==20 &&
              offsetof(Vertex,u)==24 && offsetof(Vertex,s)==32);
DrawConstants constants{4,4};
void quad(DWORD color, UINT key=0, float z=.5f, GpuResource* target=nullptr,
          GpuResource* a=nullptr, GpuResource* b=nullptr) {
    float x=constants.targetWidth-.5f, y=constants.targetHeight-.5f;
    Vertex vertices[] = {{-.5f,-.5f,z,.25f,color,0,0,0,1,1}, {x,-.5f,z,.25f,color,0,1,0,0,1},
                         {-.5f,y,z,.25f,color,0,0,1,1,0}, {x,y,z,.25f,color,0,1,1,0,0}};
    constexpr uint16_t indices[] = {0,1,2,2,1,3};
    device->Draw(target,D3D_PRIMITIVE_TOPOLOGY_TRIANGLELIST,6,vertices,4,sizeof(Vertex),indices,key,constants,a,b);
}
void check(size_t index,DWORD expected) {
    auto pixels=device->ReadScene();
    assert(index<pixels.size());
    if (pixels[index]!=expected) std::fprintf(stderr,"pixel %zu: %08x expected %08x\n",index,pixels[index],expected);
    assert(pixels[index]==expected);
    assert(device->Flush());
}
void display() {
    constants={4,4};
    constants.stage[0][0]=constants.stage[0][3]=2;
    constants.stage[0][1]=constants.stage[0][4]=2;
    constants.address[0]=3;
    quad(white,0,.5f,nullptr,&copy);
    check(0,red); check(3,green); check(12,blue); check(15,white);
    assert(device->Present(false)==S_OK);
    glBindFramebuffer(GL_READ_FRAMEBUFFER,0);
    DWORD rgba[16];
    glReadPixels(0,0,4,4,GL_RGBA,GL_UNSIGNED_BYTE,rgba);
    assert(rgba[0]==0xffff0000 && rgba[12]==0xff0000ff);
    assert(device->Flush());
}
void addressing(GpuResource& texture) {
    // At pixel 2 the affine u is .625, but perspective interpolation with
    // right-hand rhw=.25 gives .294, still in the first texel.
    Vertex vertices[] = {{-.5f,-.5f,.5f,1,white,0,0,0}, {3.5f,-.5f,.5f,.25f,white,0,1,0},
                         {-.5f,3.5f,.5f,1,white,0,0,0}, {3.5f,3.5f,.5f,.25f,white,0,1,0}};
    auto draw = [&](UINT mode) {
        constants.address[0]=mode;
        device->Draw(nullptr,D3D_PRIMITIVE_TOPOLOGY_TRIANGLESTRIP,4,vertices,4,sizeof(Vertex),nullptr,
                     0,constants,&texture,nullptr);
    };
    draw(3);
    check(2,red); check(3,green);
    for (auto& vertex : vertices) vertex.u=1.125f;
    draw(1); check(0,red);
    draw(3); check(0,green);
    draw(4); check(0,0xff000000);
    for (auto& vertex : vertices) vertex.u=.5f;
    draw(259); check(0,0xff808000);
    std::vector<Vertex> large(65536);
    large.back()={0,0,.25f,1,blue,0,0,0};
    const uint16_t index=65535;
    device->Draw(nullptr,D3D_PRIMITIVE_TOPOLOGY_POINTLIST,1,large.data(),large.size(),sizeof(Vertex),
                 &index,0,DrawConstants{4,4},nullptr,nullptr);
    check(0,blue);
    constants.address[0]=3;
}

void glyph(GpuResource& texture) {
    DWORD mask[]={0x00ffffff,0x40ffffff,0x80ffffff,0xffffffff};
    device->UploadTexture(texture,mask,2,0,0,2,2);
    constants={4,4};
    constants.stage[0][0]=constants.stage[0][3]=4;
    constants.stage[0][1]=constants.stage[0][4]=2;
    device->Clear(nullptr,true,false,0);
    constexpr UINT over=keyBlend|D3DBLEND_SRCALPHA|(D3DBLEND_INVSRCALPHA<<keyDstShift);
    quad(red,over,.5f,nullptr,&texture);
    check(0,0); check(3,0x10400000); check(12,0x40800000); check(15,red);
    glDisable(GL_BLEND);
    glEnable(GL_SCISSOR_TEST);
    glScissor(0,0,1,1);
    glUseProgram(0);
    NativeDevice::QueueContext pass;
    device->BindQueueContext(pass);
    quad(green,over,.5f,nullptr,&texture);
    check(12,0x60408000);
}

constexpr UINT additive = keyBlend | D3DBLEND_SRCALPHA | (D3DBLEND_DESTALPHA<<keyDstShift);
void effects(UINT size) {
    constants={float(size),float(size)};
    for (DWORD background : {0x00101010u,0x00b0b0b0u}) {
        device->Clear(nullptr,true,true,background);
        quad(0x80200000,additive);
        quad(0x80200000,additive);
        check(0,background+0x80200000);
    }
    GpuResource target{size,size};
    assert(device->CreateTexture(target,true));
    device->Clear(&target,true,false,0x00404040);
    quad(0x80200000,additive,.5f,&target);
    quad(white,0,.5f,&target,&target); // feedback must not draw
    RECT rect{0,0,LONG(size),LONG(size)};
    device->Blit(target,rect,rect);
    check(0,0x40100000);
    device->ReleaseTexture(target);
}
}

extern "C" EMSCRIPTEN_KEEPALIVE int lost() {
    quad(white);
    return device->ReadScene().empty() && device->Present(false)==E_FAIL && !device->Flush();
}
extern "C" EMSCRIPTEN_KEEPALIVE void restored() {
    assert(device->Initialize(nullptr,UINT32_MAX,4,nullptr,false)==E_FAIL);
    assert(device->Initialize(nullptr,4,4,nullptr,false)==S_OK);
    display();
    device->ReleaseTexture(copy);
    device.reset();
    assert(glGetError()==GL_NO_ERROR);
}
int main() {
    EmscriptenWebGLContextAttributes attrs;
    emscripten_webgl_init_context_attributes(&attrs);
    attrs.majorVersion=2;
    attrs.alpha=attrs.antialias=false;
    auto context=emscripten_webgl_create_context("#canvas",&attrs);
    assert(context && emscripten_webgl_make_context_current(context)==EMSCRIPTEN_RESULT_SUCCESS);
    device=MakeWebGLDevice();
    assert(device->Initialize(nullptr,4,4,nullptr,false)==S_OK);
    GpuResource src{2,2};
    assert(device->CreateTexture(src,false) && device->CreateTexture(copy,false));
    DWORD padded[]={red,0,0,blue,0,0};
    device->UploadTexture(src,padded,3,0,0,1,2);
    device->UploadTexture(src,corners+1,2,1,0,1,2);
    device->UploadTexture(src,padded,1,0,0,2,2);
    device->UploadTexture(src,padded,3,UINT32_MAX,0,1,1);
    GLint length;
    glGetIntegerv(GL_UNPACK_ROW_LENGTH,&length);
    assert(!length);
    device->CopyTexture(copy,src);
    auto stale=src;
    device->ReleaseTexture(src);
    assert(device->CreateTexture(src,false) && stale.native!=src.native);
    device->UploadTexture(src,corners,2,0,0,2,2);
    device->Clear(nullptr,true,true,0);
    quad(white,0,.5f,nullptr,&stale);
    check(0,0);
    device->Blit(copy,{0,0,2,2},{1,1,3,3});
    check(0,0); check(5,red); check(10,white);
    display();
    addressing(src);
    constants.stage[1][0]=4;
    constants.stage[1][1]=1;
    constants.stage[1][2]=2;
    constants.coordinate[1]=1;
    quad(white,keyLightmapped,.5f,nullptr,&src,&copy);
    check(0,red); check(3,0xff000000); check(12,0xff000000); check(15,red);
    constants={4,4};
    device->Clear(nullptr,true,true,0);
    constexpr UINT depth=keyZEnable|keyZWrite;
    quad(red,depth,.2f); quad(green,depth,.4f);
    check(0,red);
    quad(blue,keyZEnable,.05f); quad(green,depth,.1f);
    check(0,green);
    quad(red,2<<keyCullShift);
    check(0,green);
    constants.alphaTest=1; constants.alphaFunction=5; constants.alphaReference=128;
    quad(0x80ff0000);
    check(0,green);
    quad(0x81ff0000);
    check(0,0x81ff0000);
    constants.fog=1; constants.fogColor=blue;
    quad(white);
    check(0,blue);
    glyph(src);
    effects(4);
    assert(device->Resize(0,1)==S_OK && device->Resize(1,UINT32_MAX)==E_FAIL);
    check(15,0x40100000);
    assert(device->Resize(2,2)==S_OK);
    effects(2);
    device->WriteScene(corners);
    for (int i=0;i<4;++i) check(i,corners[i]);
    device->ReleaseTexture(src);
    return 0;
}
