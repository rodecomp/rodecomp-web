#include "Device.h"
#include "Translate.h"
#include <GLES2/gl2ext.h>
#include <emscripten/html5_webgl.h>
#include <algorithm>
#include <cstring>
#include <map>
#include <memory>
#include <tuple>
#include <vector>

namespace webgl {
namespace {
void (*report)(const char*,...);

struct Format { GLenum internal, layout, type; unsigned size; bool depth=false, stencil=false; };
Format describe(format kind) {
    switch (kind) {
    case format::r8_unorm: return {GL_R8,GL_RED,GL_UNSIGNED_BYTE,1};
    case format::r8g8_unorm: return {GL_RG8,GL_RG,GL_UNSIGNED_BYTE,2};
    // RenderLayer_UpdateTexture takes RGBA bytes for every format with four 8-bit channels.
    case format::r8g8b8a8_typeless: case format::r8g8b8a8_unorm: case format::r8g8b8x8_unorm:
    case format::b8g8r8a8_typeless: case format::b8g8r8a8_unorm: case format::b8g8r8x8_unorm: return {GL_RGBA8,GL_RGBA,GL_UNSIGNED_BYTE,4};
    // Browsers only have BC3 as an extension, so update_texture_region unpacks it.
    case format::bc3_unorm: return {GL_RGBA8,GL_RGBA,GL_UNSIGNED_BYTE,4};
    case format::r16_float: return {GL_R16F,GL_RED,GL_HALF_FLOAT,2};
    case format::r16g16_float: return {GL_RG16F,GL_RG,GL_HALF_FLOAT,4};
    case format::r16g16b16a16_float: return {GL_RGBA16F,GL_RGBA,GL_HALF_FLOAT,8};
    case format::r32_float: return {GL_R32F,GL_RED,GL_FLOAT,4};
    case format::r32g32_float: return {GL_RG32F,GL_RG,GL_FLOAT,8};
    case format::r32g32b32a32_float: return {GL_RGBA32F,GL_RGBA,GL_FLOAT,16};
    case format::d32_float: return {GL_DEPTH_COMPONENT32F,GL_DEPTH_COMPONENT,GL_FLOAT,4,true};
    case format::d24_unorm_s8_uint: return {GL_DEPTH24_STENCIL8,GL_DEPTH_STENCIL,GL_UNSIGNED_INT_24_8,4,true,true};
    default: return {};
    }
}
// Textures that WebGL only filters with OES_texture_float_linear.
bool wide(format kind) { return kind==format::r32_float || kind==format::r32g32_float || kind==format::r32g32b32a32_float; }

// BC3 blocks of 4x4 texels, each 8 bytes of alpha and then 8 of colour, as RGBA rows without gaps.
std::vector<unsigned char> unpackBc3(const subresource_data& data,unsigned width,unsigned height) {
    std::vector<unsigned char> result(std::size_t(width)*height*4);
    for (unsigned top=0;top<height;top+=4)
        for (unsigned left=0;left<width;left+=4) {
            const auto* block=static_cast<const unsigned char*>(data.data)+std::size_t(top/4)*data.row_pitch+left/4*16;
            unsigned alpha[8]={block[0],block[1]}, colour[4][3];
            const unsigned steps=alpha[0]>alpha[1] ? 7 : 5;
            for (unsigned i=1;i<steps;++i) alpha[i+1]=((steps-i)*alpha[0]+i*alpha[1]+steps/2)/steps;
            if (steps==5) { alpha[6]=0; alpha[7]=255; }
            std::uint64_t alphas=0;
            for (unsigned i=0;i<6;++i) alphas|=std::uint64_t(block[2+i])<<8*i;
            for (unsigned i=0;i<2;++i) {
                const unsigned packed=block[8+i*2]|block[9+i*2]<<8, red=packed>>11, green=packed>>5&63, blue=packed&31;
                colour[i][0]=red<<3|red>>2; colour[i][1]=green<<2|green>>4; colour[i][2]=blue<<3|blue>>2;
            }
            for (unsigned i=0;i<3;++i) {
                colour[2][i]=(2*colour[0][i]+colour[1][i]+1)/3;
                colour[3][i]=(colour[0][i]+2*colour[1][i]+1)/3;
            }
            for (unsigned i=0;i<16;++i) {
                const unsigned x=left+i%4, y=top+i/4;
                if (x>=width || y>=height) continue;
                const unsigned* chosen=colour[block[12+i/4]>>i%4*2&3];
                auto* texel=&result[(std::size_t(y)*width+x)*4];
                for (unsigned channel=0;channel<3;++channel) texel[channel]=static_cast<unsigned char>(chosen[channel]);
                texel[3]=static_cast<unsigned char>(alpha[alphas>>i*3&7]);
            }
        }
    return result;
}

struct Attribute { GLuint location; GLint size; GLenum type; GLboolean normalized; unsigned offset, step; };
Attribute describe(const input_element& input) {
    Attribute result{input.location,4,GL_FLOAT,GL_FALSE,input.offset,input.instance_step_rate};
    switch (input.format) {
    case format::r32_float: result.size=1; break;
    case format::r32g32_float: result.size=2; break;
    case format::r32g32b32_float: result.size=3; break;
    case format::r32g32b32a32_float: break;
    case format::r8g8b8a8_unorm: case format::b8g8r8a8_unorm: result.type=GL_UNSIGNED_BYTE; result.normalized=GL_TRUE; break;
    default: result.size=0;
    }
    return result;
}

GLenum factor(blend_factor value) {
    constexpr GLenum names[]={GL_ZERO,GL_ONE,GL_SRC_COLOR,GL_ONE_MINUS_SRC_COLOR,GL_DST_COLOR,GL_ONE_MINUS_DST_COLOR,GL_SRC_ALPHA,
        GL_ONE_MINUS_SRC_ALPHA,GL_DST_ALPHA,GL_ONE_MINUS_DST_ALPHA,GL_CONSTANT_COLOR,GL_ONE_MINUS_CONSTANT_COLOR,GL_CONSTANT_ALPHA,
        GL_ONE_MINUS_CONSTANT_ALPHA,GL_SRC_ALPHA_SATURATE};
    const auto index=static_cast<unsigned>(value);
    return index<std::size(names) ? names[index] : GL_ONE;
}
GLenum equation(blend_op value) {
    constexpr GLenum names[]={GL_FUNC_ADD,GL_FUNC_SUBTRACT,GL_FUNC_REVERSE_SUBTRACT,GL_MIN,GL_MAX};
    return names[static_cast<unsigned>(value)];
}
GLenum compare(compare_op value) { return GL_NEVER+static_cast<unsigned>(value); }
GLenum operation(stencil_op value) {
    constexpr GLenum names[]={GL_KEEP,GL_ZERO,GL_REPLACE,GL_INCR,GL_DECR,GL_INVERT,GL_INCR_WRAP,GL_DECR_WRAP};
    return names[static_cast<unsigned>(value)];
}
GLenum topology(primitive_topology value) {
    constexpr GLenum names[]={GL_TRIANGLES,GL_POINTS,GL_LINES,GL_LINE_STRIP,GL_TRIANGLES,GL_TRIANGLE_STRIP,GL_TRIANGLE_FAN};
    const auto index=static_cast<unsigned>(value);
    return index<std::size(names) ? names[index] : GL_TRIANGLES;
}

struct Program { GLuint name=0; bool linked=false, numbered=false; GLint blockSize=0, swapped=-1; }; // numbered: reads gl_VertexID
struct Pipeline {
    const Program* program;
    std::vector<Attribute> attributes;
    blend_desc blend;
    depth_stencil_desc depth;
    GLenum topology;
    unsigned swapped; // Colour inputs in BGRA order, one bit each.
};

Resource* item(std::uint64_t handle) { return reinterpret_cast<Resource*>(static_cast<std::uintptr_t>(handle)); }

struct Device;
struct Commands final : command_list {
    Device& owner;
    Pipeline* pipeline=nullptr;
    GLuint vertices=0;
    std::uint64_t start=0;
    unsigned stride=0;
    explicit Commands(Device& device) : owner(device) {}

    std::uint64_t get_native() const override { return 0; }
    void get_private_data(const std::uint8_t*,std::uint64_t* data) const override { *data=0; }
    void set_private_data(const std::uint8_t*,std::uint64_t) override {}
    device* get_device() override;
    void barrier(std::uint32_t,const resource*,const resource_usage*,const resource_usage*) override {} // WebGL orders the work itself.
    void bind_render_targets_and_depth_stencil(std::uint32_t count,const resource_view* targets,resource_view depth) override;
    void bind_pipeline(pipeline_stage,reshade::api::pipeline) override;
    void bind_pipeline_states(std::uint32_t,const dynamic_state*,const std::uint32_t*) override {} // bind_pipeline sets the stencil reference.
    void bind_viewports(std::uint32_t,std::uint32_t,const viewport* view) override {
        flush();
        glViewport(static_cast<GLint>(view->x),static_cast<GLint>(view->y),static_cast<GLsizei>(view->width),static_cast<GLsizei>(view->height));
        glDepthRangef(view->min_depth,view->max_depth);
    }
    void bind_scissor_rects(std::uint32_t,std::uint32_t,const rect* area) override {
        flush();
        glEnable(GL_SCISSOR_TEST);
        glScissor(area->left,area->top,area->right-area->left,area->bottom-area->top);
    }
    void push_constants(shader_stage,pipeline_layout,std::uint32_t,std::uint32_t,std::uint32_t count,const void* values) override;
    void push_descriptors(shader_stage,pipeline_layout,std::uint32_t,const descriptor_table_update& update) override;
    void flush();
    void submit(GLenum shape,std::uint32_t count,std::uint32_t instances,std::uint32_t first);
    void bind_vertex_buffers(std::uint32_t,std::uint32_t,const resource* buffers,const std::uint64_t* offsets,const std::uint32_t* strides) override {
        flush();
        vertices=item(buffers->handle)->name;
        start=*offsets;
        stride=*strides;
    }
    void draw(std::uint32_t count,std::uint32_t instances,std::uint32_t first,std::uint32_t) override;
    void copy_resource(resource source,resource dest) override { copy_texture_region(source,0,nullptr,dest,0,nullptr,filter_mode::min_mag_mip_point); }
    void copy_texture_region(resource,std::uint32_t,const subresource_box*,resource,std::uint32_t,const subresource_box*,filter_mode) override;
    void clear_depth_stencil_view(resource_view,const float* depth,const std::uint8_t* stencil,std::uint32_t,const rect*) override;
    void clear_render_target_view(resource_view,const float color[4],std::uint32_t,const rect*) override;
    void update_texture_region(const subresource_data& data,resource dest,std::uint32_t level,const subresource_box* box) override;
    void begin_debug_event(const char*,const float*) override {}
    void end_debug_event() override {}
    void insert_debug_marker(const char*,const float*) override {}

    // What no effect calls, or what WebGL2 does not have.
    static void missing(const char* name) { report("RenderLayer: %s is not available in WebGL",name); }
    void end_render_pass() override { missing("end_render_pass"); }
    void bind_index_buffer(resource,std::uint64_t,std::uint32_t) override { missing("bind_index_buffer"); }
    void bind_stream_output_buffers(std::uint32_t,std::uint32_t,const resource*,const std::uint64_t*,const std::uint64_t*,const resource*,const std::uint64_t*) override { missing("bind_stream_output_buffers"); }
    void draw_indexed(std::uint32_t,std::uint32_t,std::uint32_t,std::int32_t,std::uint32_t) override { missing("draw_indexed"); }
    void dispatch(std::uint32_t,std::uint32_t,std::uint32_t) override { missing("dispatch"); }
    void draw_or_dispatch_indirect(indirect_command,resource,std::uint64_t,std::uint32_t,std::uint32_t) override { missing("draw_or_dispatch_indirect"); }
    void copy_buffer_region(resource,std::uint64_t,resource,std::uint64_t,std::uint64_t) override { missing("copy_buffer_region"); }
    void copy_buffer_to_texture(resource,std::uint64_t,std::uint32_t,std::uint32_t,resource,std::uint32_t,const subresource_box*) override { missing("copy_buffer_to_texture"); }
    void copy_texture_to_buffer(resource,std::uint32_t,const subresource_box*,resource,std::uint64_t,std::uint32_t,std::uint32_t) override { missing("copy_texture_to_buffer"); }
    void resolve_texture_region(resource,std::uint32_t,const subresource_box*,resource,std::uint32_t,std::uint32_t,std::uint32_t,std::uint32_t,format) override { missing("resolve_texture_region"); }
    void clear_unordered_access_view_uint(resource_view,const std::uint32_t*,std::uint32_t,const rect*) override { missing("clear_unordered_access_view_uint"); }
    void clear_unordered_access_view_float(resource_view,const float*,std::uint32_t,const rect*) override { missing("clear_unordered_access_view_float"); }
    void generate_mipmaps(resource_view) override { missing("generate_mipmaps"); }
    void begin_query(query_heap,query_type,std::uint32_t) override { missing("begin_query"); }
    void end_query(query_heap,query_type,std::uint32_t) override { missing("end_query"); }
    void copy_query_heap_results(query_heap,query_type,std::uint32_t,std::uint32_t,resource,std::uint64_t,std::uint32_t) override { missing("copy_query_heap_results"); }
    void dispatch_mesh(std::uint32_t,std::uint32_t,std::uint32_t) override { missing("dispatch_mesh"); }
    void dispatch_rays(std::uint64_t,std::uint64_t,std::uint64_t,std::uint64_t,std::uint64_t,std::uint64_t,std::uint64_t,std::uint64_t,std::uint64_t,std::uint64_t,std::uint64_t,std::uint32_t,std::uint32_t,std::uint32_t) override { missing("dispatch_rays"); }
    void copy_acceleration_structure(resource_view,resource_view,acceleration_structure_copy_mode) override { missing("copy_acceleration_structure"); }
    void build_acceleration_structure(acceleration_structure_type,acceleration_structure_build_flags,std::uint32_t,const acceleration_structure_build_input*,resource,std::uint64_t,resource_view,resource_view,acceleration_structure_build_mode) override { missing("build_acceleration_structure"); }
    void query_acceleration_structures(std::uint32_t,const resource_view*,query_heap,query_type,std::uint32_t) override { missing("query_acceleration_structures"); }
    void update_buffer_region(const void*,resource,std::uint64_t,std::uint64_t) override { missing("update_buffer_region"); }
    void begin_render_pass2(std::uint32_t,const render_pass_render_target_desc*,const render_pass_depth_stencil_desc*,render_pass_flags) override { missing("begin_render_pass2"); }
    void bind_descriptor_tables2(shader_stage,pipeline_layout,std::uint32_t,std::uint32_t,const descriptor_table*,std::uint32_t,const std::uint32_t*) override { missing("bind_descriptor_tables2"); }
};

struct Device final : device {
    Commands list{*this};
    GLuint vao=0, uniforms=0, stream=0;
    unsigned enabled=0; // Attribute arrays that are on in the VAO.
    bool floatLinear;
    using Attachments=std::tuple<GLuint,GLuint,GLuint,unsigned,unsigned>;
    std::map<Attachments,GLuint> framebuffers;
    std::map<std::string,Program> programs;
    std::vector<unsigned char> constants;
    // Quads drawn one after the other with the same state, such as the cells of a lake, wait here as triangles and
    // go out as one draw. Everything that changes the state sends them first.
    std::vector<unsigned char> quads;
    unsigned quadStride=0;

    Device() {
        const auto context=emscripten_webgl_get_current_context();
        // Without the first one, effects that need float targets report that they cannot be created.
        emscripten_webgl_enable_extension(context,"EXT_color_buffer_float");
        emscripten_webgl_enable_extension(context,"KHR_parallel_shader_compile");
        floatLinear=emscripten_webgl_enable_extension(context,"OES_texture_float_linear");
        glGenVertexArrays(1,&vao);
        glGenBuffers(1,&uniforms);
        glGenBuffers(1,&stream);
    }
    ~Device() {
        for (const auto& [key,name]:framebuffers) glDeleteFramebuffers(1,&name);
        for (const auto& [key,program]:programs) glDeleteProgram(program.name);
        glDeleteVertexArrays(1,&vao);
        glDeleteBuffers(1,&uniforms);
        glDeleteBuffers(1,&stream);
    }

    // The framebuffer of these attachments. Zero if the browser cannot draw into them.
    GLuint framebuffer(const Resource* color,const Resource* second,const Resource* depth) {
        const Resource& size=color ? *color : *depth;
        const Attachments key{color ? color->name : 0,second ? second->name : 0,depth ? depth->name : 0,size.width,size.height};
        const auto [found,added]=framebuffers.try_emplace(key);
        if (!added) return found->second;
        glGenFramebuffers(1,&found->second);
        glBindFramebuffer(GL_FRAMEBUFFER,found->second);
        if (color) glFramebufferTexture2D(GL_FRAMEBUFFER,GL_COLOR_ATTACHMENT0,GL_TEXTURE_2D,color->name,0);
        if (second) glFramebufferTexture2D(GL_FRAMEBUFFER,GL_COLOR_ATTACHMENT1,GL_TEXTURE_2D,second->name,0);
        if (depth) glFramebufferTexture2D(GL_FRAMEBUFFER,describe(depth->kind).stencil ? GL_DEPTH_STENCIL_ATTACHMENT : GL_DEPTH_ATTACHMENT,GL_TEXTURE_2D,depth->name,0);
        constexpr GLenum both[]={GL_COLOR_ATTACHMENT0,GL_COLOR_ATTACHMENT1};
        if (second) glDrawBuffers(2,both);
        if (glCheckFramebufferStatus(GL_FRAMEBUFFER)!=GL_FRAMEBUFFER_COMPLETE) {
            report("RenderLayer: this browser cannot draw into a texture of format %u",static_cast<unsigned>(size.kind));
            glDeleteFramebuffers(1,&found->second);
            found->second=0;
        }
        return found->second;
    }
    void drop(GLuint texture) {
        list.flush();
        std::erase_if(framebuffers,[&](const auto& entry) {
            const auto& [color,second,depth,width,height]=entry.first;
            if (texture!=color && texture!=second && texture!=depth) return false;
            glDeleteFramebuffers(1,&entry.second);
            return true;
        });
    }

    static GLuint shader(GLenum type,const std::string& text) {
        const GLuint name=glCreateShader(type);
        const char* source=text.c_str();
        glShaderSource(name,1,&source,nullptr);
        glCompileShader(name);
        return name;
    }
    Program& program(const std::string& vertex,const std::string& pixel) {
        const auto [found,added]=programs.try_emplace(vertex+pixel);
        Program& result=found->second;
        if (!added) return result;
        result.name=glCreateProgram();
        result.numbered=vertex.find("gl_VertexID")!=std::string::npos;
        for (const GLuint part:{shader(GL_VERTEX_SHADER,translate(vertex,true).text),shader(GL_FRAGMENT_SHADER,translate(pixel,false).text)}) {
            glAttachShader(result.name,part);
            glDeleteShader(part); // Goes away with the program.
        }
        glLinkProgram(result.name);
        return result;
    }
    // Waits for the browser's compiler.
    bool finish(Program& program,const std::string& vertex,const std::string& pixel) {
        if (program.linked) return true;
        GLint done=0;
        glGetProgramiv(program.name,GL_LINK_STATUS,&done);
        if (!done) {
            char text[2048];
            GLuint parts[2]; GLsizei count=0;
            glGetAttachedShaders(program.name,2,&count,parts);
            for (int i=0;i<count;++i) if (glGetShaderInfoLog(parts[i],sizeof(text),nullptr,text); *text) report("RenderLayer: shader: %s",text);
            glGetProgramInfoLog(program.name,sizeof(text),nullptr,text);
            report("RenderLayer: program: %s",text);
            return false;
        }
        glUseProgram(program.name);
        if (const GLuint block=glGetUniformBlockIndex(program.name,"_Globals"); block!=GL_INVALID_INDEX) {
            glUniformBlockBinding(program.name,block,0);
            glGetActiveUniformBlockiv(program.name,block,GL_UNIFORM_BLOCK_DATA_SIZE,&program.blockSize);
        }
        for (const bool first:{true,false})
            for (const auto& [name,unit]:translate(first ? vertex : pixel,first).samplers)
                glUniform1i(glGetUniformLocation(program.name,name.c_str()),unit);
        program.swapped=glGetUniformLocation(program.name,"web_swapped");
        return program.linked=true;
    }

    std::uint64_t get_native() const override { return 0; }
    void get_private_data(const std::uint8_t*,std::uint64_t* data) const override { *data=0; }
    void set_private_data(const std::uint8_t*,std::uint64_t) override {}
    device_api get_api() const override { return device_api::opengl; }
    bool check_capability(device_caps capability) const override {
        return capability==device_caps::draw_instanced || capability==device_caps::sampler_with_resource_view || capability==device_caps::blit;
    }
    bool check_format_support(format kind,resource_usage) const override { return describe(kind).internal!=0; }

    bool create_sampler(const sampler_desc& desc,sampler* out) override {
        GLuint name;
        glGenSamplers(1,&name);
        const auto filter=static_cast<unsigned>(desc.filter);
        glSamplerParameteri(name,GL_TEXTURE_MIN_FILTER,filter&0x10 ? GL_LINEAR : GL_NEAREST);
        glSamplerParameteri(name,GL_TEXTURE_MAG_FILTER,filter&4 ? GL_LINEAR : GL_NEAREST);
        const auto address=[](texture_address_mode mode) {
            return mode==texture_address_mode::wrap ? GL_REPEAT : mode==texture_address_mode::mirror ? GL_MIRRORED_REPEAT : GL_CLAMP_TO_EDGE;
        };
        glSamplerParameteri(name,GL_TEXTURE_WRAP_S,address(desc.address_u));
        glSamplerParameteri(name,GL_TEXTURE_WRAP_T,address(desc.address_v));
        glSamplerParameteri(name,GL_TEXTURE_WRAP_R,address(desc.address_w));
        *out={name};
        return true;
    }
    void destroy_sampler(sampler value) override {
        const GLuint name=static_cast<GLuint>(value.handle);
        glDeleteSamplers(1,&name);
    }

    bool create_resource(const resource_desc& desc,const subresource_data* initial,resource_usage,resource* out,void**) override {
        list.flush();
        auto result=std::make_unique<Resource>();
        if (desc.type==resource_type::buffer) {
            if (desc.heap!=memory_heap::default_) return false;
            result->target=GL_ARRAY_BUFFER;
            result->bytes=desc.buffer.size;
            glGenBuffers(1,&result->name);
            glBindBuffer(GL_ARRAY_BUFFER,result->name);
            glBufferData(GL_ARRAY_BUFFER,static_cast<GLsizeiptr>(desc.buffer.size),initial ? initial->data : nullptr,GL_STATIC_DRAW);
            *out=handleOf(*result.release());
            return true;
        }
        const Format kind=describe(desc.texture.format);
        const bool solid=desc.type==resource_type::texture_3d;
        if (!kind.internal) report("RenderLayer: texture format %u is not available",static_cast<unsigned>(desc.texture.format));
        if (!kind.internal || desc.texture.levels!=1 || desc.texture.samples!=1 || (!solid && desc.texture.depth_or_layers!=1)) return false;
        result->target=solid ? GL_TEXTURE_3D : GL_TEXTURE_2D;
        result->kind=desc.texture.format;
        result->width=desc.texture.width;
        result->height=desc.texture.height;
        result->depth=desc.texture.depth_or_layers;
        glGenTextures(1,&result->name);
        glBindTexture(result->target,result->name);
        if (solid) glTexStorage3D(GL_TEXTURE_3D,1,kind.internal,result->width,result->height,result->depth);
        else glTexStorage2D(GL_TEXTURE_2D,1,kind.internal,result->width,result->height);
        // Every texture is sampled through a sampler object. These only matter without one.
        glTexParameteri(result->target,GL_TEXTURE_MIN_FILTER,GL_NEAREST);
        glTexParameteri(result->target,GL_TEXTURE_MAG_FILTER,GL_NEAREST);
        const bool drawn=(desc.usage&resource_usage::render_target)==resource_usage::render_target;
        if (drawn && !framebuffer(result.get(),nullptr,nullptr)) {
            glDeleteTextures(1,&result->name);
            drop(result->name);
            return false;
        }
        *out=handleOf(*result.release());
        if (initial) list.update_texture_region(*initial,*out,0,nullptr);
        return true;
    }
    void destroy_resource(resource value) override {
        const std::unique_ptr<Resource> old(item(value.handle));
        if (!old) return;
        list.flush();
        if (old->target==GL_ARRAY_BUFFER) glDeleteBuffers(1,&old->name);
        else { drop(old->name); glDeleteTextures(1,&old->name); }
    }
    resource_desc get_resource_desc(resource value) const override {
        const Resource& found=*item(value.handle);
        if (found.target==GL_ARRAY_BUFFER) return resource_desc(found.bytes,memory_heap::default_,resource_usage::vertex_buffer);
        return resource_desc(found.target==GL_TEXTURE_3D ? resource_type::texture_3d : resource_type::texture_2d,found.width,found.height,
            static_cast<std::uint16_t>(found.depth),1,found.kind,1,memory_heap::default_,resource_usage::shader_resource);
    }
    bool create_resource_view(resource value,resource_usage,const resource_view_desc&,resource_view* out) override {
        *out={value.handle};
        return value.handle!=0;
    }
    void destroy_resource_view(resource_view) override {}
    resource get_resource_from_view(resource_view view) const override { return {view.handle&1 ? 0 : view.handle}; }
    resource_view_desc get_resource_view_desc(resource_view view) const override {
        return resource_view_desc(view.handle&1 ? format::r8g8b8a8_unorm : item(view.handle)->kind);
    }
    void update_texture_region(const subresource_data& data,resource dest,std::uint32_t level,const subresource_box* box) override {
        list.update_texture_region(data,dest,level,box);
    }

    bool create_pipeline(pipeline_layout,std::uint32_t count,const pipeline_subobject* parts,pipeline* out) override {
        list.flush();
        auto result=std::make_unique<Pipeline>();
        std::string vertex,pixel;
        result->topology=GL_TRIANGLES;
        result->swapped=0;
        for (const auto& part:std::span(parts,count)) {
            const auto text=[&] { const auto& shader=*static_cast<const shader_desc*>(part.data); return std::string(static_cast<const char*>(shader.code),shader.code_size); };
            switch (part.type) {
            case pipeline_subobject_type::vertex_shader: vertex=text(); break;
            case pipeline_subobject_type::pixel_shader: pixel=text(); break;
            case pipeline_subobject_type::blend_state: result->blend=*static_cast<const blend_desc*>(part.data); break;
            case pipeline_subobject_type::depth_stencil_state: result->depth=*static_cast<const depth_stencil_desc*>(part.data); break;
            case pipeline_subobject_type::primitive_topology: result->topology=topology(*static_cast<const primitive_topology*>(part.data)); break;
            case pipeline_subobject_type::input_layout:
                for (const auto& input:std::span(static_cast<const input_element*>(part.data),part.count)) {
                    result->attributes.push_back(describe(input));
                    if (!result->attributes.back().size) { report("RenderLayer: vertex format %u is not available",static_cast<unsigned>(input.format)); return false; }
                    if (input.format==format::b8g8r8a8_unorm) result->swapped|=1u<<input.location;
                }
                break;
            default: break;
            }
        }
        Program& built=program(vertex,pixel);
        if (!finish(built,vertex,pixel)) return false;
        result->program=&built;
        *out={reinterpret_cast<std::uintptr_t>(result.release())};
        return true;
    }
    void destroy_pipeline(pipeline value) override {
        list.flush();
        auto* old=reinterpret_cast<Pipeline*>(static_cast<std::uintptr_t>(value.handle));
        if (list.pipeline==old) list.pipeline=nullptr;
        delete old;
    }
    // Uniforms and textures have fixed places here: uniform buffer 0, and the units from 0 up.
    bool create_pipeline_layout(std::uint32_t,const pipeline_layout_param*,pipeline_layout* out) override { *out={1}; return true; }
    void destroy_pipeline_layout(pipeline_layout) override {}

    bool map_buffer_region(resource,std::uint64_t,std::uint64_t,map_access,void**) override { return false; }
    void unmap_buffer_region(resource) override {}
    bool map_texture_region(resource,std::uint32_t,const subresource_box*,map_access,subresource_data*) override { return false; }
    void unmap_texture_region(resource,std::uint32_t) override {}
    void update_buffer_region(const void*,resource,std::uint64_t,std::uint64_t) override { Commands::missing("update_buffer_region"); }
    bool allocate_descriptor_tables(std::uint32_t,pipeline_layout,std::uint32_t,descriptor_table*) override { return false; }
    void free_descriptor_tables(std::uint32_t,const descriptor_table*) override {}
    void get_descriptor_heap_offset(descriptor_table,std::uint32_t,std::uint32_t,descriptor_heap* heap,std::uint32_t* offset) const override { *heap={0}; *offset=0; }
    void copy_descriptor_tables(std::uint32_t,const descriptor_table_copy*) override { Commands::missing("copy_descriptor_tables"); }
    void update_descriptor_tables(std::uint32_t,const descriptor_table_update*) override { Commands::missing("update_descriptor_tables"); }
    bool create_query_heap(query_type,std::uint32_t,query_heap*) override { return false; }
    void destroy_query_heap(query_heap) override {}
    bool get_query_heap_results(query_heap,query_type,std::uint32_t,std::uint32_t,void*,std::uint32_t) override { return false; }
    void set_resource_name(resource,const char*) override {}
    void set_resource_view_name(resource_view,const char*) override {}
    bool create_fence(std::uint64_t,fence_flags,fence*,void**) override { return false; }
    void destroy_fence(fence) override {}
    std::uint64_t get_completed_fence_value(fence) const override { return 0; }
    bool wait(fence,std::uint64_t,std::uint64_t) override { return false; }
    bool signal(fence,std::uint64_t) override { return false; }
    bool get_property(device_properties,void*) const override { return false; }
    std::uint64_t get_resource_gpu_address(resource) const override { return 0; }
    void get_acceleration_structure_size(acceleration_structure_type,acceleration_structure_build_flags,std::uint32_t,const acceleration_structure_build_input*,std::uint64_t*,std::uint64_t*,std::uint64_t*) const override {}
    bool get_pipeline_shader_group_handles(pipeline,std::uint32_t,std::uint32_t,void*) override { return false; }
};

device* Commands::get_device() { return &owner; }

void Commands::bind_render_targets_and_depth_stencil(std::uint32_t count,const resource_view* targets,resource_view depth) {
    flush();
    glBindFramebuffer(GL_FRAMEBUFFER,owner.framebuffer(count ? item(targets[0].handle) : nullptr,count>1 ? item(targets[1].handle) : nullptr,item(depth.handle)));
}

void Commands::bind_pipeline(pipeline_stage,reshade::api::pipeline value) {
    flush();
    pipeline=reinterpret_cast<Pipeline*>(static_cast<std::uintptr_t>(value.handle));
    const auto& [program,attributes,blend,depth,shape,swapped]=*pipeline;
    glUseProgram(program->name);
    if (program->swapped>=0) glUniform1i(program->swapped,static_cast<GLint>(swapped));
    glBindVertexArray(owner.vao);
    unsigned wanted=0;
    for (const auto& attribute:attributes) {
        wanted|=1u<<attribute.location;
        glVertexAttribDivisor(attribute.location,attribute.step);
    }
    for (unsigned i=0;i<16;++i) {
        if ((wanted^owner.enabled)>>i&1) { if (wanted>>i&1) glEnableVertexAttribArray(i); else glDisableVertexAttribArray(i); }
    }
    owner.enabled=wanted;
    if (blend.blend_enable[0]) {
        glEnable(GL_BLEND);
        glBlendFuncSeparate(factor(blend.source_color_blend_factor[0]),factor(blend.dest_color_blend_factor[0]),
                            factor(blend.source_alpha_blend_factor[0]),factor(blend.dest_alpha_blend_factor[0]));
        glBlendEquationSeparate(equation(blend.color_blend_op[0]),equation(blend.alpha_blend_op[0]));
    } else glDisable(GL_BLEND);
    const auto mask=blend.render_target_write_mask[0];
    glColorMask(mask&1 ? GL_TRUE : GL_FALSE,mask&2 ? GL_TRUE : GL_FALSE,mask&4 ? GL_TRUE : GL_FALSE,mask&8 ? GL_TRUE : GL_FALSE);
    glDisable(GL_CULL_FACE);
    if (depth.depth_enable) {
        glEnable(GL_DEPTH_TEST);
        glDepthFunc(compare(depth.depth_func));
        glDepthMask(depth.depth_write_mask ? GL_TRUE : GL_FALSE);
    } else glDisable(GL_DEPTH_TEST);
    if (depth.stencil_enable) {
        // WebGL has one read mask, write mask and reference for both sides, as effects do.
        glEnable(GL_STENCIL_TEST);
        glStencilFuncSeparate(GL_FRONT,compare(depth.front_stencil_func),depth.front_stencil_reference_value,depth.front_stencil_read_mask);
        glStencilFuncSeparate(GL_BACK,compare(depth.back_stencil_func),depth.front_stencil_reference_value,depth.front_stencil_read_mask);
        glStencilOpSeparate(GL_FRONT,operation(depth.front_stencil_fail_op),operation(depth.front_stencil_depth_fail_op),operation(depth.front_stencil_pass_op));
        glStencilOpSeparate(GL_BACK,operation(depth.back_stencil_fail_op),operation(depth.back_stencil_depth_fail_op),operation(depth.back_stencil_pass_op));
        glStencilMask(depth.front_stencil_write_mask);
    } else glDisable(GL_STENCIL_TEST);
}

void Commands::push_constants(shader_stage,pipeline_layout,std::uint32_t,std::uint32_t,std::uint32_t count,const void* values) {
    flush();
    // WebGL refuses a draw whose buffer is shorter than the shader's block.
    const auto size=std::max<size_t>(count*4,pipeline ? pipeline->program->blockSize : 0);
    if (size>count*4) {
        owner.constants.assign(size,0);
        std::memcpy(owner.constants.data(),values,count*4);
        values=owner.constants.data();
    }
    glBindBufferBase(GL_UNIFORM_BUFFER,0,owner.uniforms);
    glBufferData(GL_UNIFORM_BUFFER,static_cast<GLsizeiptr>(size),values,GL_STREAM_DRAW);
}

void Commands::push_descriptors(shader_stage,pipeline_layout,std::uint32_t,const descriptor_table_update& update) {
    flush();
    const auto* values=static_cast<const sampler_with_resource_view*>(update.descriptors);
    for (unsigned i=0;i<update.count;++i) {
        const auto view=values[i].view.handle;
        const unsigned unit=update.binding+i;
        glActiveTexture(GL_TEXTURE0+unit);
        GLuint chosen=static_cast<GLuint>(values[i].sampler.handle);
        if (view&1) glBindTexture(GL_TEXTURE_2D,static_cast<GLuint>(view>>1));
        else {
            const Resource& texture=*item(view);
            glBindTexture(texture.target,texture.name);
            // Such a texture reads as black through a filtering sampler. Its own settings read the nearest texel.
            if (describe(texture.kind).depth || (wide(texture.kind) && !owner.floatLinear)) chosen=0;
        }
        glBindSampler(unit,chosen);
    }
}

void Commands::draw(std::uint32_t count,std::uint32_t instances,std::uint32_t first,std::uint32_t) {
    flush();
    if (pipeline) submit(pipeline->topology,count,instances,first);
}

void Commands::flush() {
    if (owner.quads.empty()) return;
    const auto size=owner.quads.size();
    if (pipeline) {
        glBindBuffer(GL_ARRAY_BUFFER,owner.stream);
        glBufferData(GL_ARRAY_BUFFER,static_cast<GLsizeiptr>(size),owner.quads.data(),GL_STREAM_DRAW);
        vertices=owner.stream;
        start=0;
        stride=owner.quadStride;
        submit(GL_TRIANGLES,static_cast<std::uint32_t>(size/stride),1,0);
    }
    owner.quads.clear();
}

void Commands::submit(GLenum shape,std::uint32_t count,std::uint32_t instances,std::uint32_t first) {
    glBindBuffer(GL_ARRAY_BUFFER,vertices);
    for (const auto& attribute:pipeline->attributes)
        glVertexAttribPointer(attribute.location,attribute.size,attribute.type,attribute.normalized,static_cast<GLsizei>(stride),
                              reinterpret_cast<const void*>(static_cast<std::uintptr_t>(start+attribute.offset)));
    if (instances==1) glDrawArrays(shape,static_cast<GLint>(first),static_cast<GLsizei>(count));
    else glDrawArraysInstanced(shape,static_cast<GLint>(first),static_cast<GLsizei>(count),static_cast<GLsizei>(instances));
}

void Commands::copy_texture_region(resource source,std::uint32_t,const subresource_box* from,resource dest,std::uint32_t,const subresource_box* to,filter_mode) {
    flush();
    Resource &input=*item(source.handle), &output=*item(dest.handle);
    const bool depth=describe(input.kind).depth;
    const GLuint read=owner.framebuffer(depth ? nullptr : &input,nullptr,depth ? &input : nullptr);
    const GLuint write=owner.framebuffer(depth ? nullptr : &output,nullptr,depth ? &output : nullptr);
    glBindFramebuffer(GL_READ_FRAMEBUFFER,read);
    glBindFramebuffer(GL_DRAW_FRAMEBUFFER,write);
    glDisable(GL_SCISSOR_TEST);
    const subresource_box whole{0,0,0,std::min(input.width,output.width),std::min(input.height,output.height),1};
    const auto &a=from ? *from : whole, &b=to ? *to : a;
    glBlitFramebuffer(a.left,a.top,a.right,a.bottom,b.left,b.top,b.right,b.bottom,depth ? GL_DEPTH_BUFFER_BIT : GL_COLOR_BUFFER_BIT,GL_NEAREST);
}

void Commands::clear_render_target_view(resource_view view,const float color[4],std::uint32_t,const rect*) {
    flush();
    glBindFramebuffer(GL_FRAMEBUFFER,owner.framebuffer(item(view.handle),nullptr,nullptr));
    glDisable(GL_SCISSOR_TEST);
    glColorMask(GL_TRUE,GL_TRUE,GL_TRUE,GL_TRUE);
    glClearBufferfv(GL_COLOR,0,color);
}
void Commands::clear_depth_stencil_view(resource_view view,const float* depth,const std::uint8_t* stencil,std::uint32_t,const rect*) {
    flush();
    glBindFramebuffer(GL_FRAMEBUFFER,owner.framebuffer(nullptr,nullptr,item(view.handle)));
    glDisable(GL_SCISSOR_TEST);
    if (depth) { glDepthMask(GL_TRUE); glClearBufferfv(GL_DEPTH,0,depth); }
    if (stencil) { const GLint value=*stencil; glStencilMask(~0u); glClearBufferiv(GL_STENCIL,0,&value); }
}

void Commands::update_texture_region(const subresource_data& data,resource dest,std::uint32_t,const subresource_box* box) {
    flush();
    const Resource& output=*item(dest.handle);
    const Format kind=describe(output.kind);
    const subresource_box area=box ? *box : subresource_box{0,0,0,output.width,output.height,output.depth};
    glBindTexture(output.target,output.name);
    glPixelStorei(GL_UNPACK_ALIGNMENT,1);
    if (output.kind==format::bc3_unorm) {
        const auto texels=unpackBc3(data,area.width(),area.height());
        glTexSubImage2D(GL_TEXTURE_2D,0,area.left,area.top,area.width(),area.height(),kind.layout,kind.type,texels.data());
        glPixelStorei(GL_UNPACK_ALIGNMENT,4);
        return;
    }
    glPixelStorei(GL_UNPACK_ROW_LENGTH,static_cast<GLint>(data.row_pitch/kind.size));
    if (output.target==GL_TEXTURE_3D) {
        glPixelStorei(GL_UNPACK_IMAGE_HEIGHT,static_cast<GLint>(data.slice_pitch/data.row_pitch));
        glTexSubImage3D(GL_TEXTURE_3D,0,area.left,area.top,area.front,area.width(),area.height(),area.depth(),kind.layout,kind.type,data.data);
        glPixelStorei(GL_UNPACK_IMAGE_HEIGHT,0);
    } else glTexSubImage2D(GL_TEXTURE_2D,0,area.left,area.top,area.width(),area.height(),kind.layout,kind.type,data.data);
    glPixelStorei(GL_UNPACK_ROW_LENGTH,0);
    glPixelStorei(GL_UNPACK_ALIGNMENT,4);
}
}

device* makeDevice() { return new Device; }
void destroyDevice(device* value) { delete static_cast<Device*>(value); }
command_list* commands(device* value) { return &static_cast<Device*>(value)->list; }
void forget(device* value,const Resource& texture) { static_cast<Device*>(value)->drop(texture.name); }
void drawOnce(device* value,const void* vertices,unsigned count,unsigned stride) {
    auto& device=*static_cast<Device*>(value);
    const auto* pipeline=device.list.pipeline;
    if (count==4 && pipeline && pipeline->topology==GL_TRIANGLE_STRIP && !pipeline->program->numbered) {
        if (device.quadStride!=stride || device.quads.size()>=1u<<20) device.list.flush();
        device.quadStride=stride;
        const auto at=device.quads.size();
        device.quads.resize(at+std::size_t(stride)*6);
        const auto* from=static_cast<const unsigned char*>(vertices);
        auto* to=device.quads.data()+at;
        std::memcpy(to,from,std::size_t(stride)*3);
        std::memcpy(to+std::size_t(stride)*3,from+std::size_t(stride)*2,stride);
        std::memcpy(to+std::size_t(stride)*4,from+stride,stride);
        std::memcpy(to+std::size_t(stride)*5,from+std::size_t(stride)*3,stride);
        return;
    }
    device.list.flush();
    glBindBuffer(GL_ARRAY_BUFFER,device.stream);
    glBufferData(GL_ARRAY_BUFFER,static_cast<GLsizeiptr>(count)*stride,vertices,GL_STREAM_DRAW);
    device.list.vertices=device.stream;
    device.list.start=0;
    device.list.stride=stride;
    device.list.draw(count,1,0,0);
}
void flush(device* value) { static_cast<Device*>(value)->list.flush(); }
void invalidate(device* value) { flush(value); static_cast<Device*>(value)->list.pipeline=nullptr; }
void prepare(device* value,const std::string& vertex,const std::string& pixel) { static_cast<Device*>(value)->program(vertex,pixel); }
void setLog(void (*log)(const char*,...)) { report=log; }
}
