"""Generate bounded mode methods. No replacement services or successful launch simulation."""
from hashlib import sha256
from pathlib import Path
from structural import CPP, Parser, _parse, _walk
from sandbox import ROOT, BUILD, snapshot
from audit import save

PINS = {
    'ModeMgr': ('fn_17846','501b29cfea7d4fd02f1ef0996be01d4186af96e9014bf9009da50036d6a0329e'),
    'LoginMode': ('fn_22304','684e8998a133a2539973a9c7022c59420cbce8df2d99db5e78ca5e39bb3973e6'),
    'GameMode': ('fn_21322','79fdbb3275d8d91374ad15efc7bf109d24ff15abe3762d9dfafade7972eeb8ff'),
}


DEFINITIONS = {
    'Contents/Events/ShowRankingScheduler': {'gl_24719':'80db685d91bf3cb762abbf049db07a892f026f317afac29433d7083479353ebb'},
    'ModeBaseEvents': {'fn_17849':'62391f72642cd6c5eef3340bd28f367dee3a9d5fafbe68444b6abf9d0a217730'},
    'ModeCursor': {'fn_17820':'691152a4e0054c4942db61f49f44f2a1ea2dffdc6748deb95e28bc3931a5c9d2',
                   'fn_17850':'9e6e460bbf6e7d276a6c84898dc040e5c579b08cda0e8ce312843c8b60833668'},
    'ModeLifetime': {'fn_17822':'1073b3927fb7b864b1f5fbe01ed0fb6f5f6a5d45020ca365d90f940ad56120e0'},
    'GameMode': {'fn_21217':'9fb317bd4b0e53b1960c3da5e30bf611f831160cced382457726753acd127cbc'},
    'LoginMode': {'fn_22258':'b26f7b83a3b4f812c61f5e0d5c71a3137296df006e70a3be1bcab81f3cbd12c0',
                  'fn_45557':'ae1d5b68461784069ca89c77ff3b962d967d1395c7d394e39883499e1392a52b',
                  'gl_24602':'871362c62a14afff1aae9f7806f137837503199083ea675560ccf569db873c14'},
    'ModeTransitions': {'fn_17851':'49db000e89e506dd67f8ced27a13e85b09a690e72a86c6767257919651612a85',
                        'fn_17845':'4b8b2eb7aba78b31a73c2eaa2b269c93155d45af1d8242d10ff0321dbfeb0afa'},
    'Client/Application/ApplicationWindow': {'gl_24399':'9e7c392f25ab4bd12200993d06d74c8eabefc4705c0b41b693c6a6f3c443b499'},
    'Contents/Configuration/ServiceConfiguration': {'gl_24529':'ae9f75cae4879c000b71ad8877582c3474d593e23341fbc9cc0d2210b5ce8dd3'},
    'Security/NProtectGameGuardMgr': {
        'gl_24848':'f7d5b663a1686071bdca58882621900f44c70f68342114a67d647bbef7d53517',
        'fn_08213':'41295e57d9f96db1e97b8130c4d19b6f6873b06d1aa53142a66b2aa360880d27',
        'fn_08215':'59bd43aa75b4590e9de621a85d4b5dcc168ebccf1589dc4e194e671a7e3b20f3'},
    'Utility/Text/TextTokens': {'gl_24543':'92886976fd5eff8bc22b21f4aabdb87fe460f1583ae6c47df0333808c01c65bb'},
    'UI/Window/WindowRetirement': {'fn_17219':'bbbc8f8e55511f6e68e1e6015c70a9cff14d0724053e1edb669d881c4d0ed986'},
}


SCALAR_OWNERS = {
    'Client/Application/Launcher': {
        'gl_25078': '25f0be0ee7a67bc200c8d6c6c429d0bb7c4508a042852760b1bcf9de2e4f99f2',
    },
    'Client/Mode/GameMode': {
        'gl_24776': '6f5f9fde054bb77400fce0a4ca1166e31faf348d5db9392d783f3c8e3b90b6e1',
        'gl_24777': '18a33969415d7820dfa0f41ad4ba7041382dbce1b32de9602992ac86327b5230',
        'gl_24778': 'ab71a83fed45904ab583865dab9b5b6816f9b2d5eab759edfc15b1c78c8b8599',
        'gl_24779': '3929a8f503d989e75607fdda03dbf193af62c6a758771e969be9a9936acf17de',
        'gl_25393': 'b134d9365d9f8fa2e69864a72943c9bf2c6c5ffb859e20c43bd6396a46933477',
    },
    'Client/Mode/LoginMode': {
        'gl_25255': '297f0ac45cd9920605ebcb656c1d9f54b1dc5140e74aed8bdec597e3b3fbdd7f',
    },
    'Contents/Actors/GroundScope': {
        'gl_24678': '9dbfcf897e6781fda6953be2f5a4e8c99a1b259d027d494cea0bae4e02089778',
    },
    'Contents/Configuration/ServiceConfiguration': {
        'gl_24760':'7745468013a0877c12f4092fb439e7c2243e06a58506a561892230f7748ad2d0',
        'gl_24761':'d6b3c552764a18c91acdc27b9a47dbb8b84b826e08d0f44f802b023fc49e3dbf',
        'gl_25364': '31cf1eb967c99298bb146ba9e67e98eea9809760d0b4d7d4b8aed2e801e016f0',
    },
    'Contents/Configuration/ServiceOptions': {
        'gl_25022': 'a97fbda4798398253602cd711cb0f4a3ec9c00b6007e243741bd42982e9214fd',
        'fn_06325': 'ccb4f8a2695edc6f5a1a5058b0c6d7d4c1c49a69cc88877e5012c24ff90d2941',
    },
    'Contents/Sprites/SpriteLayerDepth': {
        'gl_24739': 'f24a3dd83aabd6200773093380ffea8c79dcfb9927f6821ddee3de950f8f7e8a',
    },
}
for owner, rules in SCALAR_OWNERS.items():
    existing=DEFINITIONS.setdefault(owner,{})
    if existing.keys() & rules.keys(): raise ValueError(f"Duplicate native state owner {owner}")
    existing.update(rules)

def extracted(unit):
    """Names of the definitions in a native unit that this script already provides."""
    keys=[]
    for name,pins in DEFINITIONS.items():
        if (name if '/' in name else 'Client/Mode/'+name)+'.cpp'==unit: keys.extend(pins)
    keys.extend(key for name,(key,_) in PINS.items() if f'Client/Mode/{name}.cpp'==unit)
    return keys


def definitions():
    chunks=[]
    origins={}
    for name,pins in DEFINITIONS.items():
        relative=(name if '/' in name else 'Client/Mode/'+name)+'.cpp'
        path=ROOT/'upstream/rodecomp/Source'/relative
        nodes=Parser(CPP).parse(path.read_bytes()).root_node.named_children
        for key,expected in pins.items():
            marker,kind=(b'// GLOBAL: ','declaration') if key.startswith('gl_') else (b'// FUNCTION: ','function_definition')
            hits=[i for i,n in enumerate(nodes) if n.type=='comment' and n.text==marker+key.encode()]
            if len(hits)!=1 or hits[0]+1>=len(nodes):
                raise ValueError(f'{name}: expected one {key}, actual {len(hits)}')
            fn=nodes[hits[0]+1]
            if fn.type!=kind or fn.has_error or sha256(fn.text).hexdigest()!=expected:
                raise ValueError(f'{name}: review {key} at {fn.start_point}')
            chunks.append(fn.text)
            origins[key]=dict(source=relative,original=[fn.start_byte,fn.end_byte],sha256=expected)
    return b'\n'.join(chunks)+b'\n',origins

def transform(data, name):
    identifier, expected = PINS[name]
    nodes = Parser(CPP).parse(data).root_node.named_children
    comments = [i for i,n in enumerate(nodes) if n.type=='comment' and n.text==b'// FUNCTION: '+identifier.encode()]
    if len(comments)!=1 or comments[0]+1>=len(nodes):
        raise ValueError(f'{name}: expected one {identifier}, actual {len(comments)}')
    fn=nodes[comments[0]+1]
    if fn.type!='function_definition' or fn.has_error:
        raise ValueError(f'{identifier}: expected definition at {fn.start_point}')
    body=fn.child_by_field_name('body')
    loops=[n for n in _walk(body) if n.type=='while_statement']
    if len(loops)!=1 or sha256(fn.text).hexdigest()!=expected:
        raise ValueError(f'{identifier} at {fn.start_point}: reviewed body changed; loops {[n.start_point for n in loops]}')
    loop=loops[0]
    actions=loop.child_by_field_name('body').named_children
    if name=='ModeMgr':
        # Begin once; Step opens at most one mode. Crucially, a modal exit
        # between ticks must still run the current mode through its cleanup.
        prefix=data[body.start_byte+1:loop.start_byte]
        init=data[actions[0].start_byte:actions[3].end_byte]
        finish=data[actions[5].start_byte:actions[-1].end_byte]
        generated=(b'void CModeMgr::Begin(int mode, const char* name) {'+prefix+b'}\n'
                   b'bool CModeMgr::Step() {\n  if (!this->currentMode) {\n'
                   b'    if (!this->running || g_modalImmediate) return false;\n    '+init+b'\n  }\n'
                   b'  if (this->currentMode->Run() == 0) return true;\n  '+finish+
                   b'\n  return this->running && !g_modalImmediate;\n}')
    else:
        # The existing break on immediate quit falls through to the original
        # fade and terminal return. A continuation instead returns 0 to Step.
        end=actions[-1].start_byte if name=='GameMode' else actions[-1].end_byte
        generated=(data[fn.start_byte:end]+b'\n    return 0;\n  }'+data[loop.end_byte:fn.end_byte])
    parsed=_parse(generated)
    if name!='ModeMgr':
        if [n.text for n in _walk(parsed) if n.type=='return_statement']!=[b'return 0;',b'return 1;']:
            raise ValueError('Missing bounded yield or native exit')
        if any(action.text not in generated for action in actions[:4]):
            raise ValueError('Mode action lost')
    return generated, dict(function=identifier, original=[fn.start_byte,fn.end_byte], sha256=expected)


def main():
    pins=snapshot()
    generated={}
    for name in PINS:
        source=ROOT / 'upstream/rodecomp/Source/Client/Mode' / (name+'.cpp')
        generated[name]=transform(source.read_bytes(),name)
    methods,origins=definitions()
    manager=(ROOT/'upstream/rodecomp/Source/Client/Mode/ModeMgr.cpp').read_bytes()
    if sha256(manager).hexdigest()!='437daa3b845b6c97b1b491af52d40ee80972bde970f4bc6eadb9ad61ff9b4fec':
        raise ValueError('Review manager globals and base virtual definitions')
    code,mapping=generated['ModeMgr']
    first,last=mapping['original']
    manager=manager[:first]+code+manager[last:]
    _parse(manager)
    if pins!=snapshot(): raise RuntimeError('Source drift')
    out=BUILD/'modes'
    out.mkdir(exist_ok=True)
    header=ROOT/'upstream/rodecomp/Source/Client/Mode/ModeMgr.h'
    data=header.read_bytes()
    root=_parse(data)
    declaration,=[node for node in _walk(root) if node.type=='field_declaration' and node.text==b'void Run(int mode, const char* name);']
    adapted=data[:declaration.start_byte]+b'void Begin(int mode, const char* name);\n  bool Step();'+data[declaration.end_byte:]
    _parse(adapted)
    target=out/'Client/Mode/ModeMgr.h'
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_bytes(adapted)
    for name,(code,_) in generated.items():
        (out/(name+'.inc')).write_bytes(code+b'\n')
    (out/'Lifetime.inc').write_bytes(methods)
    (out/'Manager.cpp').write_bytes(manager)
    base=manager[:manager.index(b'void CModeMgr::Begin(')]
    service,=[node.text for node in _parse(methods).named_children if node.text.startswith(b'int g_serviceType =')]
    (out/'WindowState.cpp').write_bytes(b'#include "Contents/Configuration/ServiceEnums.h"\n'+service+b'\n'+base)
    save(out/'origins.json',dict(inputs=pins,lifetime=origins,definitions={k:v[1] for k,v in generated.items()}))


if __name__=='__main__':
    main()
