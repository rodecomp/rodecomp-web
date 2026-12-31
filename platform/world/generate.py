"""Select reviewed RSW 2.1 / static RSM 1.4 reads and mesh transform."""
from hashlib import sha256
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
from structural import CPP, Parser, _parse, _walk


def one(root, kind, prefix):
    matches = [n for n in _walk(root) if n.type == kind and n.text.startswith(prefix.encode())]
    if len(matches) != 1 or matches[0].has_error:
        raise ValueError(f'{prefix}: expected one clean {kind}, got {len(matches)}')
    return matches[0]


def generate():
    parts = []

    def source(path, expected):
        nonlocal relative, data
        relative = 'upstream/rodecomp/Source/Resource/' + path
        data = (ROOT / relative).read_bytes().replace(b'\r\n', b'\n')
        actual = sha256(data).hexdigest()
        if actual != expected:
            raise ValueError(f'{relative}: review world profile: expected {expected}, got {actual}')
        return Parser(CPP).parse(data).root_node

    def emit(node, last=None):
        if last is not None and (node.parent != last.parent or node.start_byte > last.start_byte):
            raise ValueError('invalid statement range')
        parts.append(f'#line {node.start_point.row+1} "{relative}"\n'.encode())
        parts.append(data[node.start_byte:(last or node).end_byte] + (b';' if node.type == 'struct_specifier' else b'') + b'\n')

    relative, data = '', b''
    root = source('Models/ModelMesh.h', 'b444aebebcf00ca4b4817b7b541b8185d927d4dee81f4c288bb911ee830be89c')
    for name in ('ModelTextureVertex',):
        emit(one(root, 'struct_specifier', 'struct ' + name + ' {'))
    root = source('World/WorldResource.cpp', '7a6a1c082e60c123fd71578b2aa2b4ae9d618f78a5c159cd76477347283e6e93')
    emit(one(root, 'struct_specifier', 'struct WorldModelFileRecord {'))
    load = one(root, 'function_definition', 'bool C3dWorldRes::Load(')
    parts.append(b'void Settings::read(Reader& input) { constexpr int major=2, minor=1;\n')
    for condition in ('major == 2 && minor < 6', 'major == 1 && minor >= 5',
                      'major == 1 && minor >= 7', 'major == 1 && minor >= 6'):
        emit(one(load, 'if_statement', 'if ((' + condition + ')'))
    parts.append(b'}\nWorldModelFileRecord placement(Reader& input) {\n')
    wire = one(load, 'declaration', 'WorldModelFileRecord wire;')
    emit(wire, one(wire.parent, 'expression_statement', 'input.Read(&wire,'))
    parts.append(b'return wire; }\n')
    root = source('../Utility/Math/AffineMatrix.h', '397bb631fd0d395337f3634194ff9479e321e57afe11bff5f0113a93dae7647b')
    emit(one(root, 'function_definition', 'inline void vector3d::MatrixMult('))
    root = source('Models/ModelResource.cpp', 'd399155a0eadec844e72889a9f3795bbef4b713377561a3bf4a091f0a9a4eea8')
    for name in ('ModelFaceRecordV1', 'ModelFaceRecord'):
        emit(one(root, 'struct_specifier', 'struct ' + name + ' '))
    load = one(root, 'function_definition', 'bool C3dModelResV1::Load(')
    parts.append(b'matrix readTransform(Reader& file, Node* node) {\n')
    emit(one(load, 'declaration', 'matrix transform;'), one(load, 'expression_statement', 'file.Read(node->scale,'))
    parts.append(b'return transform; }\nvoid readVertices(Reader& file, vector3d* vertices, int vertexCount, const matrix& transform) {\n')
    emit(one(load, 'expression_statement', 'file.Read(vertices,'))
    emit(one(load, 'for_statement', 'for (int index = 0; index < vertexCount;'))
    parts.append(b'}\n')
    root=source('../Contents/Models/ModelQuaternion.cpp','1ca22e02905559603f35ba5a211e680f7945ff678e1398315d9025ea1c2c5ce4')
    for prefix in ('void matrix::MakeRotation(', 'void ModelRotationKey::Interpolate('):
        emit(one(root,'function_definition',prefix))
    root=source('../Contents/Models/ModelAnimation.cpp','496dce3237b0feb6618fe3e701f354446ab55a96db79d6d2a010be53b112f915')
    rotation=one(root,'function_definition','void LegacyRotationTrack::Sample(')
    parts.append(rotation.text+b'\n')
    result = b''.join(parts)
    _parse(result)
    out = ROOT / 'build/world/Upstream.inc'
    out.parent.mkdir(parents=True, exist_ok=True)
    temp = out.with_suffix('.tmp')
    temp.write_bytes(result)
    temp.replace(out)


if __name__ == '__main__':
    generate()
