#undef NDEBUG
#include <atlconv.h>
#include <shlwapi.h>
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
    try { wide("a",932); } catch (const std::invalid_argument&) { rejected=true; }
    assert(rejected);
    std::puts("codepage PASS");
}
