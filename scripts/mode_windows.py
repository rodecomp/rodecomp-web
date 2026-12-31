"""Extract the native window manager lifetime and its portable dependencies."""
from hashlib import sha256

from audit import save
from sandbox import BUILD, ROOT, snapshot
from structural import CPP, Parser

# Dependencies with dynamic storage must outlive the window manager.
SOURCES = {
    'Contents/Messenger/MessengerMember.cpp': ('caf3de0fbbbfc75c04969f703c30cc24281614b61d0ae8fcef43c4c8e0786432', 'fn_17213'),
    'UI/Window/FrameFocus.cpp': ('06db7e70a3f34b7c6c29e2c4906fa44ffba5f9cfa06d5788b14f3aeccd9ef4cc', 'fn_17198 fn_17202 fn_17255 fn_17232 fn_17158'),
    'UI/Window/InputFocus.cpp': ('6a82c0e93075dc4081f1aadf0dc00e1794b0e5de94dbcce572cbc7300deb3bb4', 'fn_17256 fn_17257 fn_17258 fn_17259 fn_17197 fn_17260'),
    'UI/Window/WindowOrdering.cpp': ('ea5f050d7b09ddd6b5ee1b6a027f3f214a237a6567e0f962b5781efabddb0ff6', 'fn_17184 fn_17190'),
    'UI/Window/WindowRegistration.cpp': ('b2205e84458d91afb222dfaa525187cfc15be986f38e0c8ce486bf998af3e4e7', 'fn_17120 fn_17231 fn_17236 fn_17125 fn_17171 fn_17129'),
    'Contents/Configuration/ServiceConfiguration.cpp': ('7ace0e92523942c1e61d6629a8f7dc3b987de1dd6c26a395f2777281c177b550', 'gl_24542'),
    'Contents/Configuration/ServiceOptions.cpp': ('861375fbc15ccadd80fa82949592f6695086ef02d78e109dcacfca9222c5caa7', 'gl_24579 fn_06318'),
    'UI/Window/UIWindow.cpp': ('62028341a60a10ab4561ae6aff9974fe34d5f2fcf54dfb7083618741059c4d94', 'Parent fn_16953 fn_16960 fn_16969 fn_16981 fn_16983 fn_16995 fn_16996 fn_16984'),
    'UI/Lists/UIDropDownBox.cpp': ('c7cbf6f9ffab4fc8c332409ecca6175a2efb9281446a75e6dca82a8735679c7c', 'fn_14416'),
    'UI/Window/UIWindowMgr.cpp': ('b9cd1dc552cba9d9fbcdc201e4a8774051cb0917ae1a27737375aee1025c78f5', 'gl_24525 gl_24366 fn_17262 fn_49182 fn_17086 fn_17233 fn_49128 fn_17099 fn_17179 fn_17209 fn_17192 fn_17225 fn_17126 fn_17285 fn_17268 fn_17144 fn_17180'),
    'UI/Window/WindowFrameUpdate.cpp': ('6aa48c65d805db6f27e792b19af379559faa1560951048dfe41645312f4e19d5', 'fn_17168'),
    'UI/Party/MiniPartyUsableArea.cpp': ('1a180c5a9dbe4bedf0d164899a4c04679fd321fb127b33d801eca95cd6b822f0', 'fn_07649'),
    'Archive/GPak.cpp': ('997b991dd0a17829917f9d0e0ad7b70d5f3e62ab9f1bc5047333eb1570abe0c4', ''),
}


# Pack directives, private record helpers and the functions between them.
RANGES={'Archive/GPak.cpp':[(2463,2571)]}


def main():
    pins = snapshot()
    root = ROOT/'upstream/rodecomp/Source'
    parser = Parser(CPP)
    chunks = []
    origins = {}
    for relative, (digest, keys) in SOURCES.items():
        data = (root/relative).read_bytes()
        if sha256(data).hexdigest() != digest:
            raise ValueError(f'Review changed window dependency: {relative}')
        nodes = parser.parse(data).root_node.named_children
        lines=data.splitlines(keepends=True)
        for first,last in RANGES.get(relative,()):
            chunks.append(b''.join(lines[first-1:last]))
        for key in keys.split():
            kind = 'declaration' if key.startswith('gl_') else 'function_definition'
            if key == 'Parent':
                node, = [n for n in nodes if n.type == kind and n.text.startswith(b'UIWindow* UIWindow::Parent() const')]
            else:
                prefix = '// GLOBAL: ' if kind == 'declaration' else '// FUNCTION: '
                marker = (prefix + key).encode()
                node, = [b for a, b in zip(nodes, nodes[1:]) if a.type == 'comment' and a.text == marker]
            if node.type not in (kind,'template_declaration') or node.has_error:
                raise ValueError(f'{relative}: invalid {key} at {node.start_point}: {node.type}')
            text=node.text
            if text.startswith(b'void UIWindowMgr::DestroyAllWindows()'):
                # No COM objects may enter the worker. Never silently discard a
                # populated browser registry, even in an optimized build.
                poll=b'  this->DestroyBrowsers();\n'
                if text.count(poll)!=1: raise ValueError('Review browser cleanup in DestroyAllWindows')
                text=text.replace(poll,b'  if (!browsers.empty() || sharedBrowser || activeBrowser) std::terminate();\n')
            chunks.append(text)
            origins[key] = dict(source=relative, original=[node.start_byte, node.end_byte], sha256=sha256(node.text).hexdigest())

    # Keep CWebBrowser incomplete: a desktop browser allocation must fail compilation.
    if snapshot() != pins:
        raise RuntimeError('Source drift')
    out = BUILD/'modes'
    out.mkdir(parents=True, exist_ok=True)
    (out/'WindowLifetime.inc').write_bytes(b'\n'.join(chunks) + b'\n')
    save(out/'window-origins.json', dict(inputs=pins, definitions=origins))


if __name__ == '__main__':
    main()
