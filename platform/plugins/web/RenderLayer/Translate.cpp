#include "Translate.h"
#include <cstdlib>
#include <string_view>

namespace webgl {
namespace {
constexpr std::string_view head=R"(#version 300 es
precision highp float;
precision highp int;
precision highp sampler2D;
precision highp sampler3D;
precision highp isampler2D;
precision highp usampler2D;
#define precise
#define noperspective
#define dFdxCoarse dFdx
#define dFdyCoarse dFdy
#define dFdxFine dFdx
#define dFdyFine dFdy
#define fwidthCoarse fwidth
#define fwidthFine fwidth
)";
// The four texels around a place, in textureGather's order.
constexpr std::string_view gather=R"(vec4 web_gather(sampler2D s, vec2 uv, ivec2 offset, int channel) {
    ivec2 last = textureSize(s, 0) - 1;
    ivec2 at = ivec2(floor(uv * vec2(last + 1) - 0.5)) + offset;
    #define WEB_TEXEL(x, y) texelFetch(s, clamp(at + ivec2(x, y), ivec2(0), last), 0)[channel]
    return vec4(WEB_TEXEL(0, 1), WEB_TEXEL(1, 1), WEB_TEXEL(1, 0), WEB_TEXEL(0, 0));
}
#define textureGather(s, uv, channel) web_gather(s, uv, ivec2(0), channel)
#define textureGatherOffset(s, uv, offset, channel) web_gather(s, uv, offset, channel)
)";

// Desktop GLSL can also repeat a single number: "depth.xxx". These take a number or a vector.
std::string repeats() {
    std::string text;
    for (const char* prefix:{"","i","u","b"})
        for (const char size:{'2','3','4'}) {
            const std::string name="web_"+std::string(size-'0','x'), result=std::string(prefix)+"vec"+size;
            const char* one=*prefix=='i' ? "int" : *prefix=='u' ? "uint" : *prefix=='b' ? "bool" : "float";
            text+=result+' '+name+'('+one+" v) { return "+result+"(v); }\n";
            for (const char from:{'2','3','4'}) text+=result+' '+name+'('+prefix+"vec"+from+" v) { return v."+std::string(size-'0','x')+"; }\n";
        }
    return text;
}
bool word(char c) { return (c>='0' && c<='9') || (c>='A' && c<='Z') || (c>='a' && c<='z') || c=='_'; }
// "a * b[1].z.xxx" becomes "a * web_xxx(b[1].z)".
std::string repeat(std::string line) {
    for (size_t dot=0;(dot=line.find(".xx",dot))!=line.npos;) {
        size_t end=dot+1;
        while (end<line.size() && line[end]=='x') ++end;
        if ((end<line.size() && word(line[end])) || end-dot>5) { dot=end; continue; }
        size_t start=dot;
        for (int depth=0;start;--start) {
            const char c=line[start-1];
            if (c==']' || c==')') ++depth;
            else if (c=='[' || c=='(') { if (!depth) break; --depth; }
            else if (!depth && !word(c) && c!='.') break;
        }
        const std::string call="web_"+line.substr(dot+1,end-dot-1)+'('+line.substr(start,dot-start)+')';
        line.replace(start,end-start,call);
        dot=start+call.size();
    }
    return line;
}

bool take(std::string_view& text,std::string_view start) {
    if (!text.starts_with(start)) return false;
    text.remove_prefix(start.size());
    return true;
}
}

Translated translate(const std::string& source,bool vertex) {
    Translated result;
    std::string& out=result.text;
    out.reserve(source.size()+2048);
    out=head;
    if (vertex) out+="uniform int web_swapped;\n";
    if (source.find("textureGather")!=source.npos) out+=gather;
    static const std::string helpers=repeats();
    if (source.find(".xx")!=source.npos) out+=helpers;
    for (std::string_view rest=source;!rest.empty();) {
        const auto end=rest.find('\n');
        std::string_view line=rest.substr(0,end);
        rest.remove_prefix(end==rest.npos ? rest.size() : end+1);
        if (line.starts_with("#version") || line.starts_with("#extension")) continue;
        // Hints for the desktop compilers, such as [[unroll]].
        if (line=="#if GL_EXT_control_flow_attributes") line="#if 0";
        if (take(line,"layout(binding = ")) {
            // "3) uniform sampler3D V_xCaustic;"
            const auto name=line.substr(line.rfind(' ')+1);
            result.samplers.emplace_back(name.substr(0,name.size()-1),std::atoi(line.data()));
            out+=line.substr(line.find(')')+2);
        } else if (take(line,"layout(std140, column_major, binding = 0)")) {
            out+="layout(std140, column_major)";
            out+=line;
        } else if (std::string_view parts=line; take(parts,"layout(location = ")) {
            // "2) out vec2 _return_uv;". Stages are matched by name here, so what passes between them is named after its location.
            const std::string location(parts.substr(0,parts.find(')')));
            const auto declared=parts.substr(location.size()+2);
            const auto last=declared.rfind(' ');
            const std::string name(declared.substr(last+1,declared.size()-last-2));
            const bool input=(' '+std::string(declared)).find(" in ")!=std::string::npos;
            if (input!=vertex) (out+=declared.substr(0,last+1))+="web_between"+location+";\n#define "+name+" web_between"+location;
            else if (input && declared.substr(0,last).ends_with("vec4"))
                // There is no vertex format for colours in BGRA order.
                (out+=line.substr(0,line.size()-name.size()-1))+="web_input"+location+";\n#define "+name+" ((web_swapped >> "+location+" & 1) != 0 ? web_input"
                    +location+".bgra : web_input"+location+")";
            else out+=line;
        } else if (line.starts_with("\tuint ") && line.ends_with(" = gl_VertexID;")) {
            out+=line.substr(0,line.size()-12);
            out+="uint(gl_VertexID);";
        } else {
            out+=line.find(".xx")==line.npos ? std::string(line) : repeat(std::string(line));
            // Effects write Direct3D's depth from 0 to 1. WebGL clips from -1 to 1.
            // It also has no size for points of its own, where desktop OpenGL has 1.
            if (vertex && line=="\tgl_Position.y = -gl_Position.y;") out+="\n\tgl_Position.z = 2.0 * gl_Position.z - gl_Position.w;\n\tgl_PointSize = 1.0;";
        }
        out+='\n';
    }
    return result;
}
}
