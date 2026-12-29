"""Pin internal libc++ storage; wire records and all other assertions stay intact."""
from hashlib import sha256
from sandbox import ROOT, BUILD

HEADERS = {
    'Contents/Achievement/AchievementMgr.h': ('2418fcecc5f33998766d9be117357c0c6be4331d23cf14ab3c51ba28774fb18c', {
        'sizeof(AchievementInfo)': (128,80),
        'sizeof(CAchievementMgr)': (28,36),
    }),
    'Contents/Items/BarterMarketItemMgr.h': ('a2eca9279079ff82231e1048a5eb7bdd5f19dd13e4f7123db549217627e100ec', {
        'sizeof(BarterMarketItem)': (72,60),
        'sizeof(CBarterMarketItemMgr)': (32,44),
        'sizeof(BarterMarketEntry)': (76,64),
    }),
    'Contents/Party/PartyBookingMgr.h': ('141a4c4ee55f424328abbfc7642f627f5656f517de7e9c5804fc303f045236c6', {
        'sizeof(PartyBookingMapInfo)': (28,16),
        'sizeof(PartyBookingEntry)': (148,76),
        'offsetof(PartyBookingMgr, m_entries)': (28,32),
        'offsetof(PartyBookingMgr, m_pending)': (36,44),
        'offsetof(PartyBookingMgr, m_lastPage)': (44,56),
        'offsetof(PartyBookingMgr, m_filterJob)': (64,76),
    }),
    'Client/Session/Session.h': ('20c9e76ccf6610bec93750c5b5e12beffb408473fe29acbd3b501193a2290e6f', {
        # ITEM_INFO owns two strings; the fixed prefix and item offset stay native.
        'sizeof(SearchStoreResult)': (344,320),
        'sizeof(PendingActorNames)': (8,12),
    }),
}


def generate():
    generate_text(BUILD/'modes')
    # These UI callers only use font-name lookup. Keep GDI+ construction
    # unavailable rather than emulating COM or declaring a fake native cache.
    font=ROOT/'upstream/rodecomp/Source/Render/Text/FontCache.h'
    data=font.read_bytes()
    if sha256(data).hexdigest()!='a85053abedbf09bc5e7dcb3a26e629e05edf71b840f3532d0db8f051ef9f260c':
        raise ValueError('Review FontCache declaration')
    method,=[line for line in data.splitlines() if line.startswith(b'int FallbackFontIndex(')]
    (BUILD/'modes/Render/Text/FontCache.h').write_bytes(b'#pragma once\n#include <string>\n'+method+b'\n')
    generate_session()


def generate_text(root):
    name='Render/Text/TextContext.h'
    data=(ROOT/'upstream/rodecomp/Source'/name).read_bytes()
    if sha256(data).hexdigest()!='b3e87de2aaf9f9be8b5f10b8a85d9354755200884dbee4df16d7af585e35ad44':
        raise ValueError('Review TextContext worker color storage')
    target=root/name
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_bytes(data.replace(b'int padding_0018;',b'COLORREF m_color;')
                       .replace(b'HGDIOBJ m_previous;',b'COLORREF m_background;')
                       .replace(b'unsigned char padding_001C;',b'bool m_opaque;'))


def generate_session():
    for name,(expected,checks) in HEADERS.items():
        data=(ROOT/'upstream/rodecomp/Source'/name).read_bytes()
        if sha256(data).hexdigest()!=expected: raise ValueError(f'Review internal STL ownership: {name}')
        for expr,(desktop,worker) in checks.items():
            original=f'static_assert({expr} == 0x{desktop:X});'.encode()
            if data.count(original)!=1: raise ValueError(f'{name}: expected one {expr}')
            data=data.replace(original,f'static_assert({expr} == {worker});'.encode())
        target=BUILD/'modes'/name
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(data)


if __name__=='__main__': generate()
