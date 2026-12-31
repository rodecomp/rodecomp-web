// Reads a client folder: one the player selected, without sending it anywhere, or the server's through
// local/remote.js. The same rules as local/content.py: later archives win, and the desktop plugins'
// file choices apply.
import createArchive from './archive.mjs';

export const FOLDERS=['system','systemen','ai','data','bgm','customui'];
const SEALED=0x80;
const korean=new TextDecoder('euc-kr',{fatal:true}), utf8=new TextDecoder();

// The client's own rule: CP949, else one character per byte.
function decode(bytes) {
    try { return korean.decode(bytes); }
    catch { return Array.from(bytes,byte => String.fromCharCode(byte)).join(''); }
}

// The value of each [settings.<name>] table in a plugin manifest.
function settings(text) {
    const result=new Map();
    let name=null;
    for (const line of text.split(/\r?\n/)) {
        const section=/^\s*\[(.+?)\]/.exec(line);
        if (section) { name=/^settings\.(\w+)$/.exec(section[1])?.[1]; continue; }
        const value=/^\s*value\s*=\s*("(?:[^"\\]|\\.)*")/.exec(line);
        if (name && value) result.set(name,JSON.parse(value[1]));
    }
    return result;
}

// files: [path inside the folder, File or {size,read(start,end)}]. replaced: local/replaced.json.
export async function openFolder(files,replaced) {
    const module=await createArchive(), reader=new FileReaderSync();
    const all=new Map(files.map(([path,file]) => [path.toLowerCase(),file]));
    const archive=new Map(), loose=new Map(), listed=[];
    const bytes=(file,start=0,end=file.size) => file.read ? file.read(start,end) : new Uint8Array(reader.readAsArrayBuffer(file.slice(start,end)));
    const text=path => all.has(path) ? utf8.decode(bytes(all.get(path))) : null;

    // Copies the inputs in, runs one call and returns its output, or null when it failed.
    function call(name,size,inputs,run) {
        const pointers=[...inputs.map(input => input.length),size].map(length => module._malloc(length || 1));
        try {
            if (pointers.includes(0)) throw new Error(`${name}: too large`);
            inputs.forEach((input,i) => module.HEAPU8.set(input,pointers[i]));
            if (!run(...pointers)) return null;
            return module.HEAPU8.slice(pointers.at(-1),pointers.at(-1)+size);
        } catch (error) {
            throw typeof error==='number' ? new Error(`${name}: decoder failed`) : error;
        } finally { for (const pointer of pointers) module._free(pointer); }
    }

    function index(path) {
        const file=all.get(path.toLowerCase());
        if (!file) throw new Error(`${path} is listed in DATA.INI but is not in this folder`);
        const header=bytes(file,0,46), view=new DataView(header.buffer);
        if (header.length<46 || utf8.decode(header.subarray(0,14))!=='Event Horizon\0' || view.getUint32(42,true)!==0x300)
            throw new Error(`${path}: unsupported archive`);
        const offset=46+Number(view.getBigUint64(30,true)), count=view.getUint32(38,true);
        const lengths=new DataView(bytes(file,offset,offset+12).buffer);
        const extra=lengths.getUint32(0,true), packed=lengths.getUint32(4,true), size=lengths.getUint32(8,true);
        const start=offset+12, source=bytes(file,start,start+packed), block=bytes(file,start+packed,start+packed+extra);
        const table=call(path,size,[source],(input,output) => module._pak_inflate(input,packed,output,size));
        if (!table) throw new Error(`${path}: damaged index`);
        let id;
        call(path,0,[block],input => { id=module._pak_open(input,extra); return true; });
        const records=new DataView(table.buffer), pack={file,id,table,records}, entries=[];
        // Decoding the names together, one per line, is much faster than one by one.
        const lines=new Uint8Array(table.length);
        let length=0;
        for (let i=0,at=0;i<count;++i) {
            const start=length;
            let end=at;
            for (let byte;(byte=table[end]);++end) lines[length++]=byte;
            const flags=table[end+13], decoded=records.getUint32(end+9,true);
            // Folder records have neither flag and no data.
            if (flags&(1|SEALED) || (!flags && decoded)) { lines[length++]=10; entries.push({pack,at,end,decoded}); }
            else length=start;
            at=end+22;
        }
        let names;
        try { names=korean.decode(lines.subarray(0,length)).split('\n'); }
        catch { names=entries.map(({at,end}) => decode(table.subarray(at,end))); }
        names=names.map(name => name.replaceAll('\\','/').toLowerCase());
        entries.forEach((entry,i) => archive.set(names[i],entry));
        listed.push([lines.subarray(0,length),names]);
    }

    // The client asks Windows for files by CP949 bytes, which Windows reads in its own code page. Translations store
    // their Korean folders under the names that gives. The archives hold the bytes: they tell which name is meant.
    function restoreNames() {
        const strange=part => /[^\0-\x7f]/.test(part) && !/[가-힣]/.test(part), wanted=new Set([...loose.keys()].flatMap(path => path.split('/').filter(strange)));
        if (!wanted.size) return;
        const meant=new Map();
        for (const [bytes,names] of listed) for (const page of ['utf-8','windows-1252']) {
            new TextDecoder(page).decode(bytes).split('\n').forEach((name,i) => {
                if (!strange(name)) return;
                const parts=names[i].split('/');
                name.replaceAll('\\','/').toLowerCase().split('/').forEach((part,at) => { if (wanted.has(part)) meant.set(part,parts[at]); });
            });
        }
        for (const [path,file] of [...loose]) {
            const real=path.split('/').map(part => meant.get(part) ?? part).join('/');
            if (real!==path) { loose.delete(path); loose.set(real,file); }
        }
    }

    const list=text('data.ini');
    if (list===null) throw new Error('This folder has no DATA.INI. Select the game client folder itself.');
    const order=[];
    for (const line of list.split(/\r?\n/)) {
        const found=/^\s*(\d+)\s*=\s*(.+?)\s*$/.exec(line);
        if (found) order.push([Number(found[1]),found[2].replaceAll('\\','/')]);
    }
    order.sort((a,b) => b[0]-a[0]);
    for (const [,path] of order) index(path);

    for (const [path,file] of all) if (path.includes('/') && FOLDERS.includes(path.split('/')[0])) loose.set(path,file);
    restoreNames();
    const disabled=(text('plugins/disabled.txt') ?? '').split(/\s+/);
    const plugin=name => disabled.includes(name) ? null : text(`plugins/${name.toLowerCase()}.toml`);
    if (plugin('ReadDataFolderFirst')!==null) for (const path of loose.keys()) archive.delete(path);
    for (const [setting,value] of settings(plugin('CustomPaths') ?? '')) {
        const wanted=value.replaceAll('\\','/').toLowerCase();
        if (!wanted || !replaced[setting]) continue;
        // Script names have no extension.
        const source=[wanted,wanted+'.lub',wanted+'.lua'].map(path => loose.get(path)).find(Boolean);
        if (!source) throw new Error(`CustomPaths ${setting}: ${wanted} is missing`);
        for (const path of replaced[setting]) { archive.delete(path); loose.set(path,source); }
    }

    // The [file,start,end] an entry's data is stored in.
    function stored({pack:{file,table,records},end}) {
        const offset=46+Number(records.getBigUint64(end+14,true));
        // Only encrypted entries need their padding.
        return [file,offset,offset+records.getUint32(end+(table[end+13]&~1 ? 5 : 1),true)];
    }
    // The same for a path, or null. The client also looks in the archives first.
    function place(path) {
        if (archive.has(path)) return stored(archive.get(path));
        const file=loose.get(path);
        return file ? [file,0,file.size] : null;
    }

    function read(root,path) {
        if (root==='loose') return bytes(loose.get(path));
        const entry=archive.get(path), {pack:{id,table,records},at,end,decoded}=entry;
        if (!decoded) return new Uint8Array();
        const data=bytes(...stored(entry)), flags=table[end+13];
        const name=table.slice(at,end).map(byte => byte>=65 && byte<=90 ? byte+32 : byte);
        const result=call(path,decoded,[data,name],(input,key,output) =>
            module._pak_extract(id,input,data.length,records.getUint32(end+1,true),flags,key,name.length,output,decoded));
        if (!result) throw new Error(`${path}: damaged entry`);
        return result;
    }
    return {read,place,find:path => read(archive.has(path) ? 'archive' : 'loose',path),index:{archive:Array.from(archive,([path,entry]) => [path,entry.decoded]),
        loose:Array.from(loose,([path,file]) => [path,file.size])}};
}
