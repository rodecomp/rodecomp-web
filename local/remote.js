// Reads the server's client folder (local/data.py) part by part, for players without one of their own.
// local/folder.js decodes the archives from it as it does for a selected folder.
import {openSaved} from './saved.js';

// The most one request may ask for; local/data.py refuses more.
const LARGEST=4<<20, PARTS=256;
const TEXT=/\.(lub|lua|txt|xml|csv|json|ini|toml)$/;
// Without saving, this many bytes stay in memory.
const HELD=128<<20;
const korean=new TextDecoder('euc-kr');

function refuse(status) {
    throw new Error(status===409 ? 'The game files were updated. Reload the page to continue.' : `The server did not send the game files (HTTP ${status}).`);
}

// report({done,total}) while the first files arrive, report({bytes}) before a download in the game,
// and report({full:true}) once when the browser has no more room.
// source: the address of the files, such as /data/. save: whether to keep them in the browser for the next visit.
export async function openRemote(report,source,save=true) {
    const answer=await fetch(source+'index');
    if (!answer.ok) refuse(answer.status);
    const listing=await answer.json(), tags=new Set(listing.map(([,,tag]) => tag));
    const saved=save ? await openSaved(key => tags.has(key.split('.')[0])) : null;
    const held=new Map();
    let holding=0, full=false;

    const has=key => held.has(key) || !!saved?.has(key);
    function keep(pairs) {
        if (saved?.put(pairs)) return;
        if (saved && !full) { full=true; report({full}); }
        for (const [key,bytes] of pairs) { held.set(key,bytes); holding+=bytes.length; }
        for (const [key,bytes] of held) {
            if (holding<=HELD) break;
            held.delete(key); holding-=bytes.length;
        }
    }

    // A range as the parts it is stored and requested in.
    function split({tag,text},start,end) {
        const parts=[];
        for (let at=start;at<end;at+=LARGEST) {
            const length=Math.min(LARGEST,end-at);
            parts.push({key:`${tag}.${at.toString(36)}.${length.toString(36)}`,length,text});
        }
        return parts;
    }
    // The missing parts in groups of one request each. Only text is worth compressing, so it goes apart.
    function requests(parts) {
        const groups=[], open={}, wanted=new Map(parts.filter(({key}) => !has(key)).map(part => [part.key,part]));
        for (const part of wanted.values()) {
            let group=open[part.text];
            if (!group || group.length===PARTS || group.size+part.length>LARGEST) {
                groups.push(group=open[part.text]=[]);
                group.size=0;
            }
            group.push(part); group.size+=part.length;
        }
        return groups;
    }
    const address=group => source+group.map(({key}) => key).join(',');
    function arrived(group,bytes) {
        if (bytes.length!==group.size) throw new Error('The download of the game files was cut off.');
        let at=0;
        const pairs=group.map(({key,length}) => [key,bytes.slice(at,at+=length)]);
        keep(pairs);
        return pairs;
    }

    // The game opens files synchronously, so a download in the game blocks its worker.
    function downloadNow(group) {
        report({bytes:group.size});
        for (let tries=1;;++tries) {
            try {
                const request=new XMLHttpRequest();
                request.open('GET',address(group),false);
                request.responseType='arraybuffer';
                request.send();
                if (request.status!==200) refuse(request.status);
                return arrived(group,new Uint8Array(request.response));
            } catch (error) {
                if (tries===4 || error.message.includes('Reload')) throw error;
                // A worker without shared memory has no other way to wait.
                for (const until=performance.now()+tries*500;performance.now()<until;);
            }
        }
    }
    const downloadAll=parts => { for (const group of requests(parts)) downloadNow(group); };

    function read(file,start,end) {
        const bytes=split(file,start,end).map(part => held.get(part.key) ?? saved?.get(part.key) ??
            downloadNow(Object.assign([part],{size:part.length}))[0][1]);
        if (bytes.length===1) return bytes[0];
        const whole=new Uint8Array(end-start);
        let at=0;
        for (const part of bytes) { whole.set(part,at); at+=part.length; }
        return whole;
    }

    const files=listing.map(([path,size,tag]) => {
        const file={size,tag,text:TEXT.test(path)};
        file.read=(start,end) => read(file,start,end);
        return [path,file];
    });

    return {files,saving:!!saved,
        // Downloads what every start needs, several requests at a time. names: local/startup.json.
        async prepare(folder,names) {
            const groups=requests(names.flatMap(name => parts(folder,name)));
            const total=groups.reduce((sum,group) => sum+group.size,0);
            let done=0;
            report({done,total});
            const next=async () => {
                for (let group;(group=groups.shift());) {
                    for (let tries=1;;++tries) {
                        let now=0;
                        try {
                            const answer=await fetch(address(group));
                            if (!answer.ok) refuse(answer.status);
                            const bytes=new Uint8Array(group.size);
                            for (const reader=answer.body.getReader();;) {
                                const {value,done:last}=await reader.read();
                                if (last) break;
                                if (now+value.length>bytes.length) throw new Error('The server sent too much.');
                                bytes.set(value,now); now+=value.length; done+=value.length;
                                report({done,total});
                            }
                            arrived(group,now===bytes.length ? bytes : bytes.subarray(0,now));
                            break;
                        } catch (error) {
                            done-=now;
                            if (tries===4 || error.message.includes('Reload')) throw error;
                            await new Promise(resolve => setTimeout(resolve,tries*500));
                        }
                    }
                }
            };
            await Promise.all([next(),next(),next(),next()]);
        },
        // Before the game reads this file: download what it will ask for next in the same request.
        // Wrong guesses only cost time, because every read still finds its own file.
        expect(folder,path) {
            const [,name,kind]=/^(.*)\.(\w+)$/.exec(path) ?? [];
            if (kind==='rsw') return map(folder,path,name);
            const here=parts(folder,path);
            if (here.every(({key}) => has(key))) return;
            if (kind==='act') downloadAll([...here,...parts(folder,name+'.spr')]);
            // The 32 pictures of moving water.
            else if (/\/water\d{3}$/.test(name)) downloadAll(Array.from({length:32},(_,i) =>
                parts(folder,name.slice(0,-2)+String(i).padStart(2,'0')+'.'+kind)).flat());
        }
    };

    function parts(folder,path) {
        const place=folder.place(path);
        return place ? split(...place) : [];
    }
    function mentioned(bytes,prefix,kinds) {
        const found=korean.decode(bytes).match(new RegExp(`[^\\x00-\\x1f\\ufffd]+\\.(?:${kinds})`,'gi')) ?? [];
        return found.map(name => prefix+name.replaceAll('\\','/').toLowerCase());
    }
    // A map names its models, and its ground and models name their pictures.
    function map(folder,path,name) {
        downloadAll([path,name+'.gnd',name+'.gat'].flatMap(file => parts(folder,file)));
        const models=mentioned(folder.find(path),'data/model/','rsm2?').filter(folder.place);
        downloadAll(models.flatMap(file => parts(folder,file)));
        const pictures=new Set();
        for (const model of new Set(models)) for (const file of mentioned(folder.find(model),'data/texture/','bmp|tga|jpg|png')) pictures.add(file);
        // The ground starts with its pictures' names, in fields of one length that may hold old bytes after the name.
        if (folder.place(name+'.gnd')) {
            const ground=folder.find(name+'.gnd'), view=new DataView(ground.buffer,ground.byteOffset,ground.length);
            const count=view.getUint32(18,true), length=view.getUint32(22,true);
            for (let i=0,at=26;i<count && at+length<=ground.length;++i,at+=length) {
                const field=ground.subarray(at,at+length), end=field.indexOf(0);
                pictures.add('data/texture/'+korean.decode(end<0 ? field : field.subarray(0,end)).replaceAll('\\','/').toLowerCase());
            }
        }
        downloadAll([...pictures].flatMap(file => parts(folder,file)));
    }
}
