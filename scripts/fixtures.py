"""Generate the original, local-only P0 reference pack (fonttools==4.67.0)."""
from hashlib import sha256
from io import BytesIO
import json
from struct import pack
import wave

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from sandbox import BUILD


def binary(fmt, *values):
    return pack('<' + fmt, *values)


def bounds(x, z, half, depth=0):
    yield binary('12f', x+half, 16, z+half, x-half, -16, z-half, half, 16, half, x, 0, z)
    if depth < 5:
        h = half / 2
        for dx, dz in [(-h, -h), (h, -h), (-h, h), (h, h)]:
            yield from bounds(x+dx, z+dz, h, depth+1)


def world():
    header = binary('4sBB40s40s40s40s', b'GRSW', 2, 1, b'', b'probe.gnd', b'probe.gat', b'')
    water = binary('fi3fi', -500, 0, 1, 2, 50, 3)
    light = binary('2i7f4i', 45, 45, .8, .8, .8, .3, .3, .3, 1, -20, 20, -20, 20)
    model = binary('ii40sifi80s80s9f', 1, 1, b'marker', 0, 1, 0, b'marker.rsm', b'root',
                   2.5, 0, 2.5, 0, 0, 0, 1, 1, 1)
    return header + water + light + model + b''.join(bounds(0, 0, 20))


def ground():
    header = binary('4sBBiifii80s80s', b'GRGN', 1, 7, 4, 4, 10, 2, 80, b'backside.bmp', b'corners.bmp')
    light = binary('4i', 2, 8, 8, 1) + b''.join(bytes([v])*64 + bytes(192) for v in (255, 128))
    tiles = b''.join(binary('8fhHI', 1, 0, 1, 0, 0, 0, 1, 1, 1, i % 2, 0xffffffff) for i in range(16))
    cells = b''.join(binary('4f3i', 0, 0, 0, 0, i, -1, -1) for i in range(16))
    return header + light + binary('i', 16) + tiles + cells


def terrain():
    return binary('4sBBii', b'GRAT', 1, 2, 8, 8) + b''.join(
        binary('4fi', 0, 0, 0, 0, int(i == 36)) for i in range(64))


def model(animated=False):
    header = binary('4sBBiiB16xi40s40si', b'GRSM', 1, 4, 1600 if animated else 0, 1, 255, 1, b'corners.bmp', b'root', 1)
    node = binary('40s40sii', b'root', b'', 1, 0)
    transform = binary('22f', 1,0,0, 0,1,0, 0,0,1, 0,0,0, 0,0,0, 0, 0,1,0, 1,1,1)
    vertices = binary('i9f', 3, -2,0,0, 2,0,0, 0,-5,0)
    uv = binary('i', 3) + b''.join(binary('Iff', 0xffffffff, u, v) for u,v in [(0,1),(1,1),(.5,0)])
    face = binary('i8H2i', 1, 0,1,2, 0,1,2, 0,0, 1, 1)
    keys = [(0,0,0,0,1),(800,0,0,1,0),(1600,0,0,0,-1)] if animated else []
    track = binary('i',len(keys)) + b''.join(binary('i4f',*key) for key in keys)
    return header + node + transform + vertices + uv + face + track + binary('i',0)


def bitmap():
    # Bottom-up BGR: blue/white below red/green. Both rows have two padding bytes.
    pixels = bytes.fromhex('ff0000 ffffff 0000 0000ff 00ff00 0000')
    return binary('2sI4xIIiiHHIIiiII', b'BM', 70, 54, 40, 2, 2, 1, 24, 0, 16, 0, 0, 0, 0) + pixels


def actor():
    sprite = binary('2sHHH', b'SP', 0x0200, 2, 0)
    action = binary('2sHH10xi', b'AC', 0x0205, 1, 2)
    for i in range(2):
        sprite += binary('HH', 4, 4) + bytes(i+1 if x == y or x == 0 else 0 for y in range(4) for x in range(4))
        action += binary('8ii4iI2f6i', -2,-2,2,2, -2,-2,2,2, 1, i,0,i,0, 0xffffffff, 1,1, 0,0,4,4,-1,0)
    palette = bytes.fromhex('00000000 ff000000 00ff0000') + bytes(1012)
    return sprite + palette, action + binary('if', 0, 4)


def font():
    builder = FontBuilder(1000, isTTF=True)
    glyphs = {}
    for name in ['.notdef', 'space', 'T']:
        pen = TTGlyphPen(None)
        if name == 'T':
            pen.moveTo((50, 750))
            for point in [(550,750),(550,650),(350,650),(350,0),(250,0),(250,650),(50,650)]:
                pen.lineTo(point)
            pen.closePath()
        glyphs[name] = pen.glyph()
    builder.setupGlyphOrder(list(glyphs))
    builder.setupCharacterMap({32:'space', 84:'T'})
    builder.setupGlyf(glyphs)
    builder.setupHorizontalMetrics({n:(600, 50 if n == 'T' else 0) for n in glyphs})
    builder.setupHorizontalHeader(ascent=800, descent=-200)
    builder.setupNameTable({'familyName':'Probe T', 'styleName':'Regular'})
    builder.setupOS2(sTypoAscender=800, sTypoDescender=-200, usWinAscent=800, usWinDescent=200)
    builder.setupPost()
    builder.font['head'].created = builder.font['head'].modified = 3800000000
    stream = BytesIO()
    builder.save(stream)
    return stream.getvalue()


def audio():
    stream = BytesIO()
    with wave.open(stream, 'wb') as sound:
        sound.setparams((1, 1, 8000, 800, 'NONE', 'not compressed'))
        sound.writeframes((bytes([160])*8 + bytes([96])*8)*50)
    return stream.getvalue()


def generate(identifier, animated):
    root = BUILD / 'fixtures' / identifier
    sprite, action = actor()
    files = {'probe.rsw':world(), 'probe.gat':terrain(), 'probe.gnd':ground(), 'model/marker.rsm':model(animated),
             'texture/corners.bmp':bitmap(), 'texture/backside.bmp':bitmap(), 'sprite/probe.spr':sprite,
             'sprite/probe.act':action, 'probe.ttf':font(), 'probe.wav':audio()}
    for name, data in files.items():
        target = root / 'data' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    manifest = {'id':identifier, 'origin':'authored from primitives; no game data',
                'scope':'local offline testing only; distribution not approved', 'nativeParity':'pending',
                'sha256':{name:sha256(data).hexdigest() for name,data in files.items()}}
    (root / 'manifest.json').write_text(json.dumps(manifest, indent=2, sort_keys=True)+'\n', encoding='utf-8')
    print(root)


def main():
    generate('probe-v1',False)
    generate('rotation-v1',True)

if __name__ == '__main__':
    main()
