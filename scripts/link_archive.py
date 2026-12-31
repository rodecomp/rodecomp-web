"""Build the browser's archive decoder, build/modes/archive.mjs, for client folders opened in the page.

Needs the AES object that scripts/contracts.py --gate modes compiles.
"""
from sandbox import run


def build():
    run('sh','-ec','''
        t=upstream/rodecomp/ThirdParty
        objects=$(mktemp -d)
        for unit in $t/zlib/*.c $t/lz4/lz4.c $t/xxhash/xxhash.c; do
            emcc -O2 -fdeclspec -Wno-deprecated-non-prototype -I$t/zlib -c $unit -o $objects/$(basename $unit).o
        done
        em++ -std=c++20 -O2 -fexceptions -fdeclspec -include windows.h -include list -Ibuild/modes -Icompat/include \\
            -Iupstream/rodecomp/Source -I$t/zlib -I$t/lz4 -I$t/xxhash platform/content/archive.cpp build/modes/AES.cpp.o \\
            upstream/rodecomp/Source/Archive/PakCipher.cpp $objects/*.o -sENVIRONMENT=worker -sMODULARIZE=1 -sEXPORT_ES6=1 \\
            -sSINGLE_FILE=1 -sALLOW_MEMORY_GROWTH=1 -sFILESYSTEM=0 -sEXPORTED_FUNCTIONS=_malloc,_free \\
            -sEXPORTED_RUNTIME_METHODS=HEAPU8 --no-entry -o build/modes/archive.mjs''')


if __name__=='__main__': build()
