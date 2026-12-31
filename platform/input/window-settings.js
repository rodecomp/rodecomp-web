const limit=2048;
export const storageKey='rodecomp.windowSettings.v1';

// Entries are byte-exact native DWORDs, 32-byte shortcut descriptions and, under the key FILE, a plugin's small file.
const largest=16384, fits=(key,size) => key==='FILE' ? size>0 && size<=largest : size===(key.startsWith('SITEM') ? 32 : 4);
export function windowSettings(raw, persist) {
    const entries=new Map(), paths=new Set();
    let dirty=false;
    function write(path,key,bytes) {
        if (typeof path!=='string' || typeof key!=='string' || !/^[a-f0-9]{2,960}$/.test(path) ||
            !/^[a-zA-Z0-9_.-]{1,256}$/.test(key) || !fits(key,bytes.length)) return false;
        const id=path+':'+key;
        if (!entries.has(id) && entries.size>=limit) return false;
        const copy=Uint8Array.from(bytes);
        entries.set(id,copy); paths.add(path); dirty=true;
        return true;
    }
    if (typeof raw==='string' && raw.length<=3*1024*1024) {
        try {
            const rows=JSON.parse(raw);
            if (Array.isArray(rows) && rows.length<=limit) for (const row of rows) {
                if (!Array.isArray(row) || row.length!==3) continue;
                const [path,key,bytes]=row;
                if (Array.isArray(bytes) && bytes.length<=largest && bytes.every(b=>Number.isInteger(b)&&b>=0&&b<=255)) write(path,key,bytes);
            }
        } catch { entries.clear(); paths.clear(); }
    }
    dirty=false;
    return {write,has:path=>paths.has(path),read:(path,key)=>entries.get(path+':'+key),
        flush() {
            if (!dirty) return;
            persist(JSON.stringify(Array.from(entries,([id,bytes])=>[...id.split(':'),Array.from(bytes)])));
            dirty=false;
        }};
}
