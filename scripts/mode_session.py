"""Preserve native session lifecycle; the worker has no installed exe path to register."""
from hashlib import sha256
from sandbox import ROOT, BUILD


SOURCES={
    'Contents/Skills/SkillActionInfo.cpp':('05d96893fdf39b171828dc70b905340f59ec93bd5b41ae8209862994b15a1d2a',[(29,37)]),
    'Contents/Actors/Resources/BodyResources.cpp':('e38d64f13d8250f5ad18b984ef0a2bda04a6d97113fec3e73d97d17f13e100f5',[(10,22),(32,95),(123,128)]),
    'Contents/Actors/Resources/RobeResources.cpp':('a4b06490f46ed7e29a32582596c0f53ad7d0205d1f339186dbb9ddf55a72e2ad',[(24,84)]),
    'Contents/Configuration/ScriptOptions.cpp':('fc3cbd7fc2a9b498cecf4ce3b7aecbc8fa79496f2fafc6cd65fa6555d572b52b',[(7,11)]),
    'Contents/Messenger/ClientMessenger.cpp':('a8e02d6235ac126070cd39ce175e0689e2b328e3f56f52c845eb3f8d86c1054d',
        [(2775,2785),(3338,3340),(3350,3364),(3374,3376),(3401,3409)]),
    'Contents/Navigation/NpcLocationRadius.cpp':('1730dcddc370a039a432a70e6acaa98e3a4a024bef5e9b082a312c7b82e0c51d',[(28,439)]),
    'Contents/Pet/PetStrings.cpp':('daf65f00fe6e7e7c63a72b78bfcd7a4e6eb1493c9e4ee99dd2f76245251de131',[(29,58)]),
    'Contents/Sprites/RobeTopLayer.cpp':('66dc1e0238bb5b02d81e0f322b43f6d0f584e36350a699286ceaa03480efbd85',[(6,14)]),
    'Contents/Sprites/SpriteFrameSynchronization.cpp':('deef3517279af9522524035c995593b78bab34bddee0f81fde16cefc33975015',[(6,26)]),
    'Contents/Sprites/SpriteJob.cpp':('0174bcdcccade9e38504895ce5564117b228d89491b50d1596c3a494d49e377d',[(6,205)]),
}


def main():
    path='upstream/rodecomp/Source/Client/Session/Session.cpp'
    data=(ROOT/path).read_bytes()
    if sha256(data).hexdigest()!='0588875a3a472b1d60b3e8884fe9bf5a3f02ab0a80cbc3f1b44e94b1e9517759':
        raise ValueError('Review session initialization and desktop registration')
    lines=data.splitlines(keepends=True)
    # libc++ supplies lower_bound, sort and the tree destructors. The worker neither registers an
    # installed executable nor manages an external Windows setup dialog.
    for first,last in [(78,92),(4009,4028),(4384,4407),(7507,7536),(7540,7564),(7618,7623)]:
        lines[first-1:last]=[b'\n']*(last-first+1)
    lines[4292:4296]=[b'  this->lowMemory = emscripten_get_heap_max() < 0x9B72EC0;\n',b'\n',b'\n',b'\n']
    lines[5258:5265]=[b'  ensureSessionDirectory();\n']+[b'\n']*6
    lines[583]=b'  return resourceName(this->m_bodyJobNames,job);\n'
    # The smallest native icon destination is 128 bytes including NUL.
    lines[303]=('  if (!resource) { output[0]=0; return; }\n'
                '  const int size=std::snprintf(output,128,"유저인터페이스\\\\item\\\\%s.bmp",resource);\n'
                '  if (size<0 || size>=128) throw std::length_error("Invalid icon path");\n').encode()
    # No embedded font is ever loaded, so none has to be freed.
    lines[41]=b'\n'
    lines[5159]=b'\n'
    # A canvas is always 32-bit.
    lines[517:524]=[b'  g_configuredBitsPerPixel = 32;\n']+[b'\n']*6
    # Skill identifiers come from packets, so they must not index past the tables.
    for number,old,new in ((354,b'useLevels[key]',b'useLevels.at(key)'),
                           (358,b'guildSkillUseLevels[key - 10000u]',b'guildSkillUseLevels.at(key - 10000u)'),
                           (1581,b'm_homunSkillLevels[skillId]',b'm_homunSkillLevels.at(skillId)')):
        if old not in lines[number-1]: raise ValueError(f'Unexpected skill lookup at line {number}')
        lines[number-1]=lines[number-1].replace(old,new)
    output=b''.join(lines).replace(b'#include <mbstring.h>',b'#include "mode_multibyte.h"')
    chunks=[f'#line 1 "{path}"\n'.encode(),output,b'\n#include "Resource/Sprites/ActionResource.h"\n']
    for unit,(pin,ranges) in SOURCES.items():
        source='upstream/rodecomp/Source/'+unit
        data=(ROOT/source).read_bytes()
        if sha256(data).hexdigest()!=pin:
            raise ValueError(f'Review native session accessors: {source}')
        lines=data.splitlines(keepends=True)
        if unit.endswith('/RobeResources.cpp'):
            # Missing Lua entries take the native empty-robe branch, not string(nullptr).
            lines[80]=b'    return name ? name : "";\n'
            lines[82]=b'  return {};\n'
        elif unit.endswith('/PetStrings.cpp'):
            lines[31]=b'    if (!name || std::strlen(name)>=260) throw std::length_error("Invalid pet path");\n    std::strcpy(buffer,name);\n'
        for first,last in ranges:
            chunks.append(f'\n#line {first} "{source}"\n'.encode())
            for line in lines[first-1:last]:
                if not line.isascii():
                    # Native resource keys contain CP949 bytes, not UTF-8 literals.
                    line=b''.join(bytes([b]) if b<128 else b'\\%03o'%b for b in line.decode().encode('cp949'))
                chunks.append(line)
    (BUILD/'modes/Session.inc').write_bytes(b''.join(chunks))


if __name__=='__main__': main()
