"""Extract the native window manager lifetime and its portable dependencies."""
from hashlib import sha256

from audit import save
from sandbox import BUILD, ROOT, snapshot
from structural import CPP, Parser

# Dependencies with dynamic storage must outlive the window manager.
SOURCES = {
    'Contents/Messenger/MessengerMember.cpp': ('ea82a6af3a65c2eb54caafb757b97f9c46c837f157c701df90cc97f2c5c81475', 'fn_17213'),
    'UI/Window/FrameFocus.cpp': ('33df431849e915371762c58eaa2bb9f4fb51381184e95fe7bda3a44c7038ff07', 'fn_17198 fn_17202 fn_17255 fn_17232 fn_17158'),
    'UI/Window/InputFocus.cpp': ('a03a7931a4772006867031fa23c344b6b301312ff3280ed594eff0fcb1b327b4', 'fn_17256 fn_17257 fn_17258 fn_17259 fn_17197 fn_17260'),
    'UI/Window/WindowOrdering.cpp': ('2307cc2370396694e98a6548fd34edb5cc88c38696df222aba7daac687db313b', 'fn_17184 fn_17190'),
    'UI/Window/WindowRegistration.cpp': ('4da019afe155a007686b387d83a314e9eaa5eac91bec00cb6e564a2fabc8c965', 'fn_17120 fn_17231 fn_17236 fn_17125 fn_17171 fn_17129'),
    'Contents/Configuration/ServiceConfiguration.cpp': ('310c72927a90820a022cd688ed7892caabc46abba1ec926cf21910f31c302dda', 'gl_24542'),
    'Contents/Configuration/ServiceOptions.cpp': ('03d6d9bcb81405c76682ae2720de8549fee0cf10dba5f1d790abd8e7a5f69a4c', 'gl_24579 fn_06318'),
    'UI/Window/UIWindow.cpp': ('029b8ca0ec98481480b370157bb51fbeacb685a9388740a18ab586f5212ca71b', 'Parent fn_16953 fn_16960 fn_16969 fn_16981 fn_16983 fn_16995 fn_16996 fn_16984'),
    'UI/Lists/UIDropDownBox.cpp': ('e1da454546bd64a25c53d601f6d1a98e4016b517b8e9794bfab328527206ad6d', 'fn_14416'),
    'UI/Window/UIWindowMgr.cpp': ('a193643389fe40721e2d05a31b21cd3320b302ee4cc6de7c798e3fa047594f38', 'gl_24525 gl_24366 fn_17262 fn_49182 fn_17086 fn_17233 fn_49128 fn_17099 fn_17179 fn_17209 fn_17192 fn_17225 fn_17126 fn_17285 fn_17268 fn_17144 fn_17180'),
    'UI/Window/WindowFrameUpdate.cpp': ('8fde44049e448312c3987d6b45f1bf77a145bcb7abd2a88b2ea946bd055fba71', 'fn_17168'),
    'UI/Party/MiniPartyUsableArea.cpp': ('c8c6019c436897b09d5de97ff70bdd7606ddfecaedecb2da821863808ed6b538', 'fn_07649'),
    'Archive/GPak.cpp': ('e643e4662f502e69434ae3e1ce7427240bc1073b2ce96d9022168319f77c165d', ''),
}


# Pack directives, private record helpers and the functions between them.
RANGES={'Archive/GPak.cpp':[(2482,2590)]}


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
            if text.startswith(b'void UIWindowMgr::Shutdown()'):
                # No COM objects may enter the worker. Never silently discard a
                # populated browser registry, even in an optimized build.
                poll=b'  this->DestroyBrowsers();\n'
                if text.count(poll)!=1: raise ValueError('Review browser cleanup in Shutdown')
                text=text.replace(poll,b'  if (!browsers.empty() || specialBrowser || activeBrowser) std::terminate();\n')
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
