#include <algorithm>
#include <cassert>
#include <cstdint>
#include <vector>
#include <stdexcept>

// Authored placement fixture. Production code is generated from both world TUs.
struct WorldModelRecord { int model; };
struct DeferredWorldModel { float distance; const WorldModelRecord* placement; };
std::vector<DeferredWorldModel> g_deferredWorldModels;
struct C3dModelRes { int id; };
struct C3dActor {
    static inline int live=0;
    int id;
    explicit C3dActor(int id):id(id) {++live;}
    ~C3dActor() {--live;}
};
struct ResourceMgr {
    static ResourceMgr& Instance() { static ResourceMgr resources; return resources; }
    C3dModelRes models[3]={{0},{1},{2}};
    int cancelAt=-1;
    C3dModelRes* Load(int id) {
        if(id==cancelAt) throw std::runtime_error("cancelled");
        return id<3 ? models+id : nullptr;
    }
};
C3dActor* CreateWorldModel(const WorldModelRecord& p,C3dModelRes& model) {
    assert(model.id==p.model);
    return new C3dActor(p.model);
}
struct WorldSpatialTree {
    std::vector<int> ids;
    void InsertModel(C3dActor* actor,int depth) {assert(depth==0);ids.push_back(actor->id);}
};
struct CWorld {
    int pending=0,published=0;
    std::vector<C3dActor*> models;
    WorldSpatialTree spatial;
    void Load(); void Publish(); void Unload();
};
#include "ownership.inc"

int main() {
    WorldModelRecord near{0},far{1},missing{9};
    for (bool cancel:{true,false}) {
        CWorld world;
        g_deferredWorldModels={{8,&far},{2,&near},{3,&missing}};
        ResourceMgr::Instance().cancelAt=cancel?1:-1;
        try {
            world.Load();
            assert(!cancel && world.pending==2);
            world.Publish(); world.Publish();
            assert(world.pending==0 && world.published==2);
            assert((world.spatial.ids==std::vector<int>{0,1}));
        } catch(const std::runtime_error&) {
            assert(cancel && world.pending==1 && world.spatial.ids.empty() && C3dActor::live==1);
        }
        world.Unload();
        assert(!world.pending && world.models.empty() && g_deferredWorldModels.empty() && !C3dActor::live);
    }
}
