// Runs the client's Granny calls on .gr2 files. granny.py builds it against granny2.dll and against
// platform/mode_granny.cpp, then compares the output. All structures have 32-bit pointers in both.
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>

#ifdef _WIN32
#include <windows.h>
static FARPROC address(const char* name) {
    static const HMODULE library=LoadLibraryA("granny2.dll");
    const FARPROC result=library?GetProcAddress(library,name):nullptr;
    if (!result) { std::fprintf(stderr,"Missing %s\n",name); std::exit(3); }
    return result;
}
#define GRANNY(result,name,size,...) \
    static result (__stdcall* const name)(__VA_ARGS__)=reinterpret_cast<result (__stdcall*)(__VA_ARGS__)>(address("_" #name "@" #size));
#define DATA(name) static void* const name=*reinterpret_cast<void**>(address(#name));
#else
#define GRANNY(result,name,size,...) extern "C" result name(__VA_ARGS__);
#define DATA(name) extern "C" void* name;
#endif

DATA(GrannyRGBA8888PixelFormat)
DATA(GrannyPNT332VertexType)
GRANNY(void*,GrannyReadEntireFileFromMemory,8,int,void*)
GRANNY(char*,GrannyGetFileInfo,4,void*)
GRANNY(void,GrannyFreeFileSection,8,void*,int)
GRANNY(void,GrannyFreeFile,4,void*)
GRANNY(bool,GrannyTextureHasAlpha,4,void*)
GRANNY(void,GrannyCopyTextureImage,32,void*,int,int,void*,int,int,int,void*)
GRANNY(char*,GrannyGetMaterialTextureByType,8,void*,int)
GRANNY(int,GrannyGetMeshVertexCount,4,void*)
GRANNY(void*,GrannyGetMeshVertices,4,void*)
GRANNY(void*,GrannyGetMeshVertexType,4,void*)
GRANNY(bool,GrannyMeshIsRigid,4,void*)
GRANNY(int,GrannyGetMeshIndexCount,4,void*)
GRANNY(int,GrannyGetMeshBytesPerIndex,4,void*)
GRANNY(void,GrannyCopyMeshIndices,12,void*,int,void*)
GRANNY(int*,GrannyGetMeshTriangleGroups,4,void*)
GRANNY(void,GrannyCopyMeshVertices,12,void*,void*,void*)
GRANNY(void*,GrannyNewMeshBinding,12,void*,void*,void*)
GRANNY(int*,GrannyGetMeshBindingToBoneIndices,4,void*)
GRANNY(void*,GrannyNewMeshDeformer,12,void*,void*,int)
GRANNY(void,GrannyDeformVertices,24,void*,void*,const float*,int,void*,void*)
GRANNY(void*,GrannyInstantiateModel,4,void*)
GRANNY(void,GrannyFreeModelInstance,4,void*)
GRANNY(char*,GrannyGetSourceSkeleton,4,void*)
GRANNY(void*,GrannyPlayControlledAnimation,12,float,void*,void*)
GRANNY(void,GrannySetControlLoopCount,8,void*,int)
GRANNY(void,GrannySetControlActive,8,void*,bool)
GRANNY(void,GrannyFreeControl,4,void*)
GRANNY(void,GrannyFreeCompletedModelControls,4,void*)
GRANNY(float,GrannyGetControlDurationLeft,4,void*)
GRANNY(void,GrannySetModelClock,8,void*,float)
GRANNY(void*,GrannyNewLocalPose,4,int)
GRANNY(void,GrannySampleModelAnimations,16,void*,int,int,void*)
GRANNY(void*,GrannyNewWorldPose,4,int)
GRANNY(void,GrannyBuildWorldPose,24,void*,int,int,void*,const float*,void*)
GRANNY(const float*,GrannyControlModelsNext,4,void*)
GRANNY(const float*,GrannyGetWorldPoseComposite4x4,8,void*,int)

template<class T> static T at(void* base,int offset) { return *reinterpret_cast<T*>(static_cast<char*>(base)+offset); }

static FILE* floats;
static void hash(const char* name,const void* data,std::size_t size) {
    std::uint32_t value=2166136261u;
    for (std::size_t i=0;i<size;++i) value=(value^static_cast<const std::uint8_t*>(data)[i])*16777619u;
    std::printf("%s %u bytes %08x\n",name,static_cast<unsigned>(size),value);
}
static void values(const char* name,const float* data,std::size_t count) {
    std::printf("%s %u floats\n",name,static_cast<unsigned>(count));
    std::fwrite(data,4,count,floats);
}

static void* load(const char* path,std::vector<char>& bytes) {
    FILE* input=std::fopen(path,"rb");
    if (!input) { std::fprintf(stderr,"Cannot open %s\n",path); std::exit(4); }
    std::fseek(input,0,SEEK_END);
    bytes.resize(std::ftell(input));
    std::rewind(input);
    if (std::fread(bytes.data(),1,bytes.size(),input)!=bytes.size()) std::exit(4);
    std::fclose(input);
    void* file=GrannyReadEntireFileFromMemory(static_cast<int>(bytes.size()),bytes.data());
    if (!file) { std::printf("Not loaded: %s\n",path); std::exit(5); }
    return file;
}

// Arguments: float output, model file, animation files.
int main(int argc,char** argv) {
    floats=std::fopen(argv[1],"wb");
    if (!floats || argc<4) return 2;
    std::setvbuf(floats,nullptr,_IOFBF,1<<20);
    std::setvbuf(stdout,nullptr,_IOFBF,1<<20);
    std::vector<std::vector<char>> bytes(argc);
    void* file=load(argv[2],bytes[2]);
    char* info=GrannyGetFileInfo(file);
    for (int i=0;i<at<int>(info,0x10);++i) {
        char* texture=at<char**>(info,0x14)[i];
        const int width=at<int>(texture,8),height=at<int>(texture,12);
        std::vector<char> pixels(width*height*4);
        GrannyCopyTextureImage(texture,0,0,GrannyRGBA8888PixelFormat,width,height,width*4,pixels.data());
        std::printf("texture %s %dx%d alpha %d\n",at<char*>(texture,0),width,height,GrannyTextureHasAlpha(texture));
        hash("pixels",pixels.data(),pixels.size());
    }
    void* model=at<void**>(info,0x44)[0];
    void* instance=GrannyInstantiateModel(model);
    char* skeleton=GrannyGetSourceSkeleton(instance);
    const int bones=at<int>(skeleton,4),meshes=at<int>(model,0x4c);
    struct Part { void *mesh,*deformer; int* bones; };
    std::vector<Part> parts;
    for (int i=0;i<meshes;++i) {
        void* mesh=at<void**>(model,0x50)[i];
        Part part{mesh,nullptr,GrannyGetMeshBindingToBoneIndices(GrannyNewMeshBinding(mesh,skeleton,skeleton))};
        const int count=GrannyGetMeshIndexCount(mesh),vertices=GrannyGetMeshVertexCount(mesh),materials=at<int>(mesh,0x14);
        std::vector<std::uint16_t> indices(count+2);
        GrannyCopyMeshIndices(mesh,2,indices.data());
        const int* group=GrannyGetMeshTriangleGroups(mesh);
        std::printf("mesh %s rigid %d vertices %d index size %d group %d %d %d\n",at<char*>(mesh,0),GrannyMeshIsRigid(mesh),
            vertices,GrannyGetMeshBytesPerIndex(mesh),group[0],group[1],group[2]);
        hash("indices",indices.data(),count*2);
        hash("bones",part.bones,at<int>(mesh,0x1c)*4);
        for (int m=0;m<materials;++m) {
            char* texture=GrannyGetMaterialTextureByType(at<void**>(mesh,0x18)[m],2);
            std::printf("material %s\n",texture?at<char*>(texture,0):"none");
        }
        if (GrannyMeshIsRigid(mesh)) {
            std::vector<float> copy(vertices*8);
            GrannyCopyMeshVertices(mesh,GrannyPNT332VertexType,copy.data());
            values("rigid",copy.data(),copy.size());
        } else {
            part.deformer=GrannyNewMeshDeformer(GrannyGetMeshVertexType(mesh),GrannyPNT332VertexType,2);
            std::printf("deformer %d\n",part.deformer!=nullptr);
        }
        parts.push_back(part);
    }
    for (int section:{1,2,4,5}) GrannyFreeFileSection(file,section);

    void* local=GrannyNewLocalPose(bones);
    void* world=GrannyNewWorldPose(bones);
    const auto frame=[&](float seconds) {
        GrannySetModelClock(instance,seconds);
        GrannySampleModelAnimations(instance,0,bones,local);
        GrannyBuildWorldPose(skeleton,0,bones,local,nullptr,world);
        GrannyFreeCompletedModelControls(instance);
        std::printf("time %.4f\n",seconds);
        values("matrices",GrannyControlModelsNext(world),bones*16);
        values("last",GrannyGetWorldPoseComposite4x4(world,bones-1),16);
        for (const auto& part:parts) if (part.deformer) {
            std::vector<float> output(GrannyGetMeshVertexCount(part.mesh)*8);
            GrannyDeformVertices(part.deformer,part.bones,GrannyControlModelsNext(world),GrannyGetMeshVertexCount(part.mesh),
                GrannyGetMeshVertices(part.mesh),output.data());
            values("deformed",output.data(),output.size());
        }
    };
    frame(0); // Without an animation the model shows its stored pose.
    void* first=nullptr;
    for (int a=3;a<argc;++a) {
        void* animation=at<void**>(GrannyGetFileInfo(load(argv[a],bytes[a])),0x54)[0];
        if (!first) first=animation;
        const float duration=at<float>(animation,4);
        for (int loops:{0,1,3}) {
            void* control=GrannyPlayControlledAnimation(0,animation,instance);
            std::printf("animation %s loops %d played %d\n",argv[a],loops,control!=nullptr);
            if (!control) continue;
            GrannySetControlLoopCount(control,loops);
            // Every curve segment, the ends, several repeats at once and a step back.
            for (int step=0;step<=40;++step) {
                frame(step*duration/16);
                std::printf("ends %d %d\n",GrannyGetControlDurationLeft(control)>0,GrannyGetControlDurationLeft(control)<0.1f);
                const float left=GrannyGetControlDurationLeft(control);
                if (loops) values("left",&left,1);
            }
            frame(duration*7.3f);
            frame(duration*6.1f);
            GrannySetControlActive(control,false);
            frame(duration*6.2f);
            GrannyFreeControl(control);
        }
        // Two animations at once, as after an attack.
        void* one=GrannyPlayControlledAnimation(0,first,instance);
        void* two=GrannyPlayControlledAnimation(0,animation,instance);
        GrannySetControlLoopCount(two,0);
        for (int step=0;step<=12;++step) frame(step*duration/7);
        GrannyFreeControl(one);
        GrannyFreeControl(two);
    }
    void* control=GrannyPlayControlledAnimation(0,first,instance);
    GrannyFreeModelInstance(instance);
    GrannyFreeControl(control);
    GrannyFreeFile(file);
    std::fclose(floats);
    std::printf("done\n");
}
