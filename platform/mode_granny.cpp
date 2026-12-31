// The parts of the Granny 2.1 runtime that the client calls: .gr2 files, poses and skinning.
// Files use 32-bit pointers, as WebAssembly does, so their objects are used in place.
// tests/client/granny.py compares the results with granny2.dll.
#include <list>
#include "Resource/Models/GrannyModelResource.h"
#include "granny/codec.h"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstring>
#include <memory>
#include <strings.h>
#include <vector>

namespace {
struct Transform { // Position, xyzw orientation and row-major scale/shear, after the flags.
    enum : std::uint32_t { HasPosition=1,HasOrientation=2,HasScale=4 };
    std::uint32_t flags;
    float position[3],orientation[4],scale[9];
};
struct Bone {
    const char* name;
    std::int32_t parent;
    Transform transform;
    float inverseWorld[16];
    void* extra[4];
};
struct Skeleton { const char* name; std::int32_t boneCount; Bone* bones; };
struct Curve { std::int32_t degree,knotCount; const float* knots; std::int32_t controlCount; const float* controls; };
struct Track { const char* name; Curve position,orientation,scale; };
struct TrackGroup { const char* name; std::int32_t scalarCount; void* scalars; std::int32_t trackCount; Track* tracks; };
struct Animation { const char* name; float duration,timeStep; std::int32_t groupCount; TrackGroup** groups; };
struct Vertices { granny_data_type_definition* type; std::int32_t count; const std::uint8_t* data; };
struct Topology {
    std::int32_t groupCount; granny_tri_material_group* groups;
    std::int32_t indexCount; const std::int32_t* indices;
    std::int32_t shortCount; const std::uint16_t* shorts;
};
struct BoneBinding { const char* name; float bounds[6]; std::int32_t triangleCount; void* triangles; };
struct Mesh { granny_mesh head; std::int32_t boneCount; const BoneBinding* bones; };
struct Material;
struct MaterialMap { const char* usage; Material* material; };
struct Material { const char* name; std::int32_t mapCount; MaterialMap* maps; granny_texture* texture; };
struct TextureLevel { std::int32_t stride,size; const std::uint8_t* data; };
struct TextureImage { std::int32_t levelCount; TextureLevel* levels; };
struct Texture { granny_texture head; TextureImage* images; };
static_assert(sizeof(void*)==4 && sizeof(Transform)==68 && sizeof(Bone)==156 && sizeof(Track)==64);
static_assert(sizeof(BoneBinding)==36 && sizeof(Mesh)==36 && sizeof(Texture)==68);

const Skeleton& native(const granny_skeleton* skeleton) { return *reinterpret_cast<const Skeleton*>(skeleton); }
const Mesh& native(const granny_mesh* mesh) { return *reinterpret_cast<const Mesh*>(mesh); }
const Animation& native(const granny_animation* animation) { return *reinterpret_cast<const Animation*>(animation); }
const Vertices& vertices(const granny_mesh* mesh) { return *reinterpret_cast<const Vertices*>(mesh->primaryVertexData); }
const Topology& topology(const granny_mesh* mesh) { return *reinterpret_cast<const Topology*>(mesh->primaryTopology); }

bool sameName(const char* a,const char* b) { return a && b?strcasecmp(a,b)==0:a==b; }
// Returns the bone count for an unknown name.
int findBone(const Skeleton& skeleton,const char* name) {
    int bone=0;
    while (bone<skeleton.boneCount && !sameName(name,skeleton.bones[bone].name)) ++bone;
    return bone;
}

template<class T> T read(const std::uint8_t* data) { T value; std::memcpy(&value,data,sizeof(value)); return value; }

// Position of a member in a vertex, or -1. Every member of a vertex is an array of floats or bytes.
int memberOffset(const granny_data_type_definition* type,const char* name) {
    int offset=0;
    for (;type->type;++type) {
        if (sameName(type->name,name)) return offset;
        offset+=std::max(type->arrayWidth,1)*(type->type==10?4:1);
    }
    return name?-1:offset;
}

void multiply(float* out,const float* a,const float* b) {
    float result[16]{};
    for (int row=0;row<4;++row) for (int column=0;column<3;++column) {
        double sum=row==3?b[12+column]:0;
        for (int i=0;i<3;++i) sum+=double{a[4*row+i]}*b[4*i+column];
        result[4*row+column]=static_cast<float>(sum);
    }
    result[15]=1;
    std::memcpy(out,result,sizeof(result));
}

void toMatrix(float* out,const Transform& t) {
    const double x=t.orientation[0],y=t.orientation[1],z=t.orientation[2],w=t.orientation[3];
    double r[9]={1-2*(y*y+z*z),2*(x*y-w*z),2*(x*z+w*y),
                 2*(x*y+w*z),1-2*(x*x+z*z),2*(y*z-w*x),
                 2*(x*z-w*y),2*(y*z+w*x),1-2*(x*x+y*y)};
    if (t.flags&Transform::HasScale) {
        double scaled[9]{};
        for (int row=0;row<3;++row) for (int column=0;column<3;++column) for (int i=0;i<3;++i)
            scaled[3*row+column]+=r[3*row+i]*t.scale[3*i+column];
        std::copy_n(scaled,9,r);
    }
    for (int column=0;column<3;++column) {
        for (int row=0;row<3;++row) out[4*column+row]=static_cast<float>(r[3*row+column]);
        out[4*column+3]=0;
        out[12+column]=t.position[column];
    }
    out[15]=1;
}

// Samples a B-spline curve. `before` and `after` tell whether the animation repeats on that side.
void sampleCurve(const Curve& curve,int dimension,float time,bool before,bool after,float* out) {
    if (curve.knotCount<=1) { std::copy_n(curve.controls,dimension,out); return; }
    const int degree=curve.degree,last=curve.knotCount-1,period=last;
    int knot=std::lower_bound(curve.knots+1,curve.knots+curve.knotCount,time)-curve.knots;
    if (!after) knot=std::min(knot,last);
    // Knots around `knot`, starting `degree` places before it.
    double knots[4];
    float controls[3][9];
    bool wrapped=false;
    for (int i=0;i<2*degree || i==0;++i) {
        int index=knot-degree+i;
        double offset=0;
        const int end=after?last:curve.knotCount;
        if (index<0) {
            wrapped=true;
            if (before) { offset=-curve.knots[last]; index=std::max(index+period,0); }
            else index=0;
        } else if (index>=end) {
            wrapped=true;
            if (after) { offset=curve.knots[last]; index=std::min(index-period,last); }
            else index=last;
        }
        knots[i]=offset+curve.knots[index];
        if (i<=degree) std::copy_n(curve.controls+std::ptrdiff_t{index}*dimension,dimension,controls[i]);
    }
    if (wrapped && dimension==4) for (int i=1;i<=degree;++i) {
        double dot=0;
        for (int k=0;k<4;++k) dot+=double{controls[i-1][k]}*controls[i][k];
        if (dot<0) for (float& value:controls[i]) value=-value;
    }
    double weights[3]={1,0,0};
    if (degree==1) {
        weights[1]=(time-knots[0])/(knots[1]-knots[0]);
        weights[0]=1-weights[1];
    } else if (degree==2) {
        const double a=(time-knots[1])/(knots[2]-knots[1]),b=(time-knots[0])/(knots[2]-knots[0]);
        weights[2]=(time-knots[1])/(knots[3]-knots[1])*a;
        weights[0]=1-(a+b-a*b);
        weights[1]=1-weights[0]-weights[2];
    }
    double squares=0;
    for (int k=0;k<dimension;++k) {
        double value=0;
        for (int i=0;i<=degree;++i) value+=weights[i]*controls[i][k];
        out[k]=static_cast<float>(value);
        squares+=value*value;
    }
    // The native runtime normalizes with one approximation step, which matters for long rotations.
    if (dimension==4 && degree) for (int k=0;k<4;++k) out[k]=static_cast<float>(out[k]*(3-squares)*0.5);
}

constexpr Transform identity{0,{0,0,0},{0,0,0,1},{1,0,0,0,1,0,0,0,1}};

struct Header { std::uint32_t version,size,crc,sectionOffset,sectionCount,rootType[2],rootObject[2],typeTag; };
struct Section { std::uint32_t compression,offset,packed,size,alignment,firstStop,secondStop,fixupOffset,fixupCount,marshalOffset,marshalCount; };
struct Fixup { std::uint32_t source,section,target; };
constexpr std::uint8_t magic[16]={0xb8,0x67,0xb0,0xca,0xf8,0x6d,0xb1,0x0f,0x84,0x72,0x8c,0x7e,0x5e,0x19,0x00,0x1e};
}

struct granny_file {
    std::vector<std::unique_ptr<std::uint8_t[]>> sections;
    granny_file_info* info;
};
struct granny_control {
    granny_model_instance* instance;
    const Animation* animation;
    const TrackGroup* group;
    std::vector<int> bones; // The bone of each track.
    float clock,local=0;
    int loop=0,loopCount=1;
    bool active=true;
};
struct granny_model_instance {
    const granny_model* model;
    std::vector<granny_control*> controls; // Newest first.
};
struct granny_local_pose { std::vector<Transform> bones; std::vector<int> samples; };
struct granny_world_pose { int count; std::vector<float> world,composite; };
struct granny_mesh_binding { std::vector<std::int32_t> bones; };
struct granny_mesh_deformer { int position,normal,uv,weights,indices,stride; };

static granny_file* loadFile(const std::uint8_t* data,std::size_t size) {
    constexpr std::size_t origin=32;
    if (size<origin+sizeof(Header) || std::memcmp(data,magic,sizeof(magic))!=0) return nullptr;
    const auto header=read<Header>(data+origin);
    // This is the only layout for which the structures above are correct.
    if (header.version!=6 || header.typeTag!=0x8000000f || header.sectionCount>16) return nullptr;
    const auto inside=[&](std::uint64_t offset,std::uint64_t length) { return offset+length<=size; };
    const std::uint64_t table=origin+std::uint64_t{header.sectionOffset};
    if (!inside(table,header.sectionCount*sizeof(Section))) return nullptr;
    std::vector<Section> sections(header.sectionCount);
    std::memcpy(sections.data(),data+table,sections.size()*sizeof(Section));
    auto file=std::make_unique<granny_file>();
    for (const auto& section:sections) {
        if (!inside(section.offset,section.packed) || section.size>64u<<20) return nullptr;
        auto bytes=std::make_unique<std::uint8_t[]>(section.size+1);
        if (section.compression==0 && section.packed==section.size) std::memcpy(bytes.get(),data+section.offset,section.size);
        else if (section.compression!=1 || !granny::decompressSection(data+section.offset,section.packed,bytes.get(),
            section.size,section.firstStop,section.secondStop)) return nullptr;
        file->sections.push_back(std::move(bytes));
    }
    for (std::size_t i=0;i<sections.size();++i) {
        if (!inside(sections[i].fixupOffset,std::uint64_t{sections[i].fixupCount}*sizeof(Fixup))) return nullptr;
        for (std::uint32_t f=0;f<sections[i].fixupCount;++f) {
            const auto fixup=read<Fixup>(data+sections[i].fixupOffset+f*sizeof(Fixup));
            if (std::uint64_t{fixup.source}+4>sections[i].size || fixup.section>=sections.size()
                || fixup.target>sections[fixup.section].size) return nullptr;
            const std::uint8_t* target=file->sections[fixup.section].get()+fixup.target;
            std::memcpy(file->sections[i].get()+fixup.source,&target,4);
        }
    }
    const auto [rootSection,rootOffset]=header.rootObject;
    if (rootSection>=sections.size() || std::uint64_t{rootOffset}+sizeof(granny_file_info)>sections[rootSection].size) return nullptr;
    file->info=reinterpret_cast<granny_file_info*>(file->sections[rootSection].get()+rootOffset);
    // Curves above the second degree do not occur in the game's files.
    for (int a=0;a<file->info->animationCount;++a) {
        const auto& animation=native(file->info->animations[a]);
        for (int g=0;g<animation.groupCount;++g) for (int t=0;t<animation.groups[g]->trackCount;++t) {
            const Track& track=animation.groups[g]->tracks[t];
            const std::pair<const Curve*,int> curves[]={{&track.position,3},{&track.orientation,4},{&track.scale,9}};
            for (const auto& [curve,dimension]:curves)
                if (curve->degree<0 || curve->degree>2 || curve->knotCount<0
                    || curve->controlCount/dimension<curve->knotCount) return nullptr;
        }
    }
    return file.release();
}

static void drop(granny_control* control) {
    if (control->instance) std::erase(control->instance->controls,control);
}

static granny_texture* materialTexture(const Material* material) {
    if (!material) return nullptr;
    if (material->texture) return material->texture;
    for (int i=0;i<material->mapCount;++i)
        if (auto* texture=materialTexture(material->maps[i].material)) return texture;
    return nullptr;
}

extern "C" {
static const granny_pixel_layout rgba{4,{0,8,16,24},{8,8,8,8}};
static granny_data_type_definition pnt332[]={{10,"Position",nullptr,3,{},0},{10,"Normal",nullptr,3,{},0},
    {10,"TextureCoordinates0",nullptr,2,{},0},{}};
const granny_pixel_layout* GrannyRGBA8888PixelFormat=&rgba;
granny_data_type_definition* GrannyPNT332VertexType=pnt332;

bool GrannyVersionsMatch_(std::int32_t major,std::int32_t minor,std::int32_t customization,std::int32_t build) {
    return major==2 && minor==1 && customization==0 && build==5;
}

granny_file* GrannyReadEntireFileFromMemory(std::int32_t size,void* memory) {
    return memory && size>0?loadFile(static_cast<const std::uint8_t*>(memory),size):nullptr;
}
granny_file_info* GrannyGetFileInfo(granny_file* file) { return file?file->info:nullptr; }
void GrannyFreeFileSection(granny_file* file,std::int32_t section) {
    if (file && section>=0 && static_cast<std::size_t>(section)<file->sections.size()) file->sections[section].reset();
}
void GrannyFreeFile(granny_file* file) { delete file; }

bool GrannyTextureHasAlpha(const granny_texture* texture) { return texture->layout.bitsForComponent[3]!=0; }
// The client only asks for the full size as RGBA. Textures that cannot be decoded stay transparent.
void GrannyCopyTextureImage(const granny_texture* texture,std::int32_t image,std::int32_t level,const granny_pixel_layout*,
    std::int32_t width,std::int32_t height,std::int32_t stride,void* pixels) {
    std::memset(pixels,0,std::size_t(stride)*height);
    const auto& source=*reinterpret_cast<const Texture*>(texture);
    if (image<0 || image>=texture->imageCount || level!=0 || source.images[image].levelCount<1
        || width!=texture->width || height!=texture->height || stride!=width*4) return;
    const auto& data=source.images[image].levels[0];
    if (texture->encoding==3 && !granny::decodeTexture(data.data,data.size,width,height,GrannyTextureHasAlpha(texture),
        static_cast<std::uint8_t*>(pixels))) std::memset(pixels,0,std::size_t(stride)*height);
}
granny_texture* GrannyGetMaterialTextureByType(const granny_material* material,std::int32_t type) {
    // The names that 3ds Max, Maya and LightWave exporters give each kind of map.
    static constexpr struct { std::int32_t type; const char* usage; } usages[]={
        {2,"color"},{3,"specularRollOff"},{6,"normalCamera"},{1,"Ambient Color"},{2,"Diffuse Color"},{3,"Specular Color"},
        {4,"Self-Illumination"},{5,"Opacity"},{6,"Bump"},{7,"Reflection"},{8,"Refraction"},{9,"Displacement"},
        {1,"BaseColor"},{2,"BaseColor"},{3,"Specularity"},{4,"Luminosity"},{5,"Transparency"},{7,"ReflectionImage"},
        {8,"RefractionImage"}};
    const auto* source=reinterpret_cast<const Material*>(material);
    for (int i=0;source && i<source->mapCount;++i) {
        auto* texture=materialTexture(source->maps[i].material);
        if (texture) for (const auto& usage:usages)
            if (usage.type==type && sameName(usage.usage,source->maps[i].usage)) return texture;
    }
    return nullptr;
}

std::int32_t GrannyGetMeshVertexCount(const granny_mesh* mesh) { return mesh->primaryVertexData?vertices(mesh).count:0; }
const void* GrannyGetMeshVertices(const granny_mesh* mesh) { return mesh->primaryVertexData?vertices(mesh).data:nullptr; }
granny_data_type_definition* GrannyGetMeshVertexType(const granny_mesh* mesh) { return mesh->primaryVertexData?vertices(mesh).type:nullptr; }
bool GrannyMeshIsRigid(const granny_mesh* mesh) { return native(mesh).boneCount==1; }
std::int32_t GrannyGetMeshIndexCount(const granny_mesh* mesh) {
    if (!mesh->primaryTopology) return 0;
    const auto& source=topology(mesh);
    return source.indexCount?source.indexCount:source.shortCount;
}
std::int32_t GrannyGetMeshBytesPerIndex(const granny_mesh* mesh) {
    return !mesh->primaryTopology?0:topology(mesh).indexCount?4:2;
}
const void* GrannyGetMeshIndices(const granny_mesh* mesh) {
    if (!mesh->primaryTopology) return nullptr;
    const auto& source=topology(mesh);
    return source.indexCount?static_cast<const void*>(source.indices):source.shorts;
}
// The client only asks for 16-bit indices.
void GrannyCopyMeshIndices(const granny_mesh* mesh,std::int32_t,void* output) {
    const auto& source=topology(mesh);
    auto* indices=static_cast<std::uint16_t*>(output);
    if (source.indexCount) std::copy_n(source.indices,source.indexCount,indices);
    else std::copy_n(source.shorts,source.shortCount,indices);
}
const granny_tri_material_group* GrannyGetMeshTriangleGroups(const granny_mesh* mesh) {
    return mesh->primaryTopology?topology(mesh).groups:nullptr;
}
// The client only asks for the PNT332 layout. Members that the mesh lacks are zero.
void GrannyCopyMeshVertices(const granny_mesh* mesh,const granny_data_type_definition*,void* output) {
    const auto& source=vertices(mesh);
    const int position=memberOffset(source.type,"Position"),normal=memberOffset(source.type,"Normal"),
        uv=memberOffset(source.type,"TextureCoordinates0"),stride=memberOffset(source.type,nullptr);
    auto* out=static_cast<GrannyPNT332Vertex*>(output);
    for (int i=0;i<source.count;++i,++out) {
        const std::uint8_t* in=source.data+std::ptrdiff_t{i}*stride;
        *out={};
        if (position>=0) std::memcpy(out->position,in+position,sizeof(out->position));
        if (normal>=0) std::memcpy(out->normal,in+normal,sizeof(out->normal));
        if (uv>=0) std::memcpy(out->uv,in+uv,sizeof(out->uv));
    }
}

granny_mesh_binding* GrannyNewMeshBinding(const granny_mesh* mesh,const granny_skeleton*,const granny_skeleton* to) {
    const auto& source=native(mesh);
    auto* binding=new granny_mesh_binding;
    binding->bones.resize(source.boneCount);
    for (int i=0;i<source.boneCount;++i) {
        const int bone=findBone(native(to),source.bones[i].name);
        binding->bones[i]=bone<native(to).boneCount?bone:0;
    }
    return binding;
}
void GrannyFreeMeshBinding(granny_mesh_binding* binding) { delete binding; }
const std::int32_t* GrannyGetMeshBindingToBoneIndices(const granny_mesh_binding* binding) { return binding->bones.data(); }

granny_mesh_deformer* GrannyNewMeshDeformer(const granny_data_type_definition* input,const granny_data_type_definition*,std::int32_t) {
    if (!input) return nullptr;
    const granny_mesh_deformer layout{memberOffset(input,"Position"),memberOffset(input,"Normal"),
        memberOffset(input,"TextureCoordinates0"),memberOffset(input,"BoneWeights"),memberOffset(input,"BoneIndices"),
        memberOffset(input,nullptr)};
    // Weights and indices are four bytes each in every skinned mesh of the game.
    if (layout.position<0 || layout.normal<0 || layout.uv<0 || layout.weights<0 || layout.indices!=layout.weights+4) return nullptr;
    return new granny_mesh_deformer(layout);
}
void GrannyFreeMeshDeformer(granny_mesh_deformer* deformer) { delete deformer; }
void GrannyDeformVertices(const granny_mesh_deformer* deformer,const std::int32_t* bones,const float* matrices,std::int32_t count,
    const void* source,void* destination) {
    const auto* in=static_cast<const std::uint8_t*>(source);
    auto* out=static_cast<GrannyPNT332Vertex*>(destination);
    for (int i=0;i<count;++i,in+=deformer->stride,++out) {
        float position[3],normal[3];
        std::memcpy(position,in+deformer->position,sizeof(position));
        std::memcpy(normal,in+deformer->normal,sizeof(normal));
        *out={};
        for (int k=0;k<4;++k) {
            const float weight=in[deformer->weights+k]*(1.0f/255);
            if (weight==0) continue;
            const float* m=matrices+std::ptrdiff_t{bones[in[deformer->indices+k]]}*16;
            for (int axis=0;axis<3;++axis) {
                out->position[axis]+=weight*(position[0]*m[axis]+position[1]*m[4+axis]+position[2]*m[8+axis]+m[12+axis]);
                out->normal[axis]+=weight*(normal[0]*m[axis]+normal[1]*m[4+axis]+normal[2]*m[8+axis]);
            }
        }
        std::memcpy(out->uv,in+deformer->uv,sizeof(out->uv));
    }
}

granny_model_instance* GrannyInstantiateModel(const granny_model* model) { return new granny_model_instance{model,{}}; }
// Controls can outlive their model instance.
void GrannyFreeModelInstance(granny_model_instance* instance) {
    if (!instance) return;
    for (auto* control:instance->controls) control->instance=nullptr;
    delete instance;
}
granny_skeleton* GrannyGetSourceSkeleton(const granny_model_instance* instance) { return instance->model->skeleton; }

granny_control* GrannyPlayControlledAnimation(float start,const granny_animation* source,granny_model_instance* instance) {
    const auto& animation=native(source);
    for (int g=0;g<animation.groupCount;++g) {
        const TrackGroup* group=animation.groups[g];
        if (!sameName(group->name,instance->model->name)) continue;
        auto* control=new granny_control{instance,&animation,group,{},start};
        control->bones.reserve(group->trackCount);
        for (int t=0;t<group->trackCount;++t)
            control->bones.push_back(findBone(native(instance->model->skeleton),group->tracks[t].name));
        instance->controls.insert(instance->controls.begin(),control);
        return control;
    }
    return nullptr;
}
void GrannySetControlLoopCount(granny_control* control,std::int32_t count) { control->loopCount=count; }
void GrannySetControlActive(granny_control* control,bool active) { control->active=active; }
void GrannyFreeControl(granny_control* control) {
    if (!control) return;
    drop(control);
    delete control;
}
// A control only completes at a time set through a call that the client does not make.
void GrannyFreeCompletedModelControls(granny_model_instance*) {}
float GrannyGetControlDurationLeft(granny_control* control) {
    // The native library also reports zero for an animation that repeats without end.
    if (control->loop>=control->loopCount) return 0;
    const float duration=control->animation->duration;
    return (control->loopCount-control->loop-1)*duration+(duration-control->local);
}
void GrannySetModelClock(granny_model_instance* instance,float seconds) {
    for (auto* control:instance->controls) {
        const float duration=control->animation->duration;
        float local=control->local+(seconds-control->clock);
        const bool wraps=local<0?!control->loopCount || control->loop>0
            :local>duration && (!control->loopCount || control->loop<control->loopCount-1);
        if (wraps && duration>0) {
            const int loops=static_cast<int>(local/duration);
            control->loop+=loops;
            local-=loops*duration;
            if (local<0) local+=duration;
        }
        control->local=local;
        control->clock=seconds;
    }
}

granny_local_pose* GrannyNewLocalPose(std::int32_t count) {
    return new granny_local_pose{std::vector<Transform>(count,identity),std::vector<int>(count)};
}
void GrannyFreeLocalPose(granny_local_pose* pose) { delete pose; }
void GrannySampleModelAnimations(granny_model_instance* instance,std::int32_t first,std::int32_t count,granny_local_pose* pose) {
    std::fill(pose->samples.begin(),pose->samples.end(),0);
    for (const auto* control:instance->controls) {
        if (!control->active) continue;
        const float time=std::clamp(control->local,0.0f,control->animation->duration);
        const bool before=!control->loopCount || control->loop>0,after=!control->loopCount || control->loop<control->loopCount-1;
        for (int t=0;t<control->group->trackCount;++t) {
            const int bone=control->bones[t];
            if (bone<first || bone>=first+count) continue;
            const Track& track=control->group->tracks[t];
            Transform sample=identity;
            if (track.position.knotCount) {
                sample.flags|=Transform::HasPosition;
                sampleCurve(track.position,3,time,before,after,sample.position);
            }
            if (track.orientation.knotCount) {
                sample.flags|=Transform::HasOrientation;
                sampleCurve(track.orientation,4,time,before,after,sample.orientation);
            }
            if (track.scale.knotCount) {
                sample.flags|=Transform::HasScale;
                sampleCurve(track.scale,9,time,before,after,sample.scale);
            }
            Transform& sum=pose->bones[bone];
            if (!pose->samples[bone]++) { sum=sample; continue; }
            float dot=0;
            for (int k=0;k<4;++k) dot+=sum.orientation[k]*sample.orientation[k];
            sum.flags|=sample.flags;
            for (int k=0;k<3;++k) sum.position[k]+=sample.position[k];
            for (int k=0;k<4;++k) sum.orientation[k]+=dot<0?-sample.orientation[k]:sample.orientation[k];
            for (int k=0;k<9;++k) sum.scale[k]+=sample.scale[k];
        }
    }
    const auto& skeleton=native(instance->model->skeleton);
    for (int bone=first;bone<first+count;++bone) {
        Transform& pose_=pose->bones[bone];
        const int samples=pose->samples[bone];
        if (!samples) pose_=skeleton.bones[bone].transform;
        if (samples<2) continue;
        for (float& value:pose_.position) value/=samples;
        for (float& value:pose_.scale) value/=samples;
        float squares=0;
        for (const float value:pose_.orientation) squares+=value*value;
        for (float& value:pose_.orientation) value/=std::sqrt(squares);
    }
}

granny_world_pose* GrannyNewWorldPose(std::int32_t count) {
    return new granny_world_pose{count,std::vector<float>(count*16),std::vector<float>(count*16)};
}
void GrannyFreeWorldPose(granny_world_pose* pose) { delete pose; }
void GrannyBuildWorldPose(const granny_skeleton* source,std::int32_t first,std::int32_t count,const granny_local_pose* local,
    const float* offset,granny_world_pose* pose) {
    const auto& skeleton=native(source);
    for (int bone=first;bone<first+count;++bone) {
        float* world=&pose->world[bone*16];
        toMatrix(world,local->bones[bone]);
        // Parents come before their children.
        const int parent=skeleton.bones[bone].parent;
        if (parent>=0) multiply(world,world,&pose->world[parent*16]);
        else if (offset) multiply(world,world,offset);
        multiply(&pose->composite[bone*16],skeleton.bones[bone].inverseWorld,world);
    }
}
// The native library merged identical functions, so the client reads the matrices under this name.
const float* GrannyControlModelsNext(const granny_world_pose* pose) { return pose->composite.data(); }
const float* GrannyGetWorldPoseComposite4x4(const granny_world_pose* pose,std::int32_t bone) {
    return bone<pose->count?&pose->composite[bone*16]:nullptr;
}

granny_system_clock GrannyGetSystemSeconds() {
    const std::int64_t now=std::chrono::steady_clock::now().time_since_epoch()/std::chrono::microseconds(1);
    granny_system_clock clock{};
    std::memcpy(clock.data,&now,sizeof(now));
    return clock;
}
float GrannyGetSecondsElapsed(const granny_system_clock* start,const granny_system_clock* end) {
    std::int64_t from,to;
    std::memcpy(&from,start->data,sizeof(from));
    std::memcpy(&to,end->data,sizeof(to));
    return from<to?(to-from)*1e-6f:0;
}
}
