import {Stream} from '/stream.mjs';
import create from '/parser.mjs';
const stream = new Stream();
const wasm = await create();
wasm.gameStream = stream;
const output = wasm._malloc(32);
postMessage('ready');
const pause = () => new Promise(resolve=>setTimeout(resolve,1));
self.onmessage = async ({data:{route,serial}}) => {
    try {
        wasm._stream_reset();
        const generation=stream.connect(route);
        const started=performance.now();
        let count=0, ticks=0, sent=false;
        while(performance.now()-started<5000) {
            ++ticks;
            if(!sent && stream.state==='open') {
                wasm.HEAPU8.set([serial,37],output);
                if(wasm._stream_send(output,2)!==2) throw Error('Send failed');
                sent=true;
            }
            const status=wasm._stream_receive();
            for(;;) {
                const size=wasm._stream_packet(output,32);
                if(!size) break;
                if(size!==6 || wasm.HEAPU8[output+5]!==serial) throw Error('Order or generation mismatch');
                ++count;
            }
            if(status===-2) {
                const terminal=stream.poll();
                if(!terminal || terminal.generation!==generation || stream.poll()!==null) throw Error('Terminal delivery');
                postMessage({count,generation,ticks,terminal:terminal.state}); return;
            }
            if(status < -2) throw Error('Transport failure');
            await pause();
        }
        throw Error('Stream deadline');
    } catch (error) {postMessage({error:error.message});}
};
