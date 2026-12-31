"""Select reviewed definitions for the bounded indexed-SP 2.0 / AC 2.5 / BMP24 profile."""
from hashlib import sha256
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
from structural import CPP, Parser, _parse, _walk

# Review the preflight in Decode.cpp whenever the upstream read/allocation contract changes.
PINS = {
    'Resource/Sprites/ActionResource.h': '4404dc5c8d00e1fe2ff06f07512372598b689a30eeff3226e0f61c3df60ebe8e',
    'Resource/Sprites/ActionResource.cpp': '1a182d9c755ed06ea709f6f57e75c98b2c7a1eae66b9b07dbf51c3916dbafa2e',
    'Resource/Sprites/SpriteResource.cpp': 'e3265da22538f99cc6bf55526f1155f0926df68168762f8e2cd5414ecd8900b7',
    'Resource/Sprites/SpriteEncoding.cpp': '37fa6dc78b1925c2bd0733a37bacde1d018b57d6463beccccab7295e80574270',
    'Render/Textures/SpriteAtlas.cpp': '2d08283f18255b032d03e536968db113fa8b812e67a1567b139a2a361b057eb7',
    'Resource/Bitmap/BitmapImage.cpp': 'f1b4bb6060bd4a1965265e228464ce0bf1901bb71d0a51884364308a3962cdf4',
}


def one(root, kind, prefix):
    nodes = [n for n in _walk(root) if n.type == kind and n.text.startswith(prefix.encode())]
    if len(nodes) != 1 or nodes[0].has_error:
        raise ValueError(f'{kind} {prefix}: expected one clean match, got {len(nodes)}')
    return nodes[0]


def generate():
    parts = []
    for path, digest in PINS.items():
        relative = 'upstream/rodecomp/Source/' + path
        data = (ROOT / relative).read_bytes().replace(b'\r\n', b'\n')
        actual = sha256(data).hexdigest()
        if actual != digest:
            raise ValueError(f'{relative}: review decoder profile: expected {digest}, got {actual}')
        # Unselected desktop definitions need not parse (notably delete[] (*image)->runs).
        root = Parser(CPP).parse(data).root_node

        def emit(node, edits=()):
            end = node.end_byte
            text = node.text
            for target, replacement in sorted(edits, key=lambda pair: -pair[0].start_byte):
                if not node.start_byte <= target.start_byte < target.end_byte <= end:
                    raise ValueError(f'{path}: overlapping or out-of-range edit')
                text = text[:target.start_byte-node.start_byte] + replacement + text[target.end_byte-node.start_byte:]
                end = target.start_byte
            text += b';' if node.type in ('struct_specifier', 'enum_specifier') else b''
            _parse(text)
            parts.append(f'#line {node.start_point.row+1} "{relative}"\n'.encode() + text + b'\n')

        def fn(prefix):
            return one(root, 'function_definition', prefix)

        if path.endswith('.h'):
            for name in ('ActionAnchor', 'ActionFrame', 'ActionAnimation'):
                emit(one(root, 'struct_specifier', 'struct ' + name + ' {'))
        elif path.endswith('ActionResource.cpp'):
            for name in ('int RelativeCoordinate', 'void CActRes::ReCalcClipXY',
                         'void CActRes::Unload', 'void CActRes::InitializeAnimations', 'void ActionFrame::InitializeCells'):
                emit(fn(name))
            load = fn('bool CActRes::Load')
            legacy = one(load, 'if_statement', 'if (header.version < 0x0204)')
            current = legacy.child_by_field_name('alternative').named_children[-1]
            # Keep modern cell read and explicit dimensions; older formats need ResourceMgr.
            dims = one(current, 'if_statement', 'if (header.version >= 0x0205)')
            body = current.text[:dims.start_byte-current.start_byte] + dims.child_by_field_name('consequence').text
            body += current.text[dims.end_byte-current.start_byte:]
            emit(load, [(legacy, body), (one(load, 'declaration', 'CFile file;'), b'CFile file(bytes);')])
        elif path.endswith('SpriteResource.cpp'):
            load = fn('bool CSprRes::Load')
            textures = one(load, 'if_statement', 'if (header.version >= 0x0200) {\n    for')
            emit(load, [(textures, b'if (trueColorCount) return false;'),
                        (one(load, 'declaration', 'CFile file;'), b'CFile file(bytes);')])
        elif path.endswith('SpriteEncoding.cpp'):
            for name in ('std::uint8_t* CSprRes::EncodeSpriteRuns', 'std::uint8_t* CSprRes::ReduceSprite',
                         'void ConvertSpritePalette'):
                emit(fn(name))
        elif path.endswith('SpriteAtlas.cpp'):
            emit(fn('void DecodeSprite('))
        else:
            emit(one(root, 'enum_specifier', 'enum PackedBitmapFormat'))
            for name in ('std::uint32_t Read32', 'std::uint32_t Color', 'bool CBitmapRes::DecodeBitmap'):
                emit(fn(name))
    out = ROOT / 'build/codec/Upstream.inc'
    out.parent.mkdir(parents=True, exist_ok=True)
    temp = out.with_suffix('.tmp')
    temp.write_bytes(b'#ifdef CODEC_TYPES\n' + b''.join(parts[:3]) + b'#else\n' + b''.join(parts[3:]) + b'#endif\n')
    temp.replace(out)


if __name__ == '__main__':
    generate()
