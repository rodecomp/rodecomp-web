#undef NDEBUG
#include "mode_platform.h"
#include "mode_settings.h"
#include "dialog_text.h"
#include <cassert>
#include <emscripten.h>

static LSTATUS put(const char* path,const char* name,DWORD value) {
    HKEY key;
    if (const auto error=RegCreateKeyExA(nullptr,path,0,nullptr,0,KEY_ALL_ACCESS,nullptr,&key,nullptr)) return error;
    const auto result=RegSetValueExA(key,name,0,REG_DWORD,reinterpret_cast<BYTE*>(&value),sizeof(value));
    RegCloseKey(key);
    return result;
}
static int get(const char* path,const char* name) {
    HKEY key;
    if (RegOpenKeyExA(nullptr,path,0,KEY_QUERY_VALUE,&key)) {
        assert(RegCloseKey(key)==6);
        return -1;
    }
    DWORD value=0,size=sizeof(value);
    const auto error=RegQueryValueExA(key,name,nullptr,nullptr,reinterpret_cast<BYTE*>(&value),&size);
    RegCloseKey(key);
    return error ? -1 : static_cast<int>(value);
}

static const std::string longest(99,'\xb0');
extern "C" EMSCRIPTEN_KEEPALIVE void save_settings() {
    assert(get("\\NeoCash","CASH_CATEGORY")==-1);
    assert(put("\\NeoCash","CASH_CATEGORY",7)==ERROR_SUCCESS);
    assert(put("","SHOWTIPSATSTARTUP",0)==ERROR_SUCCESS);
    assert(put("\\BookMark\\Server\\Hero","\xb0\xa1 book: 1",12)==ERROR_SUCCESS);
    assert(put("\\BookMark\\Server\\Hero",longest.c_str(),13)==ERROR_SUCCESS);
    assert(put("\\Navigation","ViewIcon",1)==ERROR_SUCCESS);
    assert(put("\\Software\\Other","value",1)==5);
    // Startup prefixes every path with the client's root key.
    assert(get("Software\\Gravity Soft\\Ragnarok\\NeoCash","CASH_CATEGORY")==7);
    assert(put("Software\\Gravity Soft\\Ragnarok","SOUNDMODE",2)==ERROR_SUCCESS && get("","SOUNDMODE")==2);
    assert(put("Software\\Gravity Soft\\RagnarokOther","value",1)==5);
    assert(put("Software\\Gravity Soft\\Ragnarok\\Other","value",1)==5);
}
extern "C" EMSCRIPTEN_KEEPALIVE void load_settings() {
    assert(get("\\NeoCash","CASH_CATEGORY")==7);
    assert(get("","SHOWTIPSATSTARTUP")==0);
    assert(get("\\Navigation","ViewIcon")==1);
    assert(get("\\BookMark\\Server\\Hero","\xb0\xa1 book: 1")==12);
    assert(get("\\BookMark\\Server\\Hero",longest.c_str())==13);
    assert(get("\\BookMark\\Server\\Other",longest.c_str())==-1);
}

int main() {
    char small[4]="";
    web::copyText(small,"abcdef"); assert(!std::strcmp(small,"abc"));
    web::appendText(small,"z"); assert(!std::strcmp(small,"abc"));
    web::copyText(small,"a"); web::appendText(small,"bcd"); assert(!std::strcmp(small,"abc"));

    TIME_ZONE_INFORMATION zone;
    // The gate runs this under Europe/Paris, whose standard time is UTC+1 all year.
    assert(GetTimeZoneInformation(&zone)==TIME_ZONE_ID_UNKNOWN && zone.Bias==-60);
    assert(_stricmp("Icon.BMP","icon.bmp")==0 && _stricmp("a","B")<0 && _stricmp("ab","a")>0);

    const char record[3]={'a','b','c'};
    web::copyText(small,record); assert(!std::strcmp(small,"abc"));
    char directory[8];
    web::copyDirectory(directory,"fx\\a/b.str"); assert(!std::strcmp(directory,"fx\\a/"));
    web::copyDirectory(directory,"b.str"); assert(!directory[0]);
    web::copyDirectory(directory,"effects\\b.str"); assert(!std::strcmp(directory,"effects"));

    web::formatText(small,"%d",12); assert(!std::strcmp(small,"12"));
    web::formatText(small,"%s-%d","ab",12); assert(!std::strcmp(small,"ab-"));

    char caption[6]; char* cursor=caption; int remaining=sizeof(caption);
    web::appendSegment(cursor,remaining,"abc"); assert(remaining==3 && cursor==caption+3);
    web::appendSegment(cursor,remaining,"defg"); assert(remaining==1 && !std::strcmp(caption,"abcde"));
    web::appendSegment(cursor,remaining,"h"); assert(remaining==1 && cursor==caption+5);

    char copied[4]; char* out=copied; const char* text="abcd";
    assert(strncpy_s(out,4,text,_TRUNCATE)==STRUNCATE && !std::strcmp(copied,"abc"));
    assert(strncpy_s(out,4,text,3)==0 && !std::strcmp(copied,"abc"));
    assert(strncpy_s(out,4,text,4)==ERANGE && !copied[0]);
    assert(strncpy_s(copied,4,text+2,_TRUNCATE)==0 && !std::strcmp(copied,"cd"));
    const auto format=[&](size_t count,const char* pattern,...) {
        va_list arguments; va_start(arguments,pattern);
        const int written=_vsnprintf_s(copied,sizeof(copied),count,pattern,arguments);
        va_end(arguments); return written;
    };
    assert(format(_TRUNCATE,"%d",123)==3 && !std::strcmp(copied,"123"));
    assert(format(_TRUNCATE,"%d",1234)==-1 && !std::strcmp(copied,"123"));
    assert(format(2,"%d",123)==-1 && !std::strcmp(copied,"12"));

    assert(web::nameWidth("")==0 && web::nameWidth("abc")==3);
    assert(web::nameWidth("\xb0\xa1" "b")==3);
    assert(web::nameWidth("a\xb0")==1 && web::nameWidth("\xb0 a")==1);

    assert(web::bookColor("%00fFaA\n") && !web::bookColor("%00fFa") && !web::bookColor("%00fFag") && !web::bookColor("text..."));
}
