#include "World.h"
#include <array>
#include <cmath>
#include <cstring>
#include <stdexcept>
#include <string_view>
#include <type_traits>

float ClientSin(float);
namespace web {
void require(bool ok, const char* message) {
    if (!ok) throw std::runtime_error(message);
}

struct Reader {
    std::span<const std::uint8_t> bytes;
    void Read(void* dst, size_t size) {
        require(size <= bytes.size(), "truncated world or model record");
        std::memcpy(dst, bytes.data(), size);
        bytes = bytes.subspan(size);
    }
    template<class T> T get() {
        static_assert(std::is_trivially_copyable_v<T>);
        T value;
        Read(&value, sizeof(value));
        return value;
    }
    int count(size_t stride) {
        int n = get<int>();
        require(n > 0 && n <= 65536 && size_t(n) <= bytes.size()/stride, "invalid RSM mesh count");
        return n;
    }
};

struct vector3d {
    float x=0, y=0, z=0;
    void MatrixMult(const vector3d&, const matrix&);
};
void matrix::Identity() {
    constexpr float identity[12]={1,0,0,0,1,0,0,0,1,0,0,0};
    std::memcpy(values,identity,sizeof(identity));
}
static_assert(sizeof(ModelRotationKey)==20);
struct Node { float position[3], angle, axis[3], scale[3]; };
struct Settings {
    float waterLevel;
    int waterType;
    float waveHeight, waveSpeed, wavePitch;
    int waterAnimation, longitude, latitude;
    vector3d diffuse, ambient;
    int bounds[4];
    void read(Reader&);
};
struct ModelFace {
    std::uint16_t vertices[3], textureVertices[3], texture;
    std::uint32_t twoSided;
};
#include "../../build/world/Upstream.inc"
static_assert(sizeof(WorldModelFileRecord) == 196 && sizeof(ModelFaceRecord) == 24);
static_assert(sizeof(vector3d) == 12 && sizeof(ModelTextureVertex) == 12);

std::string name(std::span<const char> field, std::string_view suffix = {}) {
    auto end = static_cast<const char*>(std::memchr(field.data(), 0, field.size()));
    require(end && end != field.data(), "missing or unterminated world dependency");
    std::string s(field.data(), end);
    require(s.size() > suffix.size() && s.ends_with(suffix) && s.find_first_of("/\\:") == s.npos &&
            s.find("..") == s.npos, "unsupported world dependency path or format");
    return s;
}
using Field = std::array<char, 40>;
bool bounded(float v) { return std::abs(v) <= 1e6f; }
void validate(vector3d v) {
    require(bounded(v.x) && bounded(v.y) && bounded(v.z), "invalid world coordinate");
}

void World::sample(int frame,std::span<ModelVertex> output) const {
    require(frame>=0 && output.size()==triangles.size(),"invalid model sample");
    matrix transform{};
    rotation.Sample(duration ? frame%duration : 0,transform);
    for (size_t i=0;i<triangles.size();++i) {
        const auto& v=triangles[i];
        vector3d local;
        local.x=v.x-origin[0]; local.y=v.y-origin[1]; local.z=v.z-origin[2];
        vector3d point;
        point.MatrixMult(local,transform);
        output[i]={point.x+origin[0],point.y+origin[1],point.z+origin[2],v.u,v.v};
    }
}

World DecodeWorld(std::span<const std::uint8_t> rsw, std::span<const std::uint8_t> rsm) {
    require(!rsw.empty(), "missing RSW");
    Reader w{rsw}, m{rsm};
    World out;
    require(w.get<std::array<char, 6>>() == std::array{'G','R','S','W','\2','\1'}, "expected RSW 2.1");
    w.get<Field>();
    out.ground = name(w.get<Field>(), ".gnd");
    out.terrain = name(w.get<Field>(), ".gat");
    w.get<Field>();
    Settings settings;
    settings.read(w);
    validate(settings.diffuse);
    validate(settings.ambient);
    require(bounded(settings.waterLevel) && bounded(settings.waveHeight) && bounded(settings.waveSpeed) &&
            bounded(settings.wavePitch), "invalid RSW water settings");
    require(w.get<int>() == 1 && w.get<int>() == 1, "expected one RSW model object");
    w.get<Field>();
    require(w.get<int>() == 0 && w.get<float>() == 1 && w.get<int>() == 0, "unsupported RSW animation");
    auto wire = placement(w);
    out.model = name(wire.model, ".rsm");
    auto root = name(wire.node);
    validate(wire.position);
    require(wire.rotation.x == 0 && wire.rotation.y == 0 && wire.rotation.z == 0 &&
            wire.scale.x == 1 && wire.scale.y == 1 && wire.scale.z == 1, "expected translation-only RSW placement");
    // Depth-five quadtree: four vectors per node. No spatial culling in this profile.
    require(w.bytes.size() == 1365 * 48, "invalid RSW spatial tree size");
    while (!w.bytes.empty()) validate(w.get<vector3d>());

    if (rsm.empty()) throw std::runtime_error("missing model/" + out.model);
    require(m.get<std::array<char, 6>>() == std::array{'G','R','S','M','\1','\4'}, "expected RSM 1.4");
    out.origin[0]=wire.position.x; out.origin[1]=wire.position.y; out.origin[2]=wire.position.z;
    out.duration=m.get<int>();
    require(out.duration>=0 && out.duration<=3600000 && m.get<int>() == 1 && m.get<unsigned char>() == 255, "expected bounded opaque flat RSM");
    m.get<std::array<char, 16>>();
    require(m.get<int>() == 1, "expected one RSM texture");
    out.texture = name(m.get<Field>(), ".bmp");
    require(name(m.get<Field>()) == root && m.get<int>() == 1 && name(m.get<Field>()) == root &&
            m.get<Field>()[0] == 0, "expected matching single RSM root");
    require(m.get<int>() == 1 && m.get<int>() == 0, "invalid RSM node texture binding");
    Node node;
    auto transform = readTransform(m, &node);
    require(node.angle == 0, "unsupported RSM node rotation");
    for (int i = 0; i < 3; ++i)
        require(node.position[i] == 0 && node.scale[i] == 1 && bounded(node.axis[i]), "invalid static RSM node");
    for (float v : transform.values) require(bounded(v), "invalid RSM transform");
    int n = m.count(sizeof(vector3d));
    std::vector<vector3d> vertices(n);
    readVertices(m, vertices.data(), n, transform);
    for (auto& v : vertices) {
        v.x += wire.position.x;
        v.y += wire.position.y;
        v.z += wire.position.z;
        validate({v.x, v.y, v.z});
    }
    std::vector<ModelTextureVertex> uv(m.count(sizeof(ModelTextureVertex)));
    m.Read(uv.data(), uv.size() * sizeof(ModelTextureVertex));
    for (auto t : uv) require(t.shaded == 0xffffffff && bounded(t.u) && bounded(t.v), "invalid or tinted RSM UV");
    int faces = m.count(sizeof(ModelFaceRecord));
    out.triangles.reserve(faces * 3);
    for (int i = 0; i < faces; ++i) {
        ModelFace face;
        m.get<ModelFaceRecord>().CopyTo(face);
        require(face.texture == 0 && face.twoSided == 1, "expected two-sided RSM face with texture zero");
        for (int j = 0; j < 3; ++j) {
            require(face.vertices[j] < vertices.size() && face.textureVertices[j] < uv.size(), "invalid RSM face index");
            auto v = vertices[face.vertices[j]];
            auto t = uv[face.textureVertices[j]];
            out.triangles.push_back({v.x, v.y, v.z, t.u, t.v});
        }
    }
    const int keys=m.get<int>();
    require(keys>=0 && keys<=4096 && size_t(keys)<=m.bytes.size()/sizeof(ModelRotationKey),"invalid rotation count");
    require((out.duration==0 && keys==0) || (out.duration>0 && keys>=2),"unsupported rotation timeline");
    out.rotation.reserve(keys);
    for (int i=0;i<keys;++i) {
        auto key=m.get<ModelRotationKey>();
        require((i ? key.frame>out.rotation.back().frame : key.frame==0) && key.frame<=out.duration,"invalid key order");
        float length=0;
        for (float v:{key.x,key.y,key.z,key.w}) length+=v*v;
        require(std::abs(length-1.f)<.0001f,"invalid rotation quaternion");
        out.rotation.push_back(key);
    }
    require(!keys || out.rotation.back().frame==out.duration,"incomplete rotation timeline");
    require(m.get<int>() == 0 && m.bytes.empty(), "unexpected RSM volumes or trailing data");
    return out;
}
}
