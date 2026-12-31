from hashlib import sha256
from sandbox import ROOT, BUILD
from structural import _parse, _walk


def generate():
    out = BUILD / 'projection'
    out.mkdir(exist_ok=True)
    files = {
        'Render/Projection/RenderProjection.cpp':'2037f6b0ac6cde9d738a1891ddc0b23cf8e062f901a906afe96bf539b3556a7e',
        'Contents/Ground/GroundRendering.h':'371ea3c2625331e82c92096a629a3fe7e23413260f924c5047515fe634825228',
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
    if sha256(source).hexdigest()!='400597b6b29e0512fa10e18696fbe2c1db9671a89bf5f80055d79098210dfe3a':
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
