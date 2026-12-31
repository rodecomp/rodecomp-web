// RmlUi's font engine on the page's text code (platform/text/text.js) instead of GDI: each character is drawn once, with a
// whole number of pixels to the next one, into one texture that every face shares. The texture is uploaded once per frame
// when characters were added. Font effects are the desktop plugin's: outline and shadow.
#include "CustomUI.h"

#include "../../../ThirdParty/rmlui/Source/Core/FontEffectOutline.h"
#include "../../../ThirdParty/rmlui/Source/Core/FontEffectShadow.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <map>
#include <unordered_map>
#include <vector>
#include <emscripten.h>

// The whole pixels above and below the baseline.
EM_JS(void,measureFace,(int size,const char* face,int bold,int italic,int* result),{
    const run=Module['textRun'](new Uint8Array([84]),65001,{size,face:UTF8ToString(face),weight:bold ? 700 : 400,italic:!!italic});
    HEAP32.set([Math.round(run.ascent),Math.round(run.descent)],result>>2);
});
// Draws one character. result: the advance, then the width, height, left and top of the box it covers, from the pen and up
// from the baseline. Returns the box's coverage, one byte a pixel, which the caller frees, or null when it is empty.
EM_JS(unsigned char*,drawCharacter,(const char* text,int length,int size,const char* face,int bold,int italic,int* result),{
    const run=Module['textRun'](HEAPU8.subarray(text,text+length),65001,{size,face:UTF8ToString(face),weight:bold ? 700 : 400,italic:!!italic});
    // The pen is one size from the edges, so accents and overhanging letters fit. Its baseline is a whole pixel.
    const edge=size*4, baseline=run.lines[0].baseline, line=size+Math.round(baseline), pixels=new Uint8Array(edge*edge*4);
    const box=run.draw({pixels,width:edge,height:edge},{x:size,y:line-baseline});
    HEAP32[result>>2]=Math.round(run.width);
    if (!box) return 0;
    const memory=_malloc(box.width*box.height);
    for (let y=0,to=memory;y<box.height;++y)
        for (let x=0,from=((box.y+y)*edge+box.x)*4+3;x<box.width;++x,from+=4) HEAPU8[to++]=pixels[from];
    HEAP32.set([box.width,box.height,box.x-size,line-box.y],(result>>2)+1);
    return memory;
});

namespace {
constexpr int kAtlas=1024;
constexpr int kPad=1;

struct Glyph {
    int x=0, y=0, w=0, h=0; // in the atlas
    int left=0, top=0;      // from the pen, and up from the baseline
    int advance=0;
};
struct Face {
    const char* name;
    int size;
    bool bold, italic;
    Rml::FontMetrics metrics{};
    std::unordered_map<char32_t,Glyph> glyphs;
};
struct Effects {
    Rml::Colourb outlineColour, shadowColour;
    int outline=0;
    Rml::Vector2i shadow{0,0};
    bool hasShadow=false;
};

// The families that the page's text code knows. RmlUi gives names in lower case.
const char* known(const Rml::String& family) {
    if (family=="arial") return "Arial";
    if (family=="tahoma") return "Tahoma";
    if (family=="verdana") return "Verdana";
    return "Segoe UI";
}

class Engine final : public Rml::FontEngineInterface {
public:
    Engine() : m_pixels(static_cast<size_t>(kAtlas)*kAtlas,0) {}

    // Rml::Shutdown, before it drops its render managers: the atlas is released through them.
    void Shutdown() override {
        ReleaseFontResources();
        m_effects.clear();
        m_source=Rml::CallbackTextureSource(); // Releases the atlas if a document drew text from it.
        if (m_texture && !m_textureGiven) cui::Renderer()->ReleaseTexture(m_texture);
        m_texture=0;
    }

    Rml::FontFaceHandle GetFontFaceHandle(const Rml::String& family,Rml::Style::FontStyle style,Rml::Style::FontWeight weight,int size) override {
        const char* name=known(family);
        const bool bold=static_cast<int>(weight)>=600, italic=style==Rml::Style::FontStyle::Italic;
        size=std::max(1,size);
        auto& face=m_faces[{name,size,bold,italic}];
        if (!face) {
            face=std::make_unique<Face>(Face{name,size,bold,italic});
            int extent[2];
            measureFace(size,name,bold,italic,extent);
            auto& metrics=face->metrics;
            metrics.size=size;
            metrics.ascent=static_cast<float>(extent[0]);
            metrics.descent=static_cast<float>(extent[1]);
            metrics.line_spacing=metrics.ascent+metrics.descent;
            metrics.x_height=metrics.ascent*0.52f;
            metrics.underline_position=metrics.descent*0.5f;
            metrics.underline_thickness=std::max(1.0f,static_cast<float>(size)/14.0f);
            metrics.has_ellipsis=true;
        }
        return reinterpret_cast<Rml::FontFaceHandle>(face.get());
    }

    Rml::FontEffectsHandle PrepareFontEffects(Rml::FontFaceHandle,const Rml::FontEffectList& effects) override {
        Effects prepared;
        for (const auto& effect:effects) {
            if (const auto* outline=dynamic_cast<const Rml::FontEffectOutline*>(effect.get())) {
                prepared.outline=std::max(1,outline->width);
                prepared.outlineColour=outline->GetColour();
            } else if (const auto* shadow=dynamic_cast<const Rml::FontEffectShadow*>(effect.get())) {
                prepared.shadow=shadow->offset;
                prepared.shadowColour=shadow->GetColour();
                prepared.hasShadow=true;
            }
        }
        if (!prepared.outline && !prepared.hasShadow) return 0;
        m_effects.push_back(std::make_unique<Effects>(prepared));
        return reinterpret_cast<Rml::FontEffectsHandle>(m_effects.back().get());
    }

    const Rml::FontMetrics& GetFontMetrics(Rml::FontFaceHandle handle) override { return reinterpret_cast<Face*>(handle)->metrics; }

    int GetStringWidth(Rml::FontFaceHandle handle,Rml::StringView string,const Rml::TextShapingContext& context,Rml::Character) override {
        Face& face=*reinterpret_cast<Face*>(handle);
        int width=0;
        for (Rml::StringIteratorU8 it(string.begin(),string.begin(),string.end());it;++it)
            width+=Find(face,static_cast<char32_t>(*it)).advance+static_cast<int>(context.letter_spacing);
        return width;
    }

    int GenerateString(Rml::RenderManager& manager,Rml::FontFaceHandle handle,Rml::FontEffectsHandle effectsHandle,Rml::StringView string,
                       Rml::Vector2f position,Rml::ColourbPremultiplied colour,float opacity,const Rml::TextShapingContext& context,
                       Rml::TexturedMeshList& meshes) override {
        Face& face=*reinterpret_cast<Face*>(handle);
        const auto* effects=reinterpret_cast<const Effects*>(effectsHandle);
        Rml::Mesh mesh;
        const auto emit=[&](Rml::Vector2f offset,Rml::ColourbPremultiplied c) {
            float pen=0;
            for (Rml::StringIteratorU8 it(string.begin(),string.begin(),string.end());it;++it) {
                const Glyph& g=Find(face,static_cast<char32_t>(*it));
                if (g.w>0) {
                    const float x0=std::round(position.x+pen+offset.x)+g.left-kPad, y0=std::round(position.y+offset.y)-g.top-kPad;
                    const int base=static_cast<int>(mesh.vertices.size());
                    constexpr float inv=1.0f/kAtlas;
                    for (int q=0;q<4;++q) {
                        const int across=(q&1)*(g.w+2*kPad), down=(q>>1)*(g.h+2*kPad);
                        Rml::Vertex v;
                        v.position={x0+across,y0+down};
                        v.colour=c;
                        v.tex_coord={(g.x-kPad+across)*inv,(g.y-kPad+down)*inv};
                        mesh.vertices.push_back(v);
                    }
                    for (int q:{0,1,2,1,3,2}) mesh.indices.push_back(base+q);
                }
                pen+=g.advance+context.letter_spacing;
            }
            return static_cast<int>(pen);
        };
        if (effects && effects->hasShadow)
            emit({static_cast<float>(effects->shadow.x),static_cast<float>(effects->shadow.y)},effects->shadowColour.ToPremultiplied(opacity));
        if (effects && effects->outline) {
            const float o=static_cast<float>(effects->outline);
            const auto c=effects->outlineColour.ToPremultiplied(opacity);
            for (const Rml::Vector2f d:{Rml::Vector2f{-o,0},{o,0},{0,-o},{0,o},{-o,-o},{o,-o},{-o,o},{o,o}}) emit(d,c);
        }
        const int width=emit({0,0},colour);
        if (!mesh.vertices.empty()) meshes.push_back({std::move(mesh),m_source.GetTexture(manager)});
        return width;
    }

    int GetVersion(Rml::FontFaceHandle) override { return m_version; }

    void ReleaseFontResources() override {
        m_faces.clear();
        std::fill(m_pixels.begin(),m_pixels.end(),0u);
        m_shelfX=0; m_shelfY=1; m_shelfHeight=0;
        m_dirty=true;
        ++m_version;
    }

    void Flush() {
        if (!m_dirty) return;
        if (!m_texture) m_texture=cui::CreateDynamicTexture(kAtlas,kAtlas);
        if (!m_texture) return;
        cui::UpdateDynamicTexture(m_texture,m_pixels.data());
        m_dirty=false;
    }

private:
    const Glyph& Find(Face& face,char32_t codepoint) {
        const auto [found,added]=face.glyphs.try_emplace(codepoint);
        if (added && codepoint!='\n' && codepoint!='\r') Rasterise(face,codepoint,found->second);
        return found->second;
    }

    void Rasterise(const Face& face,char32_t codepoint,Glyph& glyph) {
        const std::string text=Rml::StringUtilities::ToUTF8(static_cast<Rml::Character>(codepoint));
        int box[5];
        std::unique_ptr<unsigned char,decltype(&std::free)> coverage(
            drawCharacter(text.data(),static_cast<int>(text.size()),face.size,face.name,face.bold,face.italic,box),std::free);
        glyph.advance=box[0];
        if (!coverage || !Place(box[1]+2*kPad,box[2]+2*kPad,glyph.x,glyph.y)) return;
        glyph.x+=kPad; glyph.y+=kPad;
        glyph.w=box[1]; glyph.h=box[2]; glyph.left=box[3]; glyph.top=box[4];
        const unsigned char* from=coverage.get();
        for (int row=0;row<glyph.h;++row) {
            auto* to=&m_pixels[static_cast<size_t>(glyph.y+row)*kAtlas+glyph.x];
            for (int column=0;column<glyph.w;++column) to[column]=static_cast<std::uint32_t>(*from++)<<24|0xFFFFFF;
        }
        m_dirty=true;
    }

    // Shelf packing. As on the desktop, a full atlas drops new glyphs; it holds thousands at the sizes of an interface.
    bool Place(int w,int h,int& x,int& y) {
        if (m_shelfX+w>kAtlas) {
            m_shelfY+=m_shelfHeight;
            m_shelfX=m_shelfHeight=0;
        }
        if (m_shelfY+h>kAtlas || w>kAtlas) return false;
        x=m_shelfX; y=m_shelfY;
        m_shelfX+=w;
        m_shelfHeight=std::max(m_shelfHeight,h);
        return true;
    }

    std::map<std::tuple<std::string,int,bool,bool>,std::unique_ptr<Face>> m_faces;
    std::vector<std::unique_ptr<Effects>> m_effects;
    std::vector<std::uint32_t> m_pixels;
    int m_shelfX=0, m_shelfY=1, m_shelfHeight=0; // Row 0 stays clear.
    bool m_dirty=false;
    int m_version=1;
    Rml::TextureHandle m_texture=0;
    bool m_textureGiven=false; // RmlUi has it and releases it.
    Rml::CallbackTextureSource m_source{[this](const Rml::CallbackTextureInterface& texture) {
        Flush();
        texture.SetTextureHandle(m_texture,{kAtlas,kAtlas});
        m_textureGiven=m_texture!=0;
        return m_texture!=0;
    }};
};

Engine* g_engine;
}

Rml::FontEngineInterface* cui::Fonts() {
    if (!g_engine) g_engine=new Engine; // Lives until EndFonts, like RmlUi's references to it.
    return g_engine;
}
void cui::EndFonts() {
    delete g_engine;
    g_engine=nullptr;
}
void cui::FlushFonts() { if (g_engine) g_engine->Flush(); }
