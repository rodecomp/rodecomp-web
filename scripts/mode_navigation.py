from hashlib import sha256
from sandbox import ROOT, BUILD


UNIT='UI/Navigation/NavigationLink.cpp'
RANGES={UNIT:[(168,242),(321,332),(422,439),(494,533),(583,598)]}
# Bounded versions of these live in platform/mode_navigation.cpp and platform/mode_login.cpp.
PORTABLE={UNIT:(b'DecodeNavigationNumber',b'ItemLinkMessageId',b'ParseNavigationLink',b'FormatNavigationLink',
                b'ItemLinkNumberText',b'HasUnownedItemLink',b'FormatMessageArguments',b'ExpandMessages')}


def main():
    path='upstream/rodecomp/Source/'+UNIT
    data=(ROOT/path).read_bytes()
    if sha256(data).hexdigest()!='c1b66900f430502c0dc0c4df023a3e97148604094a36b575ec22b9e8b1ea6b95':
        raise ValueError('Review native navigation tags and coordinate format')
    lines=data.splitlines(keepends=True)
    lines[423]=b'  if (value<0) return {};\n'+lines[423]
    lines[520]=b'    if (end==std::string::npos) return value;\n'+lines[520]
    chunks=[]
    for first,last in RANGES[UNIT]:
        chunks.append(f'#line {first} "{path}"\n'.encode())
        for line in lines[first-1:last]:
            chunks.append(line.replace(b'CTagMgr* parser = g_navigationLinkParser;',
                                       b'CTagMgr* parser = this;'))
    path='upstream/rodecomp/Source/Contents/Tables/MessageTable.cpp'
    data=(ROOT/path).read_bytes()
    if sha256(data).hexdigest()!='f3ea6bdc8bd1d8b4dfe02dc8ab3deff4072fe0b3a2e65e3488ea8a97cd02dc69':
        raise ValueError('Review native message names and fallback index')
    (BUILD/'modes/Navigation.inc').write_bytes(b''.join(chunks))
    # The test checks the native names without the message table's file dependencies.
    lines=data.splitlines(keepends=True)
    names=[]
    for first,last in [(32,4733),(4983,5000)]:
        names.append(f'#line {first} "{path}"\n'.encode())
        names.extend(lines[first-1:last])
    (BUILD/'modes/MessageNames.inc').write_bytes(b''.join(names))


if __name__=='__main__': main()
