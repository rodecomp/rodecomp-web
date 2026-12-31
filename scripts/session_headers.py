"""Pin internal libc++ storage; wire records and all other assertions stay intact."""
from hashlib import sha256
import re
from sandbox import ROOT, BUILD

HEADERS = {
    'Contents/Achievement/AchievementMgr.h': ('2418fcecc5f33998766d9be117357c0c6be4331d23cf14ab3c51ba28774fb18c', {
        'sizeof(AchievementInfo)': (128,80),
        'sizeof(CAchievementMgr)': (28,36),
    }),
    'Contents/Items/BarterMarketItemMgr.h': ('b80c7b4a2dfa5488076e5e82a406a1c507c76144449c443c54cedc0cf6104904', {
        'sizeof(BarterMarketItem)': (72,60),
        'sizeof(CBarterMarketItemMgr)': (32,44),
        'sizeof(BarterMarketEntry)': (76,64),
    }),
    'Contents/Party/PartyBookingMgr.h': ('48adf00ff9166ada3246278c6ec57676477097629f8ead400ef59d4be4dc5869', {
        'sizeof(SeekPartyMapEntry)': (28,16),
        'sizeof(PartyBookingEntry)': (148,76),
        'offsetof(PartyBookingMgr, m_entries)': (28,32),
        'offsetof(PartyBookingMgr, m_pending)': (36,44),
        'offsetof(PartyBookingMgr, m_lastPage)': (44,56),
        'offsetof(PartyBookingMgr, m_filterJob)': (64,76),
    }),
    'Client/Session/Session.h': ('571c4516be62295eecb1b05edcbbdae3f8a82747230b23db8ec2794fa382509a', {
        # ITEM_INFO owns two strings; the fixed prefix and item offset stay native.
        'sizeof(SearchStoreResult)': (344,320),
        'sizeof(PendingActorNames)': (8,12),
    }),
}


# Out-of-line copies of MSVC library templates. The generic versions do the same work. The game's own list boxes stay.
LIBRARY_COPY=re.compile(rb'^template <>(?:\n| )(?:template <>(?:\n| ))?(?:// [^\n]*\n)*(?![^{};(]*\bCUI\w+<[^(>]*>::)[^{};]*\b(?:std|_Mybase)::[^{};]*\{\n.*?^\}\n',re.M|re.S)
# These headers hold such copies.
LIBRARY_HEADERS=('Contents/Items/ChangeMaterialMgr.h','Contents/Items/ItemInfoMgr.h','Resource/Models/ModelResource.h',
                 'UI/Buttons/UIRadioButton.h','UI/SelectPackageItemBox/SelectPackageItemBox.h')

# Embedded browser, Direct3D and embedded font declarations, which no unit here uses.
DESKTOP_HEADERS=(b'Client/Browser/WebBrowser.h',b'Render/DX7/SurfaceDX7.h',b'Render/Text/EmbedFont.h')


def native_includes(unit):
    """The game's own headers that the native build includes before a unit, from upstream's list for it."""
    text=(ROOT/'upstream/rodecomp/Source/Linkage/Source'/(unit+'.h')).read_bytes()
    names=dict.fromkeys(re.findall(rb'^#include ("(?!Linkage/)[^"]+"|<(?:lua|lauxlib|lualib)\.h>)',text,re.M))
    # The Lua headers declare C functions without saying so.
    return b''.join((b'extern "C" {\n#include '+name+b'\n}\n' if name[:1]==b'<' else b'#include '+name+b'\n')
                    for name in names if name[1:-1] not in DESKTOP_HEADERS)


def generate():
    generate_text(BUILD/'modes')
    # These UI callers only use font-name lookup. Keep GDI+ construction
    # unavailable rather than emulating COM or declaring a fake native cache.
    font=ROOT/'upstream/rodecomp/Source/Render/Text/FontCache.h'
    data=font.read_bytes()
    if sha256(data).hexdigest()!='cc8435767ec93a7c9992b181b62644f0cd72a37074b030c0298be0716db814af':
        raise ValueError('Review FontCache declaration')
    method,=[line for line in data.splitlines() if line.startswith(b'int FallbackFontIndex(')]
    (BUILD/'modes/Render/Text/FontCache.h').write_bytes(b'#pragma once\n#include <string>\n'+method+b'\n')
    for name in LIBRARY_HEADERS:
        data=(ROOT/'upstream/rodecomp/Source'/name).read_bytes()
        data,copies=LIBRARY_COPY.subn(lambda match:b'\n'*match[0].count(b'\n'),data)
        if not copies: raise ValueError(f'{name}: no library copies left')
        target=BUILD/'modes'/name
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(data)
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
