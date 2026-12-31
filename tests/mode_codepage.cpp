#undef NDEBUG
#include <atlconv.h>
#include <shlwapi.h>
#include "../platform/mode_multibyte.h"
#include <cassert>
#include <cstdio>

UINT g_textCodePage=949;

static std::wstring wide(const char* text,UINT page) { return std::wstring(ATL::CA2WEX<128>(text,page)); }
static std::string narrow(const wchar_t* text,UINT page) { return std::string(ATL::CW2AEX<128>(text,page)); }

int main() {
    assert(wide("\xb0\xa1" "b",949)==L"\uac00b" && wide("\xb0\xa1",CP_THREAD_ACP)==L"\uac00");
    assert(narrow(L"\uac00b",949)=="\xb0\xa1" "b" && narrow(L"\uac00",CP_ACP)=="\xb0\xa1");
    assert(wide("\xea\xb0\x80",CP_UTF8)==L"\uac00" && narrow(L"\uac00",CP_UTF8)=="\xea\xb0\x80");
    assert(wide("\xf0\x9f\x98\x80",CP_UTF8)==L"\U0001f600" && narrow(L"\U0001f600",CP_UTF8)=="\xf0\x9f\x98\x80");
    assert(wide("\x80\xe9",1252)==L"\u20ac\u00e9" && narrow(L"\u20ac\u00e9",1252)=="\x80\xe9");
    // Unrepresentable and malformed characters never consume their neighbours.
    assert(narrow(L"a\U0001f600b",949)=="a?b" && narrow(L"a\uac00b",1252)=="a?b");
    assert(wide("\xb0",949)==L"\ufffd" && wide("\xc3(",CP_UTF8)==L"\ufffd(" && wide("",949).empty());

    wchar_t out[3];
    assert(MultiByteToWideChar(949,0,"\xb0\xa1" "b",-1,nullptr,0)==3);
    assert(MultiByteToWideChar(949,0,"\xb0\xa1" "b",-1,out,3)==3 && out[2]==0);
    out[0]=out[1]=0; out[2]=L'x';
    assert(MultiByteToWideChar(949,0,"\xb0\xa1" "b",-1,out,2)==0 && out[0]==L'\uac00' && out[1]==L'b' && out[2]==L'x');
    assert(MultiByteToWideChar(949,0,"\xb0\xa1" "b",2,out,3)==1 && MultiByteToWideChar(949,0,"",0,out,3)==0);
    assert(MultiByteToWideChar(CP_UTF8,MB_ERR_INVALID_CHARS,"\xc3(",-1,out,3)==0);
    assert(MultiByteToWideChar(CP_UTF8,MB_ERR_INVALID_CHARS,"\xef\xbf\xbd",-1,out,3)==2 && out[0]==L'\ufffd');
    const wchar_t* label=L"Prontera \uac00";
    assert(StrStrIW(label,L"TERA")==label+4 && StrStrIW(label,L"\uac00")==label+9);
    assert(!StrStrIW(label,L"Geffen") && !StrStrIW(label,L""));
    bool rejected=false;
    try { wide("a",437); } catch (const std::invalid_argument&) { rejected=true; }
    assert(rejected);
    // The pages of the other services, there and back.
    const struct { UINT page; const char* bytes; const wchar_t* text; } services[]={
        {932,"\x83\x89" "a\xb1",L"\u30e9a\uff71"},{936,"\xc4\xe3" "a",L"\u4f60a"},{950,"\xa7\x41" "a",L"\u4f60a"},{874,"\xa1",L"\u0e01"},
        {1250,"\xb3",L"\u0142"},{1251,"\xcf",L"\u041f"},{1254,"\xfe",L"\u015f"},{1256,"\xc7",L"\u0627"},{1258,"\xf5",L"\u01a1"}};
    for (const auto& [page,bytes,text]:services) assert(wide(bytes,page)==text && narrow(text,page)==bytes);
    assert(wide("\x81",932)==L"\ufffd" && narrow(L"a\uac00",1251)=="a?");
    assert(web::encodeText(1252,"caf\xc3\xa9")=="caf\xe9" && !web::encodeText(1252,"\xea\xb0\x80") && web::encodeText(949,"\xea\xb0\x80")=="\xb0\xa1");
    // Western services leave the page to the system.
    g_textCodePage=0;
    assert(wide("\xe9",CP_ACP)==L"\u00e9" && !web::leadByte(g_textCodePage,0xb0));
    std::puts("codepage PASS");
}
