"""Preserve native session lifecycle; the worker has no installed exe path to register."""
from hashlib import sha256
from sandbox import ROOT, BUILD


SOURCES={
    'Contents/Skills/SkillActionInfo.cpp':('4f63950fabb6f86f03add5afed36f824e34ec5ecf430ed8d5a672709090293ba',[(33,41)]),
    'Contents/Actors/Resources/BodyResources.cpp':('ea3cbc4affc7e2191a873c9e645c72b4e92d82205b4718821a21dc83819d1094',[(16,28),(38,101),(129,134)]),
    'Contents/Actors/Resources/RobeResources.cpp':('34e252fe3be5af6179a9f4487166e12fb37daf6e9b13f0090e1294f09fc33408',[(26,86)]),
    'Contents/Configuration/ScriptOptions.cpp':('4cc1e6930e5ef30b3c6facad886ade415308c79271ee017a5e0e1f2ff4835c29',[(8,12)]),
    'Contents/Messenger/ClientMessenger.cpp':('9a362de1bac9ce1f47582a5fca7daa5f370fb68ec785b6ecbf39926d82d0830d',
        [(2812,2822),(3375,3377),(3387,3401),(3411,3413),(3438,3446)]),
    'Contents/Navigation/NpcLocationRadius.cpp':('15f0faf1d6b9428dd6a11f50d9f63d19415a217b66739b64eac05fb011ad6bc9',[(28,439)]),
    'Contents/Pet/PetStrings.cpp':('c1886aa6e54ced23b6c3981938e302cdf958addb1e0a6c3ba01f72b64660a0c6',[(31,60)]),
    'Contents/Sprites/RobeTopLayer.cpp':('66dc1e0238bb5b02d81e0f322b43f6d0f584e36350a699286ceaa03480efbd85',[(6,14)]),
    'Contents/Sprites/SpriteFrameSynchronization.cpp':('89fef8d056175aaf92408d5a62a40ce1e4efbb18d713d8251d2cb87c77fe957c',[(9,29)]),
    'Contents/Sprites/SpriteJob.cpp':('c0d8d1e72c58e60f6c021520a1238003cd466c85aa3b5becbd8613dba9d309e9',[(7,206)]),
}


def main():
    path='upstream/rodecomp/Source/Client/Session/Session.cpp'
    data=(ROOT/path).read_bytes()
    if sha256(data).hexdigest()!='9d0202123875788dafff1e89f34353dbac382497f788e64c367a567c94d8330b':
        raise ValueError('Review session initialization and desktop registration')
    lines=data.splitlines(keepends=True)
    # libc++ supplies lower_bound, sort and the tree destructors. The worker neither registers an
    # installed executable nor manages an external Windows setup dialog.
    for first,last in [(133,147),(4064,4083),(4439,4462),(7562,7591),(7595,7619),(7673,7678)]:
        lines[first-1:last]=[b'\n']*(last-first+1)
    lines[4347:4351]=[b'  this->lowMemory = emscripten_get_heap_max() < 0x9B72EC0;\n',b'\n',b'\n',b'\n']
    lines[5313:5320]=[b'  ensureSessionDirectory();\n']+[b'\n']*6
    lines[638]=b'  return resourceName(this->m_bodyJobNames,job);\n'
    # The smallest native icon destination is 128 bytes including NUL.
    lines[358]=('  if (!resource) { output[0]=0; return; }\n'
                '  const int size=std::snprintf(output,128,"유저인터페이스\\\\item\\\\%s.bmp",resource);\n'
                '  if (size<0 || size>=128) throw std::length_error("Invalid icon path");\n').encode()
    # No embedded font is ever loaded, so none has to be freed.
    lines[61]=b'\n'
    lines[5214]=b'\n'
    # A canvas is always 32-bit.
    lines[572:579]=[b'  g_configuredBitsPerPixel = 32;\n']+[b'\n']*6
    # Skill identifiers come from packets, so they must not index past the tables.
    for number,old,new in ((409,b'skillValues[key]',b'skillValues.at(key)'),
                           (413,b'extendedSkillLevels[key - 10000u]',b'extendedSkillLevels.at(key - 10000u)'),
                           (1636,b'm_homunSkillLevels[skillId]',b'm_homunSkillLevels.at(skillId)')):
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
            lines[82]=b'    return name ? name : "";\n'
            lines[84]=b'  return {};\n'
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


if __name__=='__main__': main()
