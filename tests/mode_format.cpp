#include "mode_platform.h"
#include "Utility/Text/FormatString.h"
#include <cassert>
#include "../platform/mode_countdown.h"
static_assert(otpRemaining(42,42)==60);
static_assert(otpRemaining(999,0)==59);
static_assert(otpRemaining(60000,0)==0);
static_assert(otpRemaining(90000,0)==0);
static_assert(otpRemaining(499,UINT32_MAX-500)==59);
#include "../platform/mode_label.h"
#include "../platform/mode_markup.h"
#include "../platform/mode_wrap.h"
static_assert(web::colorToken("^aB011F"));
static_assert(!web::colorToken("^01234"));
static_assert(!web::colorToken("^00ZZ00"));
static_assert(!web::colorToken("^12345\xff"));
static_assert(web::charsetMarker("a|81b")==1);
static_assert(web::charsetMarker("a|8")==3);
#include <cstring>
int main() {
    assert(IntToString(-42,0)=="-42" && IntToString(1234,2)=="34" && IntToString(7,3)=="007");
    assert(IntToSignedString(1234567,true,true)=="+1,234,567" && IntToSignedString(-123456,true,true)=="-123,456");
    assert(IntToSignedString(999,true,false)=="999" && IntToSignedString(-1000,true,false)=="-1,000");
    assert(IntToSignedString(0,true,true)=="0" && IntToSignedString(1000,false,true)=="1000");
    assert(IntToSignedString(-2147483647-1,true,false)=="-2,147,483,648");
    auto wrap=[](std::string_view text,int width) {
        std::vector<std::string> lines;
        web::wrapLines(text,lines,width,true,true,false,
            [](std::string_view s){return static_cast<unsigned char>(s.front())>=128 ? 2 : 1;},
            [](int id){return std::to_string(id);});
        return lines;
    };
    using Rows=std::vector<std::string>;
    assert(wrap("ab cd",3)==Rows({"ab ","cd"}));
    assert(wrap("a[bc]",4)==Rows({"a","[bc]"}));
    assert(wrap("x\r\ny",4)==Rows({"x","y"}));
    assert(wrap("^ff0000ab",1)==Rows({"^ff0000a","b"}));
    assert(wrap("\xb0\xa1[",0)==Rows({"\xb0\xa1","["}));
    assert(wrap("a^nItemID^123b",20)==Rows({"a","123","b"}));
    assert(wrap("^nItemID^999999999999",30)==Rows({"^nItemID^999999999999"}));
    auto measure=[](const char* value){return int(std::strlen(value));};
    std::string korean="\xb0\xa1\xb0\xa2" "abcdef";
    std::string french="\xc3\xa9" "clair";
    assert(fitLabel(korean,6,949,measure)=="\xb0\xa1...");
    assert(fitLabel(french,5,65001,measure)=="\xc3\xa9...");
    assert(fitLabel(french,2,65001,measure).empty());
    char countdown[12];
    formatCountdown(countdown,"%d sec %%",12345);
    assert(!std::strcmp(countdown,"12345 sec %"));
    for (auto invalid:{"%s","%n","%d%u","%"}) {
        try { formatCountdown(countdown,invalid,3); assert(false); }
        catch (const std::invalid_argument&) {}
    }
    try { formatCountdown(countdown,"%u sec %%",123456); assert(false); }
    catch (const std::length_error&) {}
    char text[6]={'x','x','x','x','x','!'};
    assert(StringFormat(text,5,4,"%04d",37)==4 && !std::strcmp(text,"0037"));
    assert(StringFormat(text,5,2,"%s","abc")==-1 && !std::strcmp(text,"ab"));
    assert(StringFormat(text,5,size_t(-1),"%s","abcdef")==-1 && !std::strcmp(text,"abcd"));
    assert(StringFormat(text,5,7,"%s","abcdef")==-1 && !text[0]);
    assert(text[5]=='!');
    assert(StringFormat(nullptr,0,0,"%s","abc")==-1);
    const auto owned=FormatOwnedString("%s:%d","world",7);
    assert(!std::strcmp(FormatString("%s","next"),"next") && owned=="world:7");
    assert(FormatOwnedString("%05000d",0).size()==4095);
}
