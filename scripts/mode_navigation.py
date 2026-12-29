from hashlib import sha256
from sandbox import ROOT, BUILD


UNIT='UI/Navigation/NavigationLink.cpp'
RANGES={UNIT:[(153,200),(207,211),(254,265),(355,372),(427,466),(516,531)]}
# Bounded versions of these live in platform/mode_navigation.cpp and platform/mode_login.cpp.
PORTABLE={UNIT:(b'DecodeNavigationNumber',b'ItemLinkMessageId',b'ParseNavigationLink',b'FormatNavigationLink',
                b'ItemLinkNumberText',b'HasUnownedItemLink',b'FormatMessageArguments',b'ExpandMessages')}


def main():
    path='upstream/rodecomp/Source/'+UNIT
    data=(ROOT/path).read_bytes()
    if sha256(data).hexdigest()!='25e11c32c24a2e99ec02312c2f4508870226784193cd537ed1a6e4a83634864b':
        raise ValueError('Review native navigation tags and coordinate format')
    lines=data.splitlines(keepends=True)
    lines[356]=b'  if (value<0) return {};\n'+lines[356]
    lines[453]=b'    if (end==std::string::npos) return value;\n'+lines[453]
    chunks=[]
    for first,last in RANGES[UNIT]:
        chunks.append(f'#line {first} "{path}"\n'.encode())
        for line in lines[first-1:last]:
            chunks.append(line.replace(b'NavigationLinkParser* parser = g_navigationLinkParser;',
                                       b'NavigationLinkParser* parser = this;'))
    path='upstream/rodecomp/Source/Contents/Tables/MessageTable.cpp'
    data=(ROOT/path).read_bytes()
    if sha256(data).hexdigest()!='3d0a33251658a8bcea35c85322532ecae7a5604d0211ed9adbf1438639563085':
        raise ValueError('Review native message names and fallback index')
    (BUILD/'modes/Navigation.inc').write_bytes(b''.join(chunks))
    # The test checks the native names without the message table's file dependencies.
    lines=data.splitlines(keepends=True)
    names=[]
    for first,last in [(28,4729),(4984,5001)]:
        names.append(f'#line {first} "{path}"\n'.encode())
        names.extend(lines[first-1:last])
    (BUILD/'modes/MessageNames.inc').write_bytes(b''.join(names))


if __name__=='__main__': main()
