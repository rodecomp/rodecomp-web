"""Preserve native session lifecycle; the worker has no installed exe path to register."""
from hashlib import sha256
from sandbox import ROOT, BUILD


SOURCES={
    'Contents/Skills/SkillActionInfo.cpp':('1710f45b50adc846eed044b6886cebcd580271252271a84659ede053efb66813',[(18,26)]),
    'Contents/Actors/Resources/BodyResources.cpp':('053f39107f7af4ac28827ab717b5d9383eba933fac37fb9ff090811893fc8ef1',[(26,120)]),
    'Contents/Actors/Resources/RobeResources.cpp':('69aa1249cd10e7f6951f5b53306143434f75beca4be6cf5ee20ccbaed42f86de',[(26,79)]),
    'Contents/Configuration/ScriptOptions.cpp':('4cc1e6930e5ef30b3c6facad886ade415308c79271ee017a5e0e1f2ff4835c29',[(8,12)]),
    'Contents/Messenger/ClientMessenger.cpp':('cd480dafcdff71d91da4d482626597e0bc5f5c42382458af14c43dac5f722d6c',
        [(3961,3971),(4506,4508),(4518,4532),(4542,4544),(4572,4580)]),
    'Contents/Navigation/NpcLocationRadius.cpp':('15f0faf1d6b9428dd6a11f50d9f63d19415a217b66739b64eac05fb011ad6bc9',[(28,439)]),
    'Contents/Pet/PetStrings.cpp':('c1886aa6e54ced23b6c3981938e302cdf958addb1e0a6c3ba01f72b64660a0c6',[(31,60)]),
    'Contents/Sprites/RobeTopLayer.cpp':('66dc1e0238bb5b02d81e0f322b43f6d0f584e36350a699286ceaa03480efbd85',[(6,14)]),
    'Contents/Sprites/SpriteFrameSynchronization.cpp':('89fef8d056175aaf92408d5a62a40ce1e4efbb18d713d8251d2cb87c77fe957c',[(9,29)]),
    'Contents/Sprites/SpriteJob.cpp':('f8aa508925cd6cb2f7504ddec548fe4f25f1fb08bf931f38c3782634a68ad694',[(7,181)]),
}


def main():
    path='upstream/rodecomp/Source/Client/Session/Session.cpp'
    data=(ROOT/path).read_bytes()
    if sha256(data).hexdigest()!='dddeae3414dd0ff9634c5cfbd6bf614c976856fea77a6402cc4675f14560ba60':
        raise ValueError('Review session initialization and desktop registration')
    lines=data.splitlines(keepends=True)
    # libc++ supplies lower_bound/sort. The worker neither registers an
    # installed executable nor manages an external Windows setup dialog.
    for first,last in [(3138,3152),(3508,3528),(6511,6535),(6539,6563),(6593,6598)]:
        lines[first-1:last]=[b'\n']*(last-first+1)
    lines[3416:3420]=[b'  this->lowMemory = emscripten_get_heap_max() < 0x9B72EC0;\n',b'\n',b'\n',b'\n']
    lines[4268:4275]=[b'  ensureSessionDirectory();\n']+[b'\n']*6
    output=b''.join(lines).replace(b'#include <mbstring.h>',b'#include "mode_multibyte.h"')
    chunks=[f'#line 1 "{path}"\n'.encode(),output,b'\n#include "Resource/Sprites/ActionResource.h"\n']
    for unit,(pin,ranges) in SOURCES.items():
        source='upstream/rodecomp/Source/'+unit
        data=(ROOT/source).read_bytes()
        if sha256(data).hexdigest()!=pin:
            raise ValueError(f'Review native session accessors: {source}')
        lines=data.splitlines(keepends=True)
        if unit.endswith('/BodyResources.cpp'):
            lines[32]=b'  return resourceName(this->m_bodyJobNames,job);\n'
        elif unit.endswith('/RobeResources.cpp'):
            # Missing Lua entries take the native empty-robe branch, not string(nullptr).
            lines[75]=b'    return name ? name : "";\n'
            lines[77]=b'  return {};\n'
        elif unit.endswith('/PetStrings.cpp'):
            lines[33]=b'    if (!name || std::strlen(name)>=260) throw std::length_error("Invalid pet path");\n    std::strcpy(buffer,name);\n'
        for first,last in ranges:
            chunks.append(f'\n#line {first} "{source}"\n'.encode())
            for line in lines[first-1:last]:
                if not line.isascii():
                    # Native resource keys contain CP949 bytes, not UTF-8 literals.
                    line=b''.join(bytes([b]) if b<128 else b'\\%03o'%b for b in line.decode().encode('cp949'))
                chunks.append(line)
    (BUILD/'modes/Session.inc').write_bytes(b''.join(chunks))
    source='upstream/rodecomp/Source/Contents/Items/ItemDescription.cpp'
    data=(ROOT/source).read_bytes()
    if sha256(data).hexdigest()!='bd69e9d51e3b516713127fef2a6449c063054205d7341a9b7e96d393a21ef56d':
        raise ValueError(f'Review native icon paths: {source}')
    lines=data.splitlines(keepends=True)
    # The smallest native icon destination is 128 bytes including NUL.
    lines[73]=('  if (!resource) { output[0]=0; return; }\n'
               '  const int size=std::snprintf(output,128,"유저인터페이스\\\\item\\\\%s.bmp",resource);\n'
               '  if (size<0 || size>=128) throw std::length_error("Invalid icon path");\n').encode()
    (BUILD/'modes/ItemDescription.cpp').write_bytes(f'#line 1 "{source}"\n'.encode()+b''.join(lines))


if __name__=='__main__': main()
