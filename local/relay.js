// Ways to reach a game server without this page's own gateway, each as the service of a Stream.

// address: a Cloudflare Tunnel, such as wss://play.example.com, whose paths /login, /character and /map lead to the
// three servers. The tunnel passes the game's bytes on unchanged.
export function openTunnel(address) {
    const paths=new Map();
    let character='';
    return {
        protocol:'', plain:true,
        url:route => address+paths.get(route),
        // The addresses that the servers name are private. The login server names the character server first, and the
        // player can return to it from the map.
        route(named,port,override) {
            const login=override.split(':')[1]==='6900', wanted=`${named}:${port}`;
            if (login) character=''; else character||=wanted;
            const route=crypto.randomUUID().replaceAll('-','');
            paths.clear(); // There is one connection at a time.
            paths.set(route,login ? '/login' : wanted===character ? '/character' : '/map');
            return route;
        }
    };
}

// Reaches the game server through a relay (see the folder relay), as the service of a Stream.
// The relay sends a signed pass for each server that the game server names, before the game reads that name.

// address: the relay, such as wss://relay.example.com. server: the login server, such as ro.example.com or 1.2.3.4:6900.
export function openRelay({address,server}) {
    const passes=new Map(), paths=new Map();
    return {
        protocol:'rodecomp.relay.v1',
        url:route => address+paths.get(route),
        text(message) { const {address:named,pass}=JSON.parse(message); passes.set(named,pass); },
        // The client takes only 32 characters as a route, so a route stands for the real path. Returns '' without a pass.
        route(named,port,override) {
            // The account server's other fields are unset; its built-in address text names port 6900.
            const login=override.split(':')[1]==='6900', pass=passes.get(`${named}:${port}`);
            if (!login && !pass) return '';
            const route=crypto.randomUUID().replaceAll('-','');
            paths.clear(); // There is one connection at a time.
            paths.set(route,login ? `/v1/login?server=${encodeURIComponent(server)}` : `/v1/pass/${pass}`);
            return route;
        }
    };
}
