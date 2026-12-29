#include "mode_platform.h"
#include "File/File.h"
#include "File/ResourcePath.h"
#include <cassert>
#include <sys/stat.h>
UINT g_textCodePage=949;
int main() {
    char out[4]{};
    const char name[5]={'a','b','c','d','e'};
    assert(strncpy_s(out,sizeof(out),name,_TRUNCATE)==80 && !std::strcmp(out,"abc"));
    assert(strncpy_s(out,sizeof(out),name,5)==ERANGE && !out[0]);
    assert(strncpy_s(out,sizeof(out),name,2)==0 && !std::strcmp(out,"ab"));
    for (auto root:{"/archive","/loose"}) {
        assert(!mkdir(root,0700));
        std::string dir=std::string(root)+"/data";
        assert(!mkdir(dir.c_str(),0700));
        auto* f=std::fopen((dir+"/item").c_str(),"wb");assert(f);
        assert(std::fwrite(root+1,1,4,f)==4);std::fclose(f);
    }
    assert(ResourceExists("item",true) && ResourceExists("item",false));
    assert(!ResourceExists("../item",false) && !ResourceExists("missing",true));
    CFile f;
    assert(f.Open("item",0,true,false));
    char data[4];assert(f.Peek(data,4) && !std::memcmp(data,"arch",4));
    assert(f.Read(data,2) && !f.ReadPtr(UINT32_MAX));
    assert(!std::memcmp(f.ReadPtr(2),"ch",2) && f.IsEOF());
    assert(f.Seek(-1,SEEK_END) && !f.Read(data,2));
    assert(f.Open("data\\item",0,false,true) && f.Read(data,4) && !std::memcmp(data,"loos",4));
    for (auto bad:{"../escape","/absolute","c:\\file","dir/../x","a//b"}) assert(!f.Open(bad,1,false,false));
    assert(f.Open("nested/save",1,false,false) && f.Write("test",4));
    assert(f.Open("nested/save",0,false,false) && f.Read(data,4) && !std::memcmp(data,"test",4));
    // The size outlives the data: native script loading reads it after closing.
    const auto size=f.GetSize();
    f.Close();f.Close();assert(!f.Read(data,1) && size && f.GetSize()==size && !f.GetData());
}
