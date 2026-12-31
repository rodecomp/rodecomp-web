#include "Client/Replay/Replay.h"
#include "mode_multibyte.h"
#include <cassert>
#include <cstdio>
#include <sys/stat.h>
#include <unistd.h>
UINT g_textCodePage=949;
int main() {
    ReplayFileList list;
    assert(list.Refresh() && list.files.empty());
    assert(mkdir("/Replay",0700)==0);
    assert(mkdir("/Replay/folder.rrf",0700)==0);
    for (auto path:{"/Replay/a","/Replay/not.rrf.tmp","/Replay/abcdefghijklmno0032.rrf"}) {
        auto* file=std::fopen(path,"wb"); assert(file); std::fclose(file);
    }
    assert(list.Refresh() && list.files.size()==1 && list.files[0].index==32);
    assert(unlink("/Replay/abcdefghijklmno0032.rrf")==0);
    assert(list.Refresh() && list.files.empty() && list.selected==-1);
    const unsigned char pair[]={0x81,'A','A',0};
    const unsigned char needle[]={'A',0};
    assert(_mbsstr(pair,needle)==pair+2);
    char text[]="\xc3\xa9_";
    assert(CharNextExA(65001,text,0)==text+2);
    assert(CharPrevExA(65001,text,text+2,0)==text);
    assert(CharPrevExA(65001,text,text+3,0)==text+2);
    const char korean[]="\x81\x41" "x";
    assert(CharPrevExA(949,korean,korean+2,0)==korean);
    assert(CharPrevExA(949,korean,korean,0)==korean);
    assert(CharNextExA(949,korean,0)==korean+2);
}
