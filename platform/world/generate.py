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
    root = source('Models/ModelMesh.h', 'd090a74bce620d4f4df932559a123317781a61e4e99733c450bf558bd1f0ad2e')
    for name in ('ShadeVector', 'ModelTextureVertex'):
        emit(one(root, 'struct_specifier', 'struct ' + name + ' {'))
    root = source('World/WorldResource.cpp', '5dd1389fe926790219bb8b135474449cf4d544d7ce518d629e8db828a664f524')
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
    root = source('Models/ModelResource.cpp', '1dacb43b9163cb33e0537694e8999a15e6fec3bcfc99596a4499d0497c75d899')
    for name in ('ModelFaceRecordV1', 'ModelFaceRecord'):
        emit(one(root, 'struct_specifier', 'struct ' + name + ' '))
    emit(one(root, 'function_definition', 'inline ShadeVector MatrixMult('))
    load = one(root, 'function_definition', 'bool C3dModelResV1::Load(')
    parts.append(b'matrix readTransform(Reader& file, Node* node) {\n')
    emit(one(load, 'declaration', 'matrix transform;'), one(load, 'expression_statement', 'file.Read(node->scale,'))
    parts.append(b'return transform; }\nvoid readVertices(Reader& file, ShadeVector* vertices, int vertexCount, const matrix& transform) {\n')
    emit(one(load, 'expression_statement', 'file.Read(vertices,'))
    emit(one(load, 'for_statement', 'for (int index = 0; index < vertexCount;'))
    parts.append(b'}\n')
    root=source('../Contents/Models/ModelQuaternion.cpp','3bf1d787016bcf06918c0617b082a67bf56b12ec7ac21dac444484b928f2a41f')
    for prefix in ('void matrix::MakeRotation(', 'void ModelRotationKey::Interpolate('):
        emit(one(root,'function_definition',prefix))
    root=source('../Contents/Models/ModelAnimation.cpp','807a8e4d3c9a71151f88cd69fd7c57546fed3caa72aa8aa6359ba37899261a9f')
    rotation=one(root,'function_definition','__declspec(safebuffers) void LegacyRotationTrack::Sample(')
    parts.append(rotation.text.removeprefix(b'__declspec(safebuffers) ')+b'\n')
    result = b''.join(parts)
    _parse(result)
    out = ROOT / 'build/world/Upstream.inc'
    out.parent.mkdir(parents=True, exist_ok=True)
    temp = out.with_suffix('.tmp')
    temp.write_bytes(result)
    temp.replace(out)


if __name__ == '__main__':
    generate()
