"""Select unchanged receive-side parsing; transport and bounds live outside it."""
from hashlib import sha256
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from structural import CPP, Parser, _parse

PINS = {
    'CRagConnection::GetPacketSize':'c73522630d7e1970f1bd0ceb483218e3d11e789f883d720bf4cd750bd08fdd63',
    'CRagConnection::ReadPacket':'4251fab53dd8140a5e8ccbeb9c6e9fecddb7a30862f6124691196b21fd4fb9dc',
    'CConnection::Read':'d7b831e8e51887436331366680379fe2838e8f7c2d0479f35998554156dbdcd5',
}
# Only the full client has the session and packet identifiers that sending needs.
CLIENT = {
    'CConnection::Send':'a40c06652bbadf2e31cc26e1dfa351769c2fb3086aef49cc760fa765245a4a55',
    'CRagConnection::GetPacketType':'7f1ea0f0ff4ef87bb421f7a86f108f0d07d791b17be30caceacb61bc21d87d14',
}


def generate():
    select(PINS,'Parser.inc')
    select(CLIENT,'Send.inc')


def select(pins,output_name):
    path=ROOT/'upstream/rodecomp/Source/Network/Connection/Connection.cpp'
    source=Parser(CPP).parse(path.read_bytes()).root_node
    selected={}
    for node in source.named_children:
        if node.type!='function_definition': continue
        decl=node.child_by_field_name('declarator')
        if not decl: continue
        name=decl.child_by_field_name('declarator')
        if not name or name.text.decode() not in pins: continue
        key=name.text.decode()
        if key in selected or sha256(node.text).hexdigest()!=pins[key]:
            raise ValueError(f'Parser drift: {key} at {node.start_point}')
        selected[key]=node.text
    if selected.keys()!=pins.keys(): raise ValueError('Missing packet parser entry')
    output=b'\n'.join(selected.values())+b'\n'
    _parse(output)
    target=ROOT/'build/gateway'/output_name
    target.parent.mkdir(exist_ok=True,parents=True)
    target.write_bytes(output)


if __name__=='__main__': generate()
