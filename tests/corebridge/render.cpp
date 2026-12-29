#include "CoreBridge/Bridge.h"
#include "CoreBridge/Texture.h"
#include "QueueBatch.h"
#include <GLES3/gl3.h>
#include <emscripten/html5_webgl.h>
#include <cassert>

struct Vertex {
    float x,y,z=0,rhw=1;
    DWORD color=0xffffffff, specular=0;
    float u=0,v=0,u1=0,v1=0;
};

int main() {
    // Three adjacent runs: the third draw overflows a 16-bit batch and
    // the final state break must not reorder the preceding transparent draw.
    struct Command {
        const unsigned* vertices;
        unsigned vertexCount;
        const uint16_t* indices=nullptr;
        unsigned indexCount=0, primitiveType=D3DPT_TRIANGLELIST, layer=0;
    };
    std::vector<unsigned> ids(65538);
    for (unsigned i=0;i<ids.size();++i) ids[i]=i;
    Command commands[]={{ids.data(),32766},{ids.data()+32766,32769},{ids.data()+65535,3},{ids.data(),3}};
    commands[3].layer=1;
    unsigned next=0;
    QueueBatch::DrawRuns<unsigned>(4,[&](size_t i){return commands+i;},
        [&](size_t i,size_t j){return commands[i].layer==commands[j].layer;},
        [&](size_t i){assert(i==next && i>=2); ++next;},
        [&](size_t i,auto& batch,unsigned count){
            assert(i==0 && !next && count==2 && batch.VertexCount()==65535 && batch.IndexCount()==65535);
            for (unsigned n=0;n<65535;++n) assert(batch.Vertices()[batch.Indices()[n]]==n);
            next+=count;
        });
    assert(next==4);
    EmscriptenWebGLContextAttributes attrs;
    emscripten_webgl_init_context_attributes(&attrs);
    attrs.majorVersion=2;
    attrs.alpha=attrs.antialias=false;
    auto context=emscripten_webgl_create_context("#canvas", &attrs);
    assert(context>0 && emscripten_webgl_make_context_current(context)==EMSCRIPTEN_RESULT_SUCCESS);
    for (int pass=0; pass<2; ++pass) {
        auto device=MakeWebGLRenderer();
        assert(device->Initialize(nullptr,8,8,nullptr,false)==S_OK);
        auto lock=device->HoldLock();
        NativeDevice::QueueContext queue;
        device->native->BindQueueContext(queue);
        auto& state=device->state;
        state.Begin();
        state.SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE);
        glEnable(GL_SCISSOR_TEST);
        glScissor(0,0,0,0);
        glUseProgram(0);
        device->native->BindQueueContext(queue);
        assert(!glIsEnabled(GL_SCISSOR_TEST));
        auto owner=allocateTexture(*device,2,2);
        auto queued=owner;
        const auto token=owner->native;
        state.SetTexture(0,owner.get());
        owner.reset();
        assert(queued->native==token && state.textures[0]==queued.get());
        queued.reset();
        assert(!state.textures[0]);
        auto replacement=allocateTexture(*device,2,2);
        assert(replacement && replacement->native!=token);
        replacement.reset();
        auto* pixel=device->AllocateTexture(1,1,false);
        auto* target=device->AllocateTexture(4,4,true);
        assert(pixel && target && !device->AllocateTexture(0,1,false));
        const DWORD red=0xffff0000, blue=0xff0000ff;
        device->UploadTexture(*pixel,&red,1,0,0,1,1);
        state.SetTexture(0,pixel);
        const Vertex quad[]={{-1,-1},{10,-1},{10,10},{-1,10}};
        auto draw=[&](bool light=false) {
            device->Draw(D3DPT_TRIANGLEFAN,2,quad,4,sizeof(Vertex),nullptr,0,light);
        };
        device->Clear(true,true,blue);
        {
            ScopedDeviceStateDX12 saved(state);
            state.SetRenderState(D3DRS_ALPHATESTENABLE,TRUE);
            state.SetRenderState(D3DRS_ALPHAFUNC,D3DCMP_NEVER);
            draw();
            assert(device->ReadScene().at(27)==blue);
        }
        draw();
        assert(device->ReadScene().at(27)==red);
        device->SetRenderTarget(target);
        device->Clear(true,true,blue);
        draw();
        device->SetRenderTarget(nullptr);
        assert(device->Resize(0,5)==E_INVALIDARG && device->width==8);
        assert(device->Resize(6,5)==S_OK);
        device->Clear(true,true,blue);
        state.SetTexture(1,target);
        state.SetTextureStageState(1,D3DTSS_COLOROP,D3DTOP_SELECTARG1);
        state.SetSamplerState(1,D3DSAMP_ADDRESSU,D3DTADDRESS_CLAMP);
        state.SetTexture(0,nullptr);
        draw(true);
        auto scene=device->ReadScene();
        assert(scene.size()==30 && scene.at(29)==red);
        device->SetRenderTarget(target);
        state.SetTexture(0,target);
        device->RetireTexture(nullptr,target);
        assert(!device->DrawTarget() && !state.textures[0] && !state.textures[1]);
        device->RetireTexture(nullptr,pixel);
        state.End();
        assert(device->Present()==S_OK && glGetError()==GL_NO_ERROR);
    }
    assert(glGetError()==GL_NO_ERROR);
    emscripten_webgl_destroy_context(context);
}
