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
    root = source('Models/ModelMesh.h', '5dbfa8a1e570f6b86b58812e35b9fbc5554c45703ca17ccbbc0ada29ca50d3d5')
    for name in ('ModelTextureVertex',):
        emit(one(root, 'struct_specifier', 'struct ' + name + ' {'))
    root = source('World/WorldResource.cpp', 'a74f84e41ceeb8e36c01eca6c2b4f24e2897cf441d2724d2119c602c9450b193')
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
    root = source('../Utility/Math/AffineMatrix.h', '347818e17882ba9ff041b4130fc80495c2e8c21e248607cce29fe0a4b17e3321')
    emit(one(root, 'function_definition', 'inline void vector3d::MatrixMult('))
    root = source('Models/ModelResource.cpp', 'c37922bd1fa84aea356e365a69d77253d4c1c9534f3e4f8a7c0311a549eccf19')
    for name in ('ModelFaceRecordV1', 'ModelFaceRecord'):
        emit(one(root, 'struct_specifier', 'struct ' + name + ' '))
    load = one(root, 'function_definition', 'bool C3dModelResV1::Load(')
    parts.append(b'matrix readTransform(Reader& file, Node* node) {\n')
    emit(one(load, 'declaration', 'matrix transform;'), one(load, 'expression_statement', 'file.Read(node->scale,'))
    parts.append(b'return transform; }\nvoid readVertices(Reader& file, vector3d* vertices, int vertexCount, const matrix& transform) {\n')
    emit(one(load, 'expression_statement', 'file.Read(vertices,'))
    emit(one(load, 'for_statement', 'for (int index = 0; index < vertexCount;'))
    parts.append(b'}\n')
    root=source('../Contents/Models/ModelQuaternion.cpp','bbd19b11f44dec7f60d60999e529d77401df84ec110c4dfb5fc8fe42dc6ca388')
    for prefix in ('void matrix::MakeRotation(', 'void ModelRotationKey::Interpolate('):
        emit(one(root,'function_definition',prefix))
    root=source('../Contents/Models/ModelAnimation.cpp','d3b4b5612cf8785102e574ff4ad369267b4efb44688b22fb60d1e49bfa59db4c')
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
