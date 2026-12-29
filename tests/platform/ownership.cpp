#include <windows.h>
#include "Archive/PakName.h"
#include "Utility/Async/NRecycleObjectPoolMgr.h"
#include <cassert>

struct Sample : NRecycleObject {
    Sample():NRecycleObject("probe") { ++live; }
    ~Sample() override { --live; }
    void Reset() override { ++resets; value=0; }
    int value=0, resets=0;
    static inline int live=0;
};
struct Pools : NRecycleObjectPoolMgr {
    NRecycleObjectPool<Sample> pool{1};
    Pools() { m_pools.emplace("probe",&pool); }
};
int main() {
    static_assert(sizeof(GUID)==16 && offsetof(GUID,Data4)==8);
    static_assert(sizeof(CANDIDATELIST)==28 && offsetof(CANDIDATELIST,dwOffset)==24);
    static_assert(sizeof(COLORREF)==4);
    myGPack::PakName name("DATA\\Texture\\\xC7\xD1.BMP");
    assert(name==myGPack::PakName("data\\texture\\\xC7\xD1.bmp"));
    assert(name!=myGPack::PakName("data/texture/\xC7\xD1.bmp"));
    for (int i=0;i<2;++i) {
        Pools pools;
        assert(!pools.Acquire("other"));
        auto first=static_cast<Sample*>(pools.Acquire("probe"));
        assert(first && first->resets==1 && Sample::live==1);
        first->value=70;
        pools.Release("probe",first);
        auto next=static_cast<Sample*>(pools.Acquire("probe"));
        assert(first==next && next->resets==2 && !next->value);
        assert(pools.Acquire("probe")!=next && Sample::live==2);
    }
    assert(Sample::live==0);
}
