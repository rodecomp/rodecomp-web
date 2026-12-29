#undef NDEBUG
#include "mode_files.h"
#include "File/File.h"
#include "File/ResourcePath.h"
#include <cassert>
#include <set>
#include <sys/stat.h>

UINT g_textCodePage=949;

static void put(const char* path,const char* text) {
    auto* f=web::openFile(path,"wb"); assert(f);
    std::fputs(text,f); std::fclose(f);
}
static std::string get(const char* path) {
    auto* f=web::openFile(path,"rb"); if (!f) return "missing";
    char text[32]{}; std::fread(text,1,31,f); std::fclose(f); return text;
}
static std::set<std::string> list(const char* pattern) {
    std::set<std::string> names;
    WIN32_FIND_DATAA found;
    const auto search=FindFirstFileA(pattern,&found);
    if (search==INVALID_HANDLE_VALUE) {assert(!FindClose(search));return names;}
    do names.insert(found.cFileName); while (FindNextFileA(search,&found));
    assert(FindClose(search));
    return names;
}

int main() {
    assert(web::nativePath("\\Chat\\.\\a.txt")=="Chat/a.txt" && web::nativePath("data\\..\\_tmp\\x")=="_tmp/x");
    for (auto bad:{"","..\\x","a\\..\\..\\x","c:\\x"}) assert(!web::nativePath(bad));
    // The trail byte of 0x81 0x5c is a backslash in ASCII; invalid pairs are not separators either.
    assert(web::nativePath("\xb0\xa1\\b")=="\xea\xb0\x80/b");
    assert(web::nativePath("\xe9")!=web::nativePath("\xe8"));

    assert(!mkdir("/loose",0700) && !mkdir("/loose/AI",0700) && !mkdir("/loose/data",0700));
    auto* f=std::fopen("/loose/AI/AI.lua","wb"); std::fputs("installed",f); std::fclose(f);
    f=std::fopen("/loose/data/\xea\xb0\x80.txt","wb"); std::fputs("korean",f); std::fclose(f);
    CFile file; char data[6];
    assert(file.Open("\xb0\xa1.txt",0,true,true) && file.Read(data,6) && !std::memcmp(data,"korean",6));
    assert(ResourceExists("\xb0\xa1.txt",true));

    assert(get("AI\\AI.lua")=="installed" && _access("AI",0)==0 && _access("AI\\USER_AI",0)==-1);
    assert(get("ai\\ai.LUA")=="installed");
    assert(CreateDirectoryA(".\\AI\\USER_AI",nullptr) && !CreateDirectoryA(".\\AI\\USER_AI",nullptr) && _mkdir("AI")==-1);
    assert(CopyFileA(".\\AI\\AI.lua",".\\AI\\USER_AI\\AI.lua",TRUE) && get("AI/USER_AI/AI.lua")=="installed");
    assert(!CopyFileA(".\\AI\\AI.lua",".\\AI\\USER_AI\\AI.lua",TRUE) && !CopyFileA("none","x",FALSE));
    // Writes never change the installed file.
    put("AI\\AI.lua","changed"); assert(get("AI\\AI.lua")=="changed");
    assert(DeleteFileA("AI\\AI.lua") && get("AI\\AI.lua")=="installed" && !DeleteFileA("AI\\AI.lua"));

    put("\\Chat\\\xb0\xa1.TXT","a"); put("\\Chat\\b.txt","b"); put("\\Chat\\c.log","c"); put("\\Chat\\\xe9.txt","d");
    assert((list("Chat\\*.txt")==std::set<std::string>{"\xb0\xa1.TXT","b.txt","\xe9.txt"}));
    assert(list("Chat\\*.*").size()==4 && list("Chat\\*.png").empty() && list("none\\*").empty());
    assert((list("AI\\*")==std::set<std::string>{"AI.lua","USER_AI"}));
    f=_wfopen(L"Chat\\\uac00.txt",L"w"); assert(f); std::fclose(f); assert(_access("Chat\\\xb0\xa1.txt",0)==0);

    assert(_access(".",0)==0 && !web::openFile("AI","rb") && !web::openFile(".","rb"));
    char drive[4],directory[32],name[32],extension[8];
    _splitpath_s(".\\a.b\\\x81\x5c.c.txt",drive,4,directory,32,name,32,extension,8);
    assert(!drive[0] && !std::strcmp(directory,".\\a.b\\") && !std::strcmp(name,"\x81\x5c.c") && !std::strcmp(extension,".txt"));
    _splitpath_s("plain",drive,4,directory,32,name,32,extension,8);
    assert(!directory[0] && !std::strcmp(name,"plain") && !extension[0]);

    // Emblems are saved beside the data directory and read back through it.
    put("\\_tmpEmblem\\1.ebm","emblem");
    assert(file.Open("..\\_tmpEmblem\\1.ebm",0,true,false) && file.Read(data,6) && !std::memcmp(data,"emblem",6));
    assert(!file.Open("..\\..\\x",0,true,false) && !web::openFile("..\\x","wb"));
    assert(_mkdir("removed")==0 && _access("removed",0)==0);
    assert(_rmdir("removed")==0 && _access("removed",0)==-1 && _rmdir("removed")==-1);
    assert(_rmdir("")==-1 && _rmdir(".")==-1 && _rmdir("..\\saves")==-1);
    std::puts("files PASS");
}
