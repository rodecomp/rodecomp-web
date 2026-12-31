"""Select GND 1.7 top geometry and GAT 1.2 readers from reviewed game sources."""
from hashlib import sha256
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
from structural import CPP, Parser, _parse, _walk

PINS = {
    'Resource/World/GroundResource.h': '8bf7ce3acc84be25d55c5984ca984a16cd20fa7d003efa1e94c3779bef502a69',
    'Contents/Ground/TerrainHeight.h': 'c6d276e64f2e03941359fd70d6f3d84d8827bf238191b0be78ea43738e779e25',
    'Resource/World/GroundResource.cpp': 'a950b1d67699b366d6cb9fef2d9d6d7c401add1911a9a2d4e90ca6912bb4041a',
    'Resource/World/TerrainResource.cpp': '89c98041b98bdc3b26d8c9d62bbdac38f39de0bc0bda091aaa4e9a59f93ec788',
    'Resource/World/TerrainResource.h': 'd0efe8d7ffe85919eb4799cf35a230d5f99f7155b16606244e1b08fcf8b900ab',
    'Contents/Ground/TerrainHeight.cpp': 'fbdde87648672e28848c39a1453c59271264fd4d31ba76acccf3928ebee531a3',
    'Contents/Ground/GroundGeometry.cpp': 'd28a69aaeb7917ca9457c7a4a1a60f6b0928d78fe4b1dd5509082ecc9dfdee33',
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
            raise ValueError(f'{relative}: review terrain profile: expected {digest}, got {actual}')
        root = Parser(CPP).parse(data).root_node

        def fn(prefix):
            return one(root, 'function_definition', prefix)

        def emit(node, edits=()):
            text = node.text
            end = node.end_byte
            for target, replacement in sorted(edits, key=lambda e: -e[0].start_byte):
                if not node.start_byte <= target.start_byte < target.end_byte <= end:
                    raise ValueError(f'{path}: invalid selection')
                text = text[:target.start_byte-node.start_byte] + replacement + text[target.end_byte-node.start_byte:]
                end = target.start_byte
            if node.type in ('struct_specifier', 'enum_specifier'):
                text += b';'
            if node.type == 'expression_statement':
                _parse(b'void check(){' + text + b'}')
            else:
                _parse(text)
            parts.append(f'#line {node.start_point.row+1} "{relative}"\n'.encode() + text + b'\n')

        if path.endswith('GroundResource.h'):
            for name in ('GroundCellRecord', 'GroundTileRecord', 'GroundLightmapInfo'):
                emit(one(root, 'struct_specifier', 'struct ' + name + ' {'))
        elif path.endswith('TerrainHeight.h'):
            emit(one(root, 'enum_specifier', 'enum TerrainCellType'))
            emit(one(root, 'struct_specifier', 'struct TerrainHeightCell'))
            parts.append(b'#else\n')
        elif path.endswith('GroundResource.cpp'):
            load = fn('bool CGndRes::Load')
            emit(load, [(one(load, 'if_statement', 'if (!this->m_file.Open'), b'')])
            parse = fn('bool CGndRes::Parse')
            resize = one(parse, 'expression_statement', 'this->textureNames.resize')
            # File offsets are not naturally aligned. Read into live typed storage instead of aliasing bytes.
            emit(parse, [
                (resize, b'CheckHeader(nameBytes); ' + resize.text),
                (one(parse, 'if_statement', 'if (this->minor >= 7)'),
                 b'CheckLighting(lightmapWidth, lightmapHeight, lightmapCells); m_file.Array(lightmaps, lightmapCount);'),
                (one(parse, 'expression_statement', 'this->tiles ='), b'CheckTiles(); m_file.Array(tiles, tileCount);'),
                (one(parse, 'expression_statement', 'this->cells ='), b'm_file.Array(cells, width * height);'),
                (one(parse, 'if_statement', 'if (this->minor >= 8)'), b'')])
        elif path.endswith('TerrainResource.cpp'):
            emit(fn('void C3dAttr::Unload'))
            emit(fn('void C3dAttr::Resize'))
            load = fn('bool C3dAttr::Load')
            resize = one(load, 'expression_statement', 'this->Resize')
            emit(load, [(one(load, 'declaration', 'CFile file;'), b''),
                        (one(load, 'expression_statement', 'file.Open'), b''),
                        (one(load, 'expression_statement', 'file.Close'), b''),
                        (one(load, 'if_statement', 'if (std::strcmp'), b'if (std::strcmp(magic, signature)) return false;'),
                        (one(load, 'if_statement', 'if (major != 1').child_by_field_name('consequence'), b'{ return false; }'),
                        (resize, b'CheckGrid(major, minor, columns, rows); ' + resize.text)])
        elif path.endswith('TerrainResource.h'):
            emit(fn('inline const TerrainHeightCell* C3dAttr::CellAt'))
        elif path.endswith('TerrainHeight.cpp'):
            emit(fn('bool C3dAttr::Walkable'))
        else:
            emit(fn('void SetPosition(float* position'))
            emit(fn('void SetUV(float& u'))
            # Browser textures have no desktop padding: image and storage extents coincide.
            uv = fn('inline void SetTileCoordinates(')
            parts.append(b'void SetTextureUV(GroundQuad& tile, const GroundTileRecord& tileRecord) {\n'
                         b'constexpr float scaleU = 1, scaleV = 1;\n')
            for i in range(4):
                emit(one(uv, 'expression_statement', f'SetUV(tile.vertices[{i}].u'))
            top = one(fn('void C3dGround15::Build('), 'if_statement', 'if (topIndex >= 0')
            parts.append(b'}\nvoid Geometry::SetTop(GroundQuad& tile, const GroundCellRecord& cell, int column, int row) const {\n')
            for i in range(4):
                emit(one(top, 'expression_statement', f'SetPosition(\n          tile.vertices[{i}]'))
            parts.append(b'}\n')
    out = ROOT / 'build/ground/Upstream.inc'
    out.parent.mkdir(parents=True, exist_ok=True)
    temp = out.with_suffix('.tmp')
    temp.write_bytes(b'#ifdef GROUND_TYPES\n' + b''.join(parts) + b'#endif\n')
    temp.replace(out)


if __name__ == '__main__':
    generate()
