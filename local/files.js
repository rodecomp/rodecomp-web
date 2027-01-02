// A read-only filesystem over the client's files. The client opens files synchronously,
// so each one is read whole, by a blocking call, when first opened.
const ENOENT=44, EROFS=69;

export function fetchSync(url) {
    const request=new XMLHttpRequest();
    request.open('GET',url,false);
    request.responseType='arraybuffer';
    request.send();
    if (request.status!==200) throw new Error(`${url}: HTTP ${request.status}`);
    return new Uint8Array(request.response);
}

// The font without the tables that only font editors use (TSI0 and so on). Browsers refuse a font in which one is
// empty, as in NanumGothic. Takes their entries out of the font's list of tables, in place.
export function playableFont(bytes) {
    const view=new DataView(bytes.buffer,bytes.byteOffset,bytes.byteLength), count=view.getUint16(4);
    let kept=0;
    for (let i=0;i<count;i++) {
        const at=12+i*16;
        if (String.fromCharCode(...bytes.subarray(at,at+3))==='TSI') continue;
        bytes.copyWithin(12+kept++*16,at,at+16);
    }
    view.setUint16(4,kept);
    return bytes;
}

// Reads files from the loopback content server.
export function openServer(base) {
    return {index:JSON.parse(new TextDecoder().decode(fetchSync(base+'/index'))),
        read:(root,path) => fetchSync(`${base}/${root}/${path.split('/').map(encodeURIComponent).join('/')}`)};
}

// entries: [lower-case path, size]. read returns one file's bytes.
export function contentFs(FS,entries,read) {
    const tree=new Map(), folders=new Map([['',tree]]);
    function place(path,item) {
        const cut=path.lastIndexOf('/'), parent=path.slice(0,Math.max(cut,0));
        let folder=folders.get(parent);
        if (!folder) { folders.set(parent,folder=new Map()); place(parent,folder); }
        folder.set(path.slice(cut+1),item);
    }
    for (const [path,size] of entries) place(path,{path,size});
    const denied=() => { throw new FS.ErrnoError(EROFS); };
    function create(parent,name,item) {
        const directory=item instanceof Map;
        const node=FS.createNode(parent,name,directory ? 0o40555 : 0o100444,0);
        node.item=item; node.node_ops=node_ops; node.stream_ops=directory ? {} : stream_ops;
        return node;
    }
    const node_ops={
        getattr(node) {
            const size=node.item instanceof Map ? 4096 : node.item.size, time=new Date(0);
            return {dev:1,ino:node.id,mode:node.mode,nlink:1,uid:0,gid:0,rdev:0,size,
                atime:time,mtime:time,ctime:time,blksize:4096,blocks:Math.ceil(size/4096)};
        },
        lookup(parent,name) {
            const item=parent.item.get(name.toLowerCase());
            if (!item) throw new FS.ErrnoError(ENOENT);
            return create(parent,name,item);
        },
        readdir:node => ['.','..',...node.item.keys()],
        setattr:denied, mknod:denied, rename:denied, unlink:denied, rmdir:denied, symlink:denied
    };
    const stream_ops={
        open(stream) {
            const {node}=stream;
            node.users=(node.users ?? 0)+1;
            if (node.bytes) return;
            node.bytes=read(node.item.path);
        },
        close({node}) { if (--node.users===0) node.bytes=null; },
        read({node},buffer,offset,length,position) {
            const part=node.bytes.subarray(position,position+length);
            buffer.set(part,offset);
            return part.length;
        },
        llseek(stream,offset,whence) {
            const position=offset+(whence===1 ? stream.position : whence===2 ? stream.node.item.size : 0);
            if (position<0) throw new FS.ErrnoError(28);
            return position;
        }
    };
    return {mount:() => create(null,'/',tree)};
}
