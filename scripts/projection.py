from hashlib import sha256
from sandbox import ROOT, BUILD
from structural import _parse, _walk


def generate():
    out = BUILD / 'projection'
    out.mkdir(exist_ok=True)
    files = {
        'Render/Projection/RenderProjection.cpp':'f2b1f8df97c5c41a354bd73f36fba551cf0f2c3cb47928b69213c42e575501e8',
        'Contents/Ground/GroundRendering.h':'e25d265fc2d26beb0dc3f92a0c60699cd32c7301eb026ca52477e74703a33b27',
    }
    selection = []
    for name,expected in files.items():
        source = (ROOT / 'upstream/rodecomp/Source' / name).read_bytes()
        if sha256(source).hexdigest() != expected:
            raise ValueError(f'{name}: projection contract changed')
        # Only the reviewed leading include block and outer header guard
        # are omitted. Use original float constants and complete definitions.
        first = source.index(b'// GLOBAL:' if name.endswith('.cpp') else b'// INLINED')
        last = len(source) if name.endswith('.cpp') else source.rindex(b'#endif')
        selection.append(source[first:last])
    data = b'\n'.join(selection)
    _parse(data.replace(b'__forceinline', b'inline'))
    (out/'Project.inc').write_bytes(data)
    source=(ROOT/'upstream/rodecomp/Source/Contents/Ground/GroundLighting.cpp').read_bytes()
    if sha256(source).hexdigest()!='76ca79bcd89e967c5bf926ab4aa6a9f37d4021b554da2ac1268a477743c95c7b':
        raise ValueError('Review native ground traversal and draw contracts')
    root=_parse(source)
    def one(node, kind, prefix):
        match,=[n for n in _walk(node) if n.type==kind and n.text.startswith(prefix)]
        return match
    draw=one(root,'function_definition',b'void GroundGeometry::DrawLightmapped(')
    # The viewer supports multitexture only. Retain the original projected
    # vertices, clipping, channel math, light UV assembly and queue submission.
    switch=one(draw,'declaration',b'const bool enabled =')
    branch=one(draw,'if_statement',b'if (g_multitexture && enabled)')
    lit=source[draw.start_byte:switch.start_byte]+branch.child_by_field_name('consequence').text+b'\n}'
    traversal=one(root,'function_definition',b'void GroundGeometry::DrawLit(')
    start=one(traversal,'declaration',b'int row =')
    water=one(traversal,'expression_statement',b'this->DrawWaterCell(')
    # Authored dry map: no water pass or ambient scratch for that pass.
    loop=source[traversal.start_byte:traversal.child_by_field_name('body').start_byte+1]+source[start.start_byte:water.start_byte]+source[water.end_byte:traversal.end_byte]
    result=one(root,'struct_specifier',b'struct LitGroundVertex').text+b';\n'+lit+b'\n'+loop
    _parse(result)
    (out/'GroundDraw.inc').write_bytes(result)
