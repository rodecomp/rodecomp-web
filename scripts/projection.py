from hashlib import sha256
from sandbox import ROOT, BUILD
from structural import _parse, _walk


def generate():
    out = BUILD / 'projection'
    out.mkdir(exist_ok=True)
    files = {
        'Render/Projection/RenderProjection.cpp':'a2daf36bda4722762605e882a1612468d694d94e947f77c19c57ca6e4dbfd16a',
        'Contents/Ground/GroundRendering.h':'ec0df01c8e8724821d9482222ba63b9696224dabdad7bded92117b65d95db46d',
    }
    selection = []
    for name,expected in files.items():
        source = (ROOT / 'upstream/rodecomp/Source' / name).read_bytes()
        if sha256(source).hexdigest() != expected:
            raise ValueError(f'{name}: projection contract changed')
        # Only the reviewed leading include block and outer header guard
        # are omitted. Use original float constants and complete definitions.
        first = source.index(b'// OFFSET:' if name.endswith('.cpp') else b'// INLINED')
        last = len(source) if name.endswith('.cpp') else source.rindex(b'#endif')
        selection.append(source[first:last])
    data = b'\n'.join(selection)
    _parse(data.replace(b'__forceinline', b'inline'))
    (out/'Project.inc').write_bytes(data)
    source=(ROOT/'upstream/rodecomp/Source/Contents/Ground/GroundLighting.cpp').read_bytes()
    if sha256(source).hexdigest()!='f58a3cf149af235f24000d24bc8cc3874bbd912dc5154fe355e9851e11b3aba6':
        raise ValueError('Review native ground traversal and draw contracts')
    root=_parse(source)
    def one(node, kind, prefix):
        match,=[n for n in _walk(node) if n.type==kind and n.text.startswith(prefix)]
        return match
    draw=one(root,'function_definition',b'void C3dGround15::DrawLightmapped(')
    # The viewer supports multitexture only. Retain the original projected
    # vertices, clipping, channel math, light UV assembly and queue submission.
    switch=one(draw,'declaration',b'const bool enabled =')
    branch=one(draw,'if_statement',b'if (g_multitexture && enabled)')
    lit=source[draw.start_byte:switch.start_byte]+branch.child_by_field_name('consequence').text+b'\n}'
    traversal=one(root,'function_definition',b'void C3dGround15::DrawLit(')
    start=one(traversal,'declaration',b'int row =')
    water=one(traversal,'expression_statement',b'this->DrawWaterCell(')
    # Authored dry map: no water pass or ambient scratch for that pass.
    loop=source[traversal.start_byte:traversal.child_by_field_name('body').start_byte+1]+source[start.start_byte:water.start_byte]+source[water.end_byte:traversal.end_byte]
    result=one(root,'struct_specifier',b'struct LitGroundVertex').text+b';\n'+lit+b'\n'+loop
    _parse(result)
    (out/'GroundDraw.inc').write_bytes(result)
