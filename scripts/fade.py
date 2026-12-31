"""Preserve the caller's continuation when a mode change occurs inside a packet."""
from hashlib import sha256
from sandbox import ROOT, BUILD
from structural import _parse, _walk


def generate():
    source=(ROOT/'upstream/rodecomp/Source/Client/Mode/ModeFadeOut.cpp').read_bytes()
    if sha256(source).hexdigest()!='601e72d742bbf362fecca95c36146874163f27c765ffa0125b518e5516240c6c':
        raise ValueError('fn_17847: fade or exit logic changed')
    root=_parse(source)
    fn,=[n for n in root.named_children if n.type=='function_definition']
    loop,=[n for n in _walk(fn) if n.type=='while_statement']
    body=loop.child_by_field_name('body')
    restore,clock=body.named_children[-2:]
    if restore.text!=b'g_renderer->RestoreBackBuffer();' or clock.text!=b'elapsed = timeGetTime() - g_modeFadeTick;':
        raise ValueError('fn_17847: expected restore then clock')
    output=source[fn.start_byte:clock.start_byte]+b'emscripten_sleep(16);\n    '+source[clock.start_byte:fn.end_byte]
    _parse(output)
    path=BUILD/'modes/Fade.inc'
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(output)
    packet_source=(ROOT/'upstream/rodecomp/Source/Client/Mode/GameModePackets.cpp').read_bytes()
    from structural import CPP, Parser
    nodes=Parser(CPP).parse(packet_source).root_node.named_children
    packet,=[n for n in nodes if n.type=='struct_specifier' and n.text.startswith(b'struct MapMovePacket {')]
    move,=[n for n in nodes if n.type=='function_definition' and n.text.startswith(b'void CGameMode::ReceiveMapMove(')]
    if (sha256(packet.text).hexdigest()!='16490ef85337136771d6490f8e9b591ad661c81300a83ca72dd96368e7d45b2a' or
        sha256(move.text).hexdigest()!='633d08cb5a7de1c91886cb03b13a7131dbfcbabaf9bb531ad36f114c0cbe09c9'):
        raise ValueError('fn_21776: map packet or continuation changed')
    body=move.child_by_field_name('body')
    replay,branch=[n for n in body.named_children if n.type=='if_statement']
    # Isolate the same-map path only. Never publish this fixture as a client method.
    condition=branch.child_by_field_name('condition')
    same=branch.child_by_field_name('alternative').named_children[-1]
    continuation=packet_source[branch.end_byte:body.end_byte]
    sample=(packet.text+b';\nstatic_assert(sizeof(MapMovePacket)==0x16);\n'
            b'void CGameMode::SameMapFixture(const unsigned char* data) '+packet_source[body.start_byte:replay.start_byte]+
            b'if '+condition.text+b' throw std::invalid_argument("different map");\n'+same.text+continuation)
    _parse(sample)
    (path.parent/'SameMapFixture.inc').write_bytes(sample)


if __name__=='__main__': generate()
