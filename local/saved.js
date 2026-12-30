// Keeps downloaded parts of the game's files in the browser's private file storage, for the next visit.
// "data" holds the parts one after another. "index" has a line for each: key, place, length, check.
const FOLDER='game-files';

// For the page: how much is saved, in bytes.
export async function savedSize() {
    try {
        const folder=await (await navigator.storage.getDirectory()).getDirectoryHandle(FOLDER);
        return (await (await folder.getFileHandle('data')).getFile()).size;
    } catch { return 0; }
}

// Fails while another tab plays with these files.
export async function deleteSaved() {
    await (await navigator.storage.getDirectory()).removeEntry(FOLDER,{recursive:true});
}

function check(bytes) {
    const words=new Uint32Array(bytes.buffer,0,bytes.length>>2);
    let sum=bytes.length;
    for (let i=0;i<words.length;++i) sum=Math.imul(sum^words[i],0x01000193);
    for (let i=words.length*4;i<bytes.length;++i) sum=Math.imul(sum^bytes[i],0x01000193);
    return sum>>>0;
}

// For the game's worker. live(key) tells whether the server still has that file. Returns null when
// nothing can be saved: in some private windows, or while another tab has the files open.
export async function openSaved(live) {
    let data, index;
    try {
        const folder=await (await navigator.storage.getDirectory()).getDirectoryHandle(FOLDER,{create:true});
        const open=async name => (await folder.getFileHandle(name,{create:true})).createSyncAccessHandle();
        // A page that was just closed or reloaded may hold the files for a moment.
        for (let tries=0;!data;++tries) {
            try { data=await open('data'); }
            catch (error) {
                if (tries===15) throw error;
                await new Promise(resolve => setTimeout(resolve,100));
            }
        }
        index=await open('index');
    } catch { data?.close(); return null; }

    const parts=new Map(), size=data.getSize();
    let end=0, dead=0, written=0, full=false;
    const lines=new Uint8Array(index.getSize());
    index.read(lines,{at:0});
    for (const line of new TextDecoder().decode(lines).split('\n')) {
        const [key,...numbers]=line.split(' '), [at,length,sum]=numbers.map(Number);
        if (numbers.length!==3 || !(at+length<=size) || !Number.isInteger(sum)) continue;
        end=Math.max(end,at+length);
        if (live(key)) parts.set(key,{at,length,sum}); else dead+=length;
    }
    const line=(key,{at,length,sum}) => `${key} ${at} ${length} ${sum}\n`;
    function note(text) {
        const bytes=new TextEncoder().encode(text);
        if (index.write(bytes,{at:written})!==bytes.length) throw new Error('storage is full');
        written+=bytes.length;
    }
    // Drop the parts of replaced files once they fill a quarter of the space. If the browser stops
    // in the middle, the index is empty and everything is downloaded again.
    const compact=dead*4>end;
    index.truncate(0); index.flush();
    if (compact) {
        end=0;
        for (const part of [...parts.values()].sort((a,b) => a.at-b.at)) {
            const bytes=new Uint8Array(part.length);
            data.read(bytes,{at:part.at}); data.write(bytes,{at:end});
            part.at=end; end+=part.length;
        }
        data.truncate(end); data.flush();
    }
    try { note(Array.from(parts,([key,part]) => line(key,part)).join('')); index.flush(); }
    catch { full=true; }

    return {
        has:key => parts.has(key),
        // The part's bytes, or null when they are missing or damaged.
        get(key) {
            const part=parts.get(key);
            if (!part) return null;
            const bytes=new Uint8Array(part.length);
            if (data.read(bytes,{at:part.at})===part.length && check(bytes)===part.sum) return bytes;
            parts.delete(key);
            return null;
        },
        // Saves [key, bytes] pairs. Returns false when the browser has no room for them.
        put(pairs) {
            if (full) return false;
            const added=[];
            let at=end;
            try {
                for (const [key,bytes] of pairs) {
                    if (data.write(bytes,{at})!==bytes.length) throw new Error('storage is full');
                    added.push([key,{at,length:bytes.length,sum:check(bytes)}]);
                    at+=bytes.length;
                }
                data.flush();
                note(added.map(([key,part]) => line(key,part)).join(''));
                index.flush();
            } catch { full=true; return false; }
            end=at;
            for (const [key,part] of added) parts.set(key,part);
            return true;
        }
    };
}
