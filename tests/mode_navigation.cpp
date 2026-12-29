#include "UI/Navigation/NavigationLink.h"
#include "Contents/Tables/MessageTable.h"
#include <cassert>
#include <climits>
#include <cstring>
#include "MessageNames.inc"
#include "../platform/mode_messages.h"

int main() {
    assert(FindMessageId("MSI_SERVER_CONNECTION_FAILED")==1);
    assert(FindMessageId("MSI_RENEW_QUEST_INACTIVE")==4697);
    assert(FindMessageId("MSI_UNKNOWN_TEST_ENTRY")==4698);
    assert(FindMessageId(nullptr)==4698);
    const auto lookup=[](int id){return id==42 ? "answer" : "missing";};
    assert(web::formatMessage("%s %03d %.1f","MsgStr(42),7,1.25",lookup)=="answer 007 1.2");
    assert(web::formatMessage("%s:%d","%n,2",lookup)=="%n:2");
    assert(web::formatMessage("%n","3",lookup)=="%n");
    assert(web::formatMessage("bad %","3",lookup)=="bad %");
    try {web::formatMessage("%999999s","x",lookup);assert(false);}
    catch (const std::length_error&) {}
    try {web::formatMessage("%s",std::string(164,'x'),lookup);assert(false);}
    catch (const std::length_error&) {}
    for (int cycle=0;cycle<2;++cycle) {
        assert(CreateNavigationLinkParser());
        auto* p=GetNavigationLinkParser();
        assert(p && !CreateNavigationLinkParser());
        assert(p->DisplayNavigationLink("x<NAVIL>map0a1Z</NAVIL>y")=="x<map 10,123>y");
        assert(p->ExtractNavigationLink("x<NAVIL>map0a1Z</NAVIL>y")=="<NAVIL>map0a1Z</NAVIL>");
        assert(p->DisplayNavigationLink("<NAVIL>mapZZZZ</NAVIL>")=="<map>");
        for (std::string bad:{"</NAVIL>","<NAVIL>0</NAVIL>","<NAVIL>unfinished","<NAVIL>map0a!Z</NAVIL>"})
            assert(p->DisplayNavigationLink(bad)==bad);
        assert(p->RemoveLineBreakTag("a<NR>b")==std::make_pair(true,std::string("ab")));
        assert(p->ItemLinkMessageId("00000T1Z!rest")==123);
        assert(p->ItemLinkMessageId("00000TZZZZZZZZ!rest")==-1);
        assert(p->ItemLinkMessageId("00000T")==-1);
        const auto allowed=[p](std::string_view payload){return p->ItemLinkMessageId(std::string(payload))==123;};
        assert(web::validItemLinks("no links",allowed));
        assert(web::validItemLinks("<ITEML>00000T1Z!rest</ITEML> ok",allowed));
        assert(!web::validItemLinks("<ITEML>00000T1Z!rest</ITEML><ITEML>00000T1Y!rest</ITEML>",allowed));
        assert(!web::validItemLinks("<ITEML>00000T1Z!rest",allowed));
        assert(!web::validItemLinks("<ITEML><ITEML>00000T1Z!rest</ITEML></ITEML>",allowed));
        for(int n:{0,61,62,3843,INT_MAX}) assert(p->DecodeNavigationNumber(p->EncodeNavigationNumber(n))==n);
        DestroyNavigationLinkParser();
        assert(!GetNavigationLinkParser());
    }
}
