#pragma once
#include <RendererOpenGL/NativeShaders.h>
#include <GLES3/gl3.h>
#include <cstddef>
#include <cstdio>
#include <string>

namespace {
// WebGL has no clamp-to-border. Reconstruct the black border taps, including
// their fractional contribution under linear filtering, in texel space.
constexpr char helpers[] = R"(
vec4 unpackColor(uint word) {
    return vec4((uvec4(word) >> uvec4(0,8,16,24)) & 255u) / 255.0;
}
vec4 sampleStage(highp sampler2D s, vec2 uv, uint mode) {
    vec4 c = textureLod(s, uv, 0.0); // Every texture has one level.
    if ((mode & 255u) != 4u) return c;
    vec2 size = vec2(textureSize(s, 0));
    vec2 p = uv * size;
    vec2 coverage = (mode >> 8) != 0u // Magnification filters, from bit 16 on, read linearly too.
        ? clamp(min(p, size-p) + 0.5, 0.0, 1.0)
        : step(vec2(0), p) - step(size, p);
    return mix(vec4(0,0,0,1), c, coverage.x * coverage.y);
}
)";

GLuint compile(GLenum type, const char* desktop) {
    std::string source = "#version 300 es\nprecision highp float;\nprecision highp int;\nprecision highp sampler2D;\n";
    if (type == GL_FRAGMENT_SHADER) source += helpers;
    source += desktop;
    auto replace = [&](const std::string& from, const std::string& to) {
        size_t pos = 0;
        while ((pos = source.find(from, pos)) != std::string::npos) {
            source.replace(pos, from.size(), to);
            pos += to.size();
        }
    };
    replace("std140, binding = 0", "std140");
    for (int i = 0; i < 4; ++i) {
        auto qualifier = type == GL_VERTEX_SHADER ? "out " : "in ";
        replace("layout(location = " + std::to_string(i) + ") " + qualifier, qualifier);
    }
    replace("layout(binding = 0) ", "");
    replace("layout(binding = 1) ", "");
    replace("unpackUnorm4x8(", "unpackColor(");
    replace("textureLod(texture0, uv, 0.0)", "sampleStage(texture0, uv, address.x)");
    replace("textureLod(texture1, uv, 0.0)", "sampleStage(texture1, uv, address.x)");
    replace("texture(texture1, coordinate.y == 1u ? uv1 : uv0)",
            "sampleStage(texture1, coordinate.y == 1u ? uv1 : uv0, address.y)");
    GLuint shader = glCreateShader(type);
    auto text = source.c_str();
    glShaderSource(shader, 1, &text, nullptr);
    glCompileShader(shader);
    GLint ok, length;
    glGetShaderiv(shader, GL_COMPILE_STATUS, &ok);
    glGetShaderiv(shader, GL_INFO_LOG_LENGTH, &length);
    std::string log(length, '\0');
    if (length) glGetShaderInfoLog(shader, length, nullptr, log.data());
    std::printf("WebGL shader %x status %d: %s\n", type, ok, log.c_str());
    if (ok) return shader;
    glDeleteShader(shader);
    return 0;
}

bool bindings(GLuint program) {
    GLuint block = glGetUniformBlockIndex(program, "DrawConstants");
    if (block == GL_INVALID_INDEX) return false;
    GLint size;
    glGetActiveUniformBlockiv(program, block, GL_UNIFORM_BLOCK_DATA_SIZE, &size);
    if (size != sizeof(DrawConstants)) return false;
    static_assert(offsetof(DrawConstants, targetHeight) == 4);
    constexpr const char* names[] = {"targetSize", "color0Op", "color0Arg1", "color0Arg2",
        "alpha0Op", "alpha0Arg1", "alpha0Arg2", "color1Op", "color1Arg1", "color1Arg2",
        "alpha1Op", "alpha1Arg1", "alpha1Arg2", "address", "coordinate", "alphaTest",
        "alphaFunction", "alphaReference", "fog", "fogColor", "textureFactor"};
#define FIELD(field) offsetof(DrawConstants, field)
    constexpr GLint offsets[] = {FIELD(targetWidth), FIELD(stage[0][0]), FIELD(stage[0][1]), FIELD(stage[0][2]),
        FIELD(stage[0][3]), FIELD(stage[0][4]), FIELD(stage[0][5]), FIELD(stage[1][0]), FIELD(stage[1][1]),
        FIELD(stage[1][2]), FIELD(stage[1][3]), FIELD(stage[1][4]), FIELD(stage[1][5]), FIELD(address),
        FIELD(coordinate), FIELD(alphaTest), FIELD(alphaFunction), FIELD(alphaReference), FIELD(fog),
        FIELD(fogColor), FIELD(textureFactor)};
#undef FIELD
    constexpr int n = std::size(names);
    static_assert(std::size(offsets) == n);
    GLuint indices[n];
    GLint actual[n];
    glGetUniformIndices(program, n, names, indices);
    for (auto index : indices) if (index == GL_INVALID_INDEX) return false;
    glGetActiveUniformsiv(program, n, indices, GL_UNIFORM_OFFSET, actual);
    for (int i = 0; i < n; ++i) {
        if (actual[i] != offsets[i]) {
            std::fprintf(stderr, "%s offset %d expected %d\n", names[i], actual[i], offsets[i]);
            return false;
        }
    }
    const char* attrs[] = {"position", "diffuseBGRA", "specularBGRA", "texcoord0", "texcoord1"};
    for (int i = 0; i < 5; ++i) if (glGetAttribLocation(program, attrs[i]) != i) return false;
    glUniformBlockBinding(program, block, 0);
    glUseProgram(program);
    for (int i = 0; i < 2; ++i) {
        auto location = glGetUniformLocation(program, i ? "texture1" : "texture0");
        if (location < 0) return false;
        glUniform1i(location, i);
    }
    return true;
}

GLuint linkProgram(const char* vertex, const char* fragment) {
    GLuint vs = compile(GL_VERTEX_SHADER, vertex);
    GLuint fs = compile(GL_FRAGMENT_SHADER, fragment);
    GLuint program = glCreateProgram();
    if (vs) glAttachShader(program, vs);
    if (fs) glAttachShader(program, fs);
    glDeleteShader(vs);
    glDeleteShader(fs);
    glLinkProgram(program);
    GLint ok, length;
    glGetProgramiv(program, GL_LINK_STATUS, &ok);
    glGetProgramiv(program, GL_INFO_LOG_LENGTH, &length);
    std::string log(length, '\0');
    if (length) glGetProgramInfoLog(program, length, nullptr, log.data());
    std::printf("WebGL link status %d: %s\n", ok, log.c_str());
    if (ok) return program;
    glDeleteProgram(program);
    return 0;
}

GLuint makeProgram() {
    GLuint program = linkProgram(NativeVertexShader, NativeFragmentShader);
    if (program && bindings(program)) return program;
    std::fprintf(stderr, "WebGL program link or binding validation failed\n");
    glDeleteProgram(program);
    return 0;
}
}
