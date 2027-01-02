// Creates an account on the game server. rAthena makes one when somebody logs in as name_M or name_F
// and its setting new_account is on, so this is one login over the game's own connection.
import {Stream} from './stream.js';

const LOGIN=0x64, ACCEPTED=0xac4, REFUSED=0x83e, WAIT=15000;
// The answers of rAthena's login server.
const REASONS={0:'This server does not let players create accounts here.',1:'This name is already taken. Choose another one.',
    3:'Many accounts are being created right now. Try again in a few seconds.'};

// What is wrong with the name or password, or ''. The login packet has room for 23 letters, two of them for _M or _F.
export function problem(name,password) {
    if (!/^[a-z\d_]{6,21}$/i.test(name)) return 'The name needs 6 to 21 letters or digits.';
    if (/_[mf]$/i.test(name)) return 'The name cannot end in _M or _F.';
    if (!/^[!-~]{6,23}$/.test(password)) return 'The password needs 6 to 23 letters, digits or signs, without spaces.';
    return '';
}

async function connect(relay) {
    if (!relay) {
        const answer=await fetch('/route/login');
        if (!answer.ok) throw new Error('The game server cannot be reached.');
        const stream=new Stream();
        stream.connect(await answer.text());
        return stream;
    }
    const {openTunnel,openRelay}=await import('./relay.js');
    const service=relay.server.startsWith('wss://') ? openTunnel(relay.server) : openRelay(relay), stream=new Stream(service);
    stream.connect(service.route('',6900,':6900'));
    return stream;
}

// relay: as in client.js. sex: 'M' or 'F'. Throws an Error with a text for the player.
export async function createAccount(relay,name,password,sex) {
    const packet=new Uint8Array(55), write=(text,at) => packet.set(new TextEncoder().encode(text),at);
    packet[0]=LOGIN;
    write(`${name}_${sex}`,6);
    write(password,30);
    const stream=await connect(relay), answer=new Uint8Array(6), end=performance.now()+WAIT;
    try {
        for (let sent=0,got=0;performance.now()<end;await new Promise(resolve => setTimeout(resolve,50))) {
            if (sent<packet.length) {
                const count=stream.write(packet.subarray(sent));
                if (typeof count==='number') sent+=count;
            }
            const count=stream.read(answer.subarray(got));
            if (typeof count==='number') got+=count;
            else if (count!=='would-block' && count!=='connecting') break;
            if (got<2) continue;
            const view=new DataView(answer.buffer), kind=view.getUint16(0,true);
            if (kind===ACCEPTED) return;
            if (kind!==REFUSED) throw new Error('The game server refused the connection. Try again later.');
            if (got===6) {
                const reason=view.getUint32(2,true);
                throw new Error(REASONS[reason] ?? `The game server refused the account (answer ${reason}).`);
            }
        }
    } finally { stream.close(); }
    throw new Error('The game server does not answer. Try again later.');
}
