from hashlib import sha256
from sandbox import ROOT, BUILD


UNIT='UI/Navigation/NavigationLink.cpp'
RANGES={UNIT:[(137,211),(290,301),(391,408),(463,502),(552,567)]}
# Bounded versions of these live in platform/mode_navigation.cpp and platform/mode_login.cpp.
PORTABLE={UNIT:(b'DecodeNavigationNumber',b'GetLinkedItemId',b'ParseNavigationLink',b'FormatNavigationLink',
                b'ItemLinkNumberText',b'HasUnownedItemLink',b'FormatMessageArguments',b'ExpandMessages')}


def main():
    path='upstream/rodecomp/Source/'+UNIT
    data=(ROOT/path).read_bytes()
    if sha256(data).hexdigest()!='ffaa81fcef3e28eed50e04eb26b03d3475e031f45d5b770fef790d9e24cf19ab':
        raise ValueError('Review native navigation tags and coordinate format')
    lines=data.splitlines(keepends=True)
    lines[392]=b'  if (value<0) return {};\n'+lines[392]
    lines[489]=b'    if (end==std::string::npos) return value;\n'+lines[489]
    chunks=[]
    for first,last in RANGES[UNIT]:
        chunks.append(f'#line {first} "{path}"\n'.encode())
        for line in lines[first-1:last]:
            chunks.append(line.replace(b'CTagMgr* parser = g_navigationLinkParser;',
                                       b'CTagMgr* parser = this;'))
    path='upstream/rodecomp/Source/Contents/Tables/MessageTable.cpp'
    data=(ROOT/path).read_bytes()
    if sha256(data).hexdigest()!='222b670f986a78e8ed8d08218316ab5c46416296430062c5e611d0e570a9a81f':
        raise ValueError('Review native message names and fallback index')
    (BUILD/'modes/Navigation.inc').write_bytes(b''.join(chunks))
    # The test checks the native names without the message table's file dependencies.
    lines=data.splitlines(keepends=True)
    names=[]
    for first,last in [(27,4728),(4978,4995)]:
        names.append(f'#line {first} "{path}"\n'.encode())
        names.extend(lines[first-1:last])
    (BUILD/'modes/MessageNames.inc').write_bytes(b''.join(names))


if __name__=='__main__': main()
