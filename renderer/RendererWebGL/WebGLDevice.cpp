#include "WebGLDevice.h"
#include "Shaders.h"
#include <RendererCore/NativeWorld.h>
#include <RendererCore/ScaleShaders.h>
#include <RendererCore/Upscaling.h>
#include <emscripten/html5_webgl.h>
#include <algorithm>
#include <climits>
#include <cstring>
#include <unordered_map>

// Pictures handed to the browser in the last second, or -1 before the first is over.
static int presentedFps = -1;
extern "C" int RendererCore_GpuFps() { return presentedFps; }
// Effect plugins may hold back draws while their state is bound. This sends them.
void (*webFinishEffects)() = nullptr;

namespace {
using Pixels = std::vector<DWORD>;
DWORD swapRB(DWORD p) {
    return (p & 0xff00ff00u) | ((p & 255) << 16) | ((p >> 16) & 255);
}

struct Image {
    UINT w, h;
    GLuint color = 0, framebuffer = 0, depth = 0;

    void destroy() {
        if (depth) glDeleteTextures(1, &depth);
        if (framebuffer) glDeleteFramebuffers(1, &framebuffer);
        if (color) glDeleteTextures(1, &color);
        color = framebuffer = depth = 0;
    }

    // Most textures are only sampled, so a framebuffer waits for the first copy from or to them.
    void attach() {
        if (framebuffer) return;
        glGenFramebuffers(1, &framebuffer);
        glBindFramebuffer(GL_FRAMEBUFFER, framebuffer);
        glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, color, 0);
    }

    bool allocate(bool target = false, bool scene = false) {
        glGenTextures(1, &color);
        glBindTexture(GL_TEXTURE_2D, color);
        glTexStorage2D(GL_TEXTURE_2D, 1, GL_RGBA8, w, h);
        // Asking for errors waits for the graphics process. Flush reports a failed plain texture.
        if (!target) return true;
        attach();
        if (scene) {
            // A texture, because effect plugins read it. The stencil is theirs.
            glGenTextures(1, &depth);
            glBindTexture(GL_TEXTURE_2D, depth);
            glTexStorage2D(GL_TEXTURE_2D, 1, GL_DEPTH24_STENCIL8, w, h);
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST);
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
            glFramebufferTexture2D(GL_FRAMEBUFFER, GL_DEPTH_STENCIL_ATTACHMENT, GL_TEXTURE_2D, depth, 0);
        }
        auto status = glCheckFramebufferStatus(GL_FRAMEBUFFER);
        if (glGetError() == GL_NO_ERROR && status == GL_FRAMEBUFFER_COMPLETE) return true;
        destroy();
        return false;
    }

    void upload(const DWORD* rgba, UINT x, UINT y, UINT width, UINT height) const {
        glBindTexture(GL_TEXTURE_2D, color);
        glPixelStorei(GL_UNPACK_ROW_LENGTH, w);
        glTexSubImage2D(GL_TEXTURE_2D, 0, x, y, width, height, GL_RGBA, GL_UNSIGNED_BYTE, rgba);
        glPixelStorei(GL_UNPACK_ROW_LENGTH, 0);
    }

    void bind() const {
        glBindFramebuffer(GL_FRAMEBUFFER, framebuffer);
        glViewport(0, 0, w, h);
    }
};

struct Texture {
    Image image;
    bool target;
    Pixels rgba; // Authoritative uploads. Dynamic targets are redrawn after restoration.
};

GLenum blend(UINT value, bool source, bool target) {
    value = OpaqueBlend(value, target);
    if (!value) return source ? GL_ONE : GL_ZERO;
    if (value == BLEND_BOTHSRCALPHA) return source ? GL_SRC_ALPHA : GL_ONE_MINUS_SRC_ALPHA;
    if (value == BLEND_BOTHINVSRCALPHA) return source ? GL_ONE_MINUS_SRC_ALPHA : GL_SRC_ALPHA;
    constexpr GLenum factors[] = {0, GL_ZERO, GL_ONE, GL_SRC_COLOR, GL_ONE_MINUS_SRC_COLOR,
        GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA, GL_DST_ALPHA, GL_ONE_MINUS_DST_ALPHA, GL_DST_COLOR,
        GL_ONE_MINUS_DST_COLOR, GL_SRC_ALPHA_SATURATE, 0, 0, GL_CONSTANT_COLOR, GL_ONE_MINUS_CONSTANT_COLOR};
    return factors[value];
}

struct Device final : NativeDevice, NativeWorldDevice, ScalePasses {
    struct { GLuint program = 0; GLint extent = -1; } scalers[unsigned(ScalePass::Count)];
    GLuint emptyVao = 0; // The scaling passes make their triangle in the shader.
    EMSCRIPTEN_WEBGL_CONTEXT_HANDLE context = 0;
    Image scene{}, white{1,1};
    GLint limit = 0;
    GLuint program = 0, vao = 0, buffers[3]{}, samplers[8]{};
    UINT lastKey = ~0u;
    // What the uniform buffer holds, and the vertex layout in the vertex array.
    DrawConstants lastConstants{};
    bool constantsKnown = false;
    UINT lastLayout = 0;
    bool initialized = false;
    // An effect plugin's state is bound. Kept until this renderer draws again, so that a run of effect draws
    // binds its state once. NativeWorldContext::queue changes whenever it was replaced.
    bool foreign = false;
    uint64_t generation = 0, bindings = 0;
    std::unordered_map<void*, Texture> textures;
    Pixels scratch;
    std::vector<GLuint> wide;

    bool active() const {
        return initialized && !emscripten_is_webgl_context_lost(context);
    }
    bool fits(UINT w, UINT h) const {
        return w && h && w <= UINT(limit) && h <= UINT(limit) && w <= INT_MAX / 4 / h;
    }
    Texture* lookup(const GpuResource& resource) {
        auto it = textures.find(resource.native);
        if (it == textures.end() || resource.width != it->second.image.w || resource.height != it->second.image.h)
            return nullptr;
        return &it->second;
    }
    Image* destination(GpuResource* resource) {
        if (!resource) return &scene;
        auto* t = lookup(*resource);
        return t && t->target ? &t->image : nullptr;
    }
    void shutdown() {
        initialized = false;
        if (!context) return;
        // WebGL restoration keeps the context handle but all previous objects
        // are invalid. Deleting them in the new context is INVALID_OPERATION.
        if (program && !glIsProgram(program)) {
            for (auto& [id,t] : textures) t.image = {t.image.w,t.image.h};
            scene = {};
            white = {1,1};
            std::fill_n(samplers,8,0);
            std::fill_n(buffers,3,0);
            for (auto& scaler : scalers) scaler = {};
            program = vao = emptyVao = context = 0;
            return;
        }
        glUseProgram(0);
        for (auto& scaler : scalers) {
            glDeleteProgram(scaler.program);
            scaler = {};
        }
        glDeleteVertexArrays(1, &emptyVao);
        emptyVao = 0;
        for (auto& [id,t] : textures) t.image.destroy();
        scene.destroy();
        white.destroy();
        glDeleteSamplers(8, samplers);
        glDeleteBuffers(3, buffers);
        glDeleteVertexArrays(1, &vao);
        glDeleteProgram(program);
        std::fill_n(samplers,8,0);
        std::fill_n(buffers,3,0);
        program = vao = context = 0;
    }
    ~Device() override { shutdown(); }

    void finishEffects() {
        if (foreign && webFinishEffects) webFinishEffects();
    }
    void baseline() {
        finishEffects();
        glDisable(GL_DITHER);
        glDisable(GL_SCISSOR_TEST);
        glDisable(GL_STENCIL_TEST);
        glDisable(GL_POLYGON_OFFSET_FILL);
        glDisable(GL_RASTERIZER_DISCARD);
        glDisable(GL_SAMPLE_ALPHA_TO_COVERAGE);
        glDisable(GL_SAMPLE_COVERAGE);
        glColorMask(true,true,true,true);
        glStencilMask(~0u);
        glFrontFace(GL_CCW);
        glDepthRangef(0,1);
        glClearDepthf(1);
        glBlendColor(1,1,1,1);
        glBindBuffer(GL_PIXEL_PACK_BUFFER, 0);
        glBindBuffer(GL_PIXEL_UNPACK_BUFFER, 0);
        glPixelStorei(GL_PACK_ALIGNMENT, 4);
        glPixelStorei(GL_UNPACK_ALIGNMENT, 4);
        for (auto flag : {GL_PACK_ROW_LENGTH, GL_PACK_SKIP_ROWS, GL_PACK_SKIP_PIXELS,
                          GL_UNPACK_ROW_LENGTH, GL_UNPACK_SKIP_ROWS, GL_UNPACK_SKIP_PIXELS})
            glPixelStorei(flag, 0);
        glUseProgram(program);
        glBindVertexArray(vao);
        glBindBuffer(GL_ARRAY_BUFFER, buffers[0]);
        glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, buffers[1]);
        glBindBufferBase(GL_UNIFORM_BUFFER, 0, buffers[2]);
        lastKey = ~0u;
        foreign = false;
        ++bindings;
        scene.bind();
    }
    void own() {
        if (foreign) baseline();
    }
    void BindQueueContext(QueueContext&) override {
        if (active()) baseline();
    }
    NativeWorldApi WorldApi() const override { return NativeWorldApi_OpenGL; }
    bool BeginWorldCallback(NativeWorldContext& c) override {
        if (!active()) return false;
        c.api = NativeWorldApi_OpenGL;
        c.width = scene.w;
        c.height = scene.h;
        c.frameCount = 1;
        c.device = generation;
        c.queue = bindings;
        c.list = scene.framebuffer;
        c.scene = c.sceneView = scene.color;
        c.sceneFormat = GL_RGBA8;
        c.depth = c.depthView = scene.depth;
        c.depthFormat = GL_DEPTH24_STENCIL8;
        return true;
    }
    void EndWorldCallback() override { foreign = true; }
    bool CallbackTexture(GpuResource* texture, uint64_t& image, uint64_t& view) override {
        auto* t = texture ? lookup(*texture) : nullptr;
        if (texture && !t) return false;
        image = view = t ? t->image.color : white.color;
        return true;
    }
    HRESULT Initialize(HWND, UINT w, UINT h, const char*, bool) override {
        shutdown();
        ++generation;
        context = emscripten_webgl_get_current_context();
        if (!context || emscripten_is_webgl_context_lost(context)) return E_FAIL;
        GLint maxRender, viewport[2], range[2], precision;
        glGetIntegerv(GL_MAX_TEXTURE_SIZE, &limit);
        glGetIntegerv(GL_MAX_RENDERBUFFER_SIZE, &maxRender);
        glGetIntegerv(GL_MAX_VIEWPORT_DIMS, viewport);
        glGetShaderPrecisionFormat(GL_FRAGMENT_SHADER, GL_HIGH_FLOAT, range, &precision);
        std::printf("WebGL %s texture %d renderbuffer %d highp %d\n", glGetString(GL_RENDERER), limit, maxRender, precision);
        limit = std::min({limit, maxRender, viewport[0], viewport[1]});
        if (!fits(w,h) || !precision) return E_FAIL;
        program = makeProgram();
        if (!program) return E_FAIL;
        constantsKnown = false;
        lastLayout = 0;
        glGenVertexArrays(1, &vao);
        glBindVertexArray(vao);
        for (int i=0; i<5; ++i) glEnableVertexAttribArray(i);
        glGenBuffers(3, buffers);
        glGenSamplers(8, samplers);
        for (int i=0; i<8; ++i) {
            auto filter = i >= 4 ? GL_LINEAR : GL_NEAREST;
            constexpr GLint wrap[] = {GL_REPEAT, GL_MIRRORED_REPEAT, GL_CLAMP_TO_EDGE, GL_CLAMP_TO_EDGE};
            glSamplerParameteri(samplers[i], GL_TEXTURE_MIN_FILTER, filter);
            glSamplerParameteri(samplers[i], GL_TEXTURE_MAG_FILTER, filter);
            glSamplerParameteri(samplers[i], GL_TEXTURE_WRAP_S, wrap[i%4]);
            glSamplerParameteri(samplers[i], GL_TEXTURE_WRAP_T, wrap[i%4]);
        }
        scene = {w,h};
        if (!scene.allocate(true,true) || !white.allocate()) return E_FAIL;
        baseline();
        DWORD pixel = 0xffffffff;
        white.upload(&pixel,0,0,1,1);
        for (auto& [id,t] : textures) {
            auto& im = t.image;
            if (!fits(im.w,im.h) || !im.allocate(t.target)) return E_FAIL;
            if (!t.rgba.empty()) im.upload(t.rgba.data(),0,0,im.w,im.h);
        }
        scene.bind();
        initialized = glGetError() == GL_NO_ERROR;
        return initialized ? S_OK : E_FAIL;
    }
    HRESULT Resize(UINT w, UINT h) override {
        if (!active()) return E_FAIL;
        if (!w || !h || (w == scene.w && h == scene.h)) return S_OK;
        if (!fits(w,h)) return E_FAIL;
        own();
        Image next{w,h};
        if (!next.allocate(true,true)) {
            scene.bind();
            return E_FAIL;
        }
        scene.destroy();
        scene = next;
        scene.bind();
        return S_OK;
    }
    bool Flush() override {
        if (!active()) return false;
        finishEffects();
        glFlush();
        return glGetError() == GL_NO_ERROR;
    }
    HRESULT Present(bool) override {
        if (!active()) return E_FAIL;
        own();
        int w,h;
        if (emscripten_webgl_get_drawing_buffer_size(context,&w,&h) != EMSCRIPTEN_RESULT_SUCCESS) return E_FAIL;
        glBindFramebuffer(GL_READ_FRAMEBUFFER, scene.framebuffer);
        glBindFramebuffer(GL_DRAW_FRAMEBUFFER, 0);
        glBlitFramebuffer(0,0,scene.w,scene.h,0,h,w,0,GL_COLOR_BUFFER_BIT,UINT(w)==scene.w && UINT(h)==scene.h ? GL_NEAREST : GL_LINEAR);
        scene.bind();
        static double since = emscripten_get_now();
        static int frames;
        ++frames;
        if (const double now = emscripten_get_now(); now-since >= 1000) {
            presentedFps = static_cast<int>(frames*1000/(now-since)+.5);
            frames = 0;
            since = now;
        }
        return S_OK;
    }
    bool CreateTexture(GpuResource& resource, bool target) override {
        // Monotonic generation tokens, never GL names or recyclable object addresses.
        static uintptr_t generation = 0;
        if (!active() || resource.native || generation == UINTPTR_MAX || !fits(resource.width,resource.height)) return false;
        own();
        Image image{resource.width,resource.height};
        bool ok = image.allocate(target);
        if (target) scene.bind();
        if (!ok) return false;
        resource.native = reinterpret_cast<void*>(++generation);
        textures.emplace(resource.native, Texture{image,target,{}});
        return true;
    }
    void ReleaseTexture(GpuResource& resource) override {
        if (auto* t = lookup(resource)) {
            finishEffects();
            t->image.destroy();
            textures.erase(resource.native);
        }
        resource.native = nullptr;
    }
    void UploadTexture(GpuResource& resource, const DWORD* pixels, UINT pitch, UINT x, UINT y, UINT w, UINT h) override {
        auto* t = lookup(resource);
        if (!t || !pixels || !w || !h || pitch < w || x >= resource.width || y >= resource.height ||
            w > resource.width-x || h > resource.height-y || uint64_t(h-1)*pitch+w > SIZE_MAX/4) return;
        t->rgba.resize(resource.width*resource.height);
        auto* out = t->rgba.data() + y*resource.width + x;
        for (UINT row=0; row<h; ++row)
            std::transform(pixels+row*pitch, pixels+row*pitch+w, out+row*resource.width, swapRB);
        if (!active()) return;
        own();
        t->image.upload(out,x,y,w,h);
    }
    void CopyTexture(GpuResource& dst, GpuResource& src) override {
        auto* a = lookup(src);
        auto* b = lookup(dst);
        if (!a || !b || a == b || !active()) return;
        own();
        UINT w = std::min(src.width,dst.width), h = std::min(src.height,dst.height);
        a->image.attach();
        b->image.attach();
        glBindFramebuffer(GL_READ_FRAMEBUFFER,a->image.framebuffer);
        glBindFramebuffer(GL_DRAW_FRAMEBUFFER,b->image.framebuffer);
        glBlitFramebuffer(0,0,w,h,0,0,w,h,GL_COLOR_BUFFER_BIT,GL_NEAREST);
        scene.bind();
        if (!a->rgba.empty() || !b->rgba.empty()) {
            b->rgba.resize(dst.width*dst.height);
            for (UINT row=0; row<h; ++row) {
                auto* out = b->rgba.data()+row*dst.width;
                if (a->rgba.empty()) std::fill_n(out,w,0);
                else std::copy_n(a->rgba.data()+row*src.width,w,out);
            }
        }
    }
    Pixels ReadScene() override {
        if (!active()) return {};
        own();
        scene.bind();
        Pixels data(scene.w*scene.h);
        glReadPixels(0,0,scene.w,scene.h,GL_RGBA,GL_UNSIGNED_BYTE,data.data());
        std::transform(data.begin(),data.end(),data.begin(),swapRB);
        return data;
    }
    void WriteScene(const DWORD* data) override {
        if (!active() || !data) return;
        own();
        scratch.resize(scene.w*scene.h);
        std::transform(data,data+scratch.size(),scratch.begin(),swapRB);
        scene.upload(scratch.data(),0,0,scene.w,scene.h);
    }
    void Blit(GpuResource& source, const RECT& from, const RECT& to) override {
        auto* t = lookup(source);
        if (!active() || !t) return;
        own();
        t->image.attach();
        glBindFramebuffer(GL_READ_FRAMEBUFFER,t->image.framebuffer);
        glBindFramebuffer(GL_DRAW_FRAMEBUFFER,scene.framebuffer);
        glBlitFramebuffer(from.left,from.top,from.right,from.bottom,to.left,to.top,to.right,to.bottom,
                          GL_COLOR_BUFFER_BIT,GL_NEAREST);
        scene.bind();
    }
    void Clear(GpuResource* target, bool color, bool depth, DWORD argb) override {
        auto* im = destination(target);
        if (!active() || !im) return;
        own();
        im->bind();
        if (color) glClearColor(((argb>>16)&255)/255.f, ((argb>>8)&255)/255.f, (argb&255)/255.f, (argb>>24)/255.f);
        if (depth && !target) {
            glDepthMask(true);
            lastKey = ~0u;
        }
        glClear((color ? GL_COLOR_BUFFER_BIT : 0) | (depth && !target ? GL_DEPTH_BUFFER_BIT | GL_STENCIL_BUFFER_BIT : 0));
        if (target) scene.bind();
    }
    void pipeline(UINT key, bool target) {
        key = (key & ~keyTextureTarget) | (target ? keyTextureTarget : 0);
        if (key == lastKey) return;
        lastKey = key;
        if (key & keyBlend) {
            glEnable(GL_BLEND);
            glBlendFunc(blend((key>>keySrcShift)&15,true,target), blend((key>>keyDstShift)&15,false,target));
            constexpr GLenum equations[] = {GL_FUNC_ADD,GL_FUNC_ADD,GL_FUNC_SUBTRACT,GL_FUNC_REVERSE_SUBTRACT,
                                            GL_MIN,GL_MAX,GL_FUNC_ADD,GL_FUNC_ADD};
            glBlendEquation(equations[(key>>keyOpShift)&7]);
        } else glDisable(GL_BLEND);
        if (!target && (key & keyZEnable)) {
            glEnable(GL_DEPTH_TEST);
            glDepthMask((key & keyZWrite) != 0);
            UINT func = (key>>keyZFuncShift)&15;
            glDepthFunc(func ? GL_NEVER+func-1 : GL_LEQUAL);
        } else glDisable(GL_DEPTH_TEST);
        UINT cull = (key>>keyCullShift)&3;
        if (cull >= 2) {
            glEnable(GL_CULL_FACE);
            glCullFace(cull == 2 ? GL_FRONT : GL_BACK);
        } else glDisable(GL_CULL_FACE);
    }
    bool PrepareScaler(SpriteScaler scaler) override {
        const bool xbr = scaler == SpriteScaler::Xbrz;
        const auto first = unsigned(xbr ? ScalePass::XbrCorners : ScalePass::Metric);
        const auto last = unsigned(xbr ? ScalePass::XbrOutput : ScalePass::ScaleOutput);
        if (scalers[last].program) return true;
        if (!active()) return false;
        own();
        for (unsigned i=first; i<=last; ++i) {
            if (scalers[i].program) continue;
            const std::string pass = std::string("#define PASS ") + ScalePassNames[i] + "\n" + ScaleFragmentCommon +
                                     (xbr ? XbrzFragment : ScaleFXFragment) + ScaleFragmentMain;
            const GLuint made = linkProgram(ScaleVertexShader,pass.c_str());
            if (!made) return false;
            glUseProgram(made);
            glUniform1i(glGetUniformLocation(made,"source"),0);
            glUniform1i(glGetUniformLocation(made,"second"),1);
            glUseProgram(program);
            scalers[i] = {made,glGetUniformLocation(made,"extent")};
        }
        if (!emptyVao) glGenVertexArrays(1,&emptyVao);
        return true;
    }
    GpuResource* CreateScaleTarget(UINT w, UINT h) override {
        auto texture = std::make_unique<GpuResource>();
        texture->width = w;
        texture->height = h;
        texture->renderTarget = true;
        return CreateTexture(*texture,true) ? texture.release() : nullptr;
    }
    void ReleaseScaleTarget(GpuResource* texture) override {
        ReleaseTexture(*texture);
        delete texture;
    }
    void RunScalePass(ScalePass pass, GpuResource& input, GpuResource& second, GpuResource& output,
                      UINT w, UINT h, UINT sourceWidth, UINT sourceHeight) override {
        auto *a = lookup(input), *b = lookup(second), *to = lookup(output);
        if (!active() || !a || !b || !to) return;
        own();
        to->image.bind();
        glViewport(0,0,w,h);
        pipeline(keyTextureTarget | (UINT(CULL_NONE)<<keyCullShift),true);
        for (int i=0; i<2; ++i) {
            glActiveTexture(GL_TEXTURE0+i);
            glBindTexture(GL_TEXTURE_2D,(i ? b : a)->image.color);
            glBindSampler(i,samplers[ADDRESS_CLAMP-1]);
        }
        const auto& scaler = scalers[unsigned(pass)];
        glUseProgram(scaler.program);
        glUniform2i(scaler.extent,sourceWidth,sourceHeight);
        glBindVertexArray(emptyVao);
        glDrawArrays(GL_TRIANGLES,0,3);
        glBindVertexArray(vao);
        glUseProgram(program);
        scene.bind();
    }
    void Draw(GpuResource* target, DrawTopology topology, UINT count, const void* vertices,
              UINT vertexCount, UINT stride, const uint16_t* indices, UINT key, const DrawConstants& c,
              GpuResource* first, GpuResource* second) override {
        constexpr GLenum modes[] = {0, GL_POINTS, GL_LINES, GL_LINE_STRIP, GL_TRIANGLES, GL_TRIANGLE_STRIP};
        auto* im = destination(target);
        const UINT uv1 = key & keyLightmapped ? 32 : 24;
        if (!active() || !im || !vertices || !count || !vertexCount || stride < uv1+8 || stride > 255 || stride%4 ||
            vertexCount > INT_MAX/stride || count > INT_MAX/4 || (!indices && count > vertexCount) ||
            topology < 1 || topology > 5 || c.targetWidth != im->w || c.targetHeight != im->h) return;
        own();
        bool expand = false;
        if (indices) {
            for (UINT i=0; i<count; ++i) {
                if (indices[i] >= vertexCount) return;
                expand |= indices[i] == UINT16_MAX; // WebGL fixed primitive restart.
            }
        }
        for (int i=0; i<2; ++i) {
            auto* resource = i ? second : first;
            auto* t = resource ? lookup(*resource) : nullptr;
            if (resource && (!t || &t->image == im)) return;
            glActiveTexture(GL_TEXTURE0+i);
            glBindTexture(GL_TEXTURE_2D,t ? t->image.color : white.color);
            // An enlarged page is addressed like the texture it replaces. Magnification filters read linearly.
            const UINT word = c.address[i && c.address[0]>>MagnifyShift != MagnifyScaled ? 1 : 0];
            const UINT address = word&255, mode = address >= 1 && address <= 4 ? address-1 : 0;
            glBindSampler(i,samplers[mode + (word>>8 ? 4 : 0)]);
        }
        im->bind();
        pipeline(key,target != nullptr);
        if (!constantsKnown || std::memcmp(&c,&lastConstants,sizeof(c))) {
            glBufferData(GL_UNIFORM_BUFFER,sizeof(c),&c,GL_STREAM_DRAW);
            std::memcpy(&lastConstants,&c,sizeof(c));
            constantsKnown = true;
        }
        glBufferData(GL_ARRAY_BUFFER,vertexCount*stride,vertices,GL_STREAM_DRAW);
        if (const UINT layout = stride<<8 | uv1; layout != lastLayout) {
            lastLayout = layout;
            glVertexAttribPointer(0,4,GL_FLOAT,false,stride,nullptr);
            glVertexAttribPointer(1,4,GL_UNSIGNED_BYTE,true,stride,reinterpret_cast<void*>(16));
            glVertexAttribPointer(2,4,GL_UNSIGNED_BYTE,true,stride,reinterpret_cast<void*>(20));
            glVertexAttribPointer(3,2,GL_FLOAT,false,stride,reinterpret_cast<void*>(24));
            glVertexAttribPointer(4,2,GL_FLOAT,false,stride,reinterpret_cast<void*>(uv1));
        }
        if (indices) {
            if (expand) wide.assign(indices,indices+count);
            const void* data = expand ? static_cast<const void*>(wide.data()) : indices;
            glBufferData(GL_ELEMENT_ARRAY_BUFFER,count*(expand ? 4 : 2),data,GL_STREAM_DRAW);
            glDrawElements(modes[topology],count,expand ? GL_UNSIGNED_INT : GL_UNSIGNED_SHORT,nullptr);
        } else glDrawArrays(modes[topology],0,count);
        if (target) scene.bind();
    }
};
}

std::unique_ptr<NativeDevice> MakeWebGLDevice() {
    return std::make_unique<Device>();
}
