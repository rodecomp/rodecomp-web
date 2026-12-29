"""Extract the native window manager lifetime and its portable dependencies."""
from hashlib import sha256

from audit import save
from sandbox import BUILD, ROOT, snapshot
from structural import CPP, Parser

# Dependencies with dynamic storage must outlive the window manager.
SOURCES = {
    'Contents/Messenger/MessengerMember.cpp': ('9c6ef8ec970e4aa3fea81bf21fd64b9cd530a6cd96dc76af533430897a8a711d', 'fn_17213 fn_17262'),
    'UI/Buttons/UITextButton.cpp': ('b94a1258bfe91dc60564ffef48f88a0a8d3f2e42787162ee61baf5661e6e600c', 'fn_17125'),
    'UI/Window/FrameFocus.cpp': ('c68a17d90598a9ccca82124b33216023ce2cdf5cb6be0c62a90294dcdeece912', 'fn_17198 fn_17202 fn_17255 fn_17232 fn_17158'),
    'UI/Window/InputFocus.cpp': ('4b58e2b5f8df2af66812deb9570b12c88a2b813947a88c4e4929e37694637771', 'fn_17256 fn_17257 fn_17258 fn_17259 fn_17197 fn_17260'),
    'UI/Window/WindowOrdering.cpp': ('743375931da1107d64fc95ccf679ff500b28f0f895528ff765ae7129e93b1b18', 'fn_17184 fn_17190'),
    'UI/Window/WindowRegistration.cpp': ('a5e0e302564e244549716fe490aeef071869dc2ad8f7b141be34a72da2f19a04', 'fn_17120 fn_17231 fn_17236'),
    'Contents/Configuration/ServiceConfiguration.cpp': ('1df0364afabc6cb77593dde068e14ec003654ca980c407d61da33f9e0490315a', 'gl_24542'),
    'Contents/Configuration/ServiceOptions.cpp': ('4d9dd6a39d7b0c84c380ee6295f03732207e85afb952e07ed2eecc76695c56e5', 'gl_24579 fn_06318'),
    'UI/Window/UIWindow.cpp': ('b003d75355c56d7659b575b6edd0ed5cd5e1c1ef993062574ac339c8778244a7', 'Parent fn_16953 fn_16960 fn_16969 fn_16981 fn_16983 fn_16995 fn_16996 fn_16984'),
    'UI/Window/WindowMouseHit.cpp': ('59fad357460fc095491cf65c084aecae0d98dabea240fcd4d50a105c008918b4', 'fn_17168 fn_17171'),
    'UI/Lists/UIDropDownBox.cpp': ('49c9b93b947516f59a54e2a9d4d24b3c82fde6b8702c763d91c4457aad75649a', 'fn_14416'),
    'UI/Window/WindowRetirement.cpp': ('8b3c8efd10891a2445d2380736d446a195fa829798e03670921ddecbcfa89de4', 'fn_17237'),
    'UI/Window/UIWindowMgr.cpp': ('011c33b1cb3e56ba1b2b6125c4b4a839bcfa00d982caecf55b606410c74b8081', 'gl_24525 gl_24366 fn_17086 fn_07649 fn_17233 fn_17099 fn_17179 fn_17209 fn_09589 fn_17129 fn_17192 fn_17225 fn_17126 fn_17285 fn_17268 fn_17144 fn_17180'),
}


# Pack directives, private record helpers and the functions between them.
RANGES={'UI/Window/UIWindowMgr.cpp':[(1441,1511),(1527,1557),(2177,2188)]}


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
            if node.type != kind or node.has_error:
                raise ValueError(f'{relative}: invalid {key} at {node.start_point}: {node.type}')
            text=node.text
            if text.startswith(b'void UIWindowMgr::Shutdown()'):
                # No COM objects may enter the worker. Never silently discard a
                # populated browser registry, even in an optimized build.
                first=text.index(b'  for (std::map<HWND, CWebBrowser*>')
                last=text.index(b'  for (auto entry = this->overlays',first)
                text=text[:first]+b'  if (!browsers.empty() || specialBrowser || activeBrowser) std::terminate();\n'+text[last:]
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
