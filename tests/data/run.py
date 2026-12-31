"""Offline, local-only wasm32 contracts; BasicExcel redistribution is not cleared."""
from pathlib import Path
import struct
import subprocess
import sys
import zlib

ROOT = Path(__file__).resolve().parents[2]
out = ROOT / 'build/data'
out.mkdir(parents=True, exist_ok=True)


def chunk(kind, body):
    return struct.pack('>I', len(body)) + kind + body + struct.pack('>I', zlib.crc32(kind + body))


# Two indexed rows with partial and full transparency, generated without client data.
png = (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 2, 2, 8, 3, 0, 0, 0))
       + chunk(b'PLTE', bytes([255, 0, 0, 0, 255, 0])) + chunk(b'tRNS', bytes([128, 0]))
       + chunk(b'IDAT', zlib.compress(bytes([0, 0, 1, 0, 1, 0]))) + chunk(b'IEND', b''))
(out / 'palette.png').write_bytes(png)
(out / 'probe.z').write_bytes(zlib.compress(b'probe' * 4))
subprocess.run([sys.executable, 'scripts/sandbox.py', 'bash', '-ec', '''
cd build/data
t=../../upstream/rodecomp/ThirdParty
emcc -fdeclspec -I$t/zlib -I$t/libpng -c $t/zlib/*.c $t/libpng/png*.c $t/lz4/lz4.c $t/xxhash/xxhash.c
em++ -std=c++20 -fexceptions -ffp-contract=off -Dsprintf_s=snprintf -DJSON_NO_AUTOLINK -I../.. -I$t/zlib -I$t/libpng \
    -I$t/lz4 -I$t/xxhash -I$t/jsoncpp/include -I$t/jsoncons/include -I$t/BasicExcel \
    $t/BasicExcel/BasicExcel.cpp $t/jsoncpp/src/lib_json/*.cpp ../../tests/data/contracts.cpp \
    *.o --embed-file palette.png --embed-file probe.z -sENVIRONMENT=node -o contracts.js
node contracts.js
'''], cwd=ROOT, check=True)
