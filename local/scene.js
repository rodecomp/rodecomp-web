// A small offline world for the dashboard's previews. It takes the place of the game connection
// (gateway/worker.mjs) and answers the client like a map server with packet version 20260219.
// south: how many cells below the character the monsters stand; the room has only one.
export const PLACES={town:{map:'prontera',x:156,y:180,south:3},field:{map:'pay_fild01',x:137,y:170,south:3},indoors:{map:'prt_in',x:61,y:55,south:1},login:null};

const PLAYER=2000000, SPEED=150, REACH=1;
const PC=0, MONSTER=5, NPC=6;
// Requests by packet number, with their size. The client sends each with one write.
const ENTER=0x436, READY=0x7d, TIME=0x360, MOVE=0x35f, ACT=0x437, NAME=0x368, CHAT=0xf3;
const now=() => Math.floor(performance.now());

// fields: [size, value] pairs, little-endian. A string takes `size` bytes.
function packet(...fields) {
    const bytes=new Uint8Array(fields.reduce((total,[size]) => total+size,0)), view=new DataView(bytes.buffer);
    let at=0;
    for (const [size,value] of fields) {
        if (typeof value==='string') bytes.set(new TextEncoder().encode(value).subarray(0,size),at);
        else if (value instanceof Uint8Array) bytes.set(value,at);
        else if (size===1) view.setUint8(at,value);
        else if (size===2) view.setUint16(at,value,true);
        else if (size===4) view.setUint32(at,value,true);
        else if (value) throw new Error('unsupported field');
        at+=size;
    }
    return bytes;
}
// Ten bits for each coordinate, then four for the direction.
const cell=(x,y,direction) => Uint8Array.of(x>>2,(x&3)<<6 | y>>4,(y&15)<<4 | direction);
const route=(a,b) => Uint8Array.of(a.x>>2,(a.x&3)<<6 | a.y>>4,(a.y&15)<<4 | b.x>>6,(b.x&63)<<2 | b.y>>8,b.y&255,0x88);

export class Scene {
    #place;
    #input=[];
    #state='closed';
    #generation=0;
    #units=new Map();
    #from; #to; #left=0; // The walk that began at #left.
    #attack=0;
    #talk=0;

    constructor(place) {
        this.#place=place;
        this.#from=this.#to=place;
        const add=(id,kind,job,name,dx,dy,more={}) => place && this.#units.set(id,{id,kind,job,name,x:place.x+dx,y:place.y+dy,hp:0,most:0,...more});
        add(2000001,PC,4,'Companion',-3,1,{party:'Preview party',guild:'Preview guild',font:4});
        add(110000001,NPC,86,'Guide',3,2);
        add(110000002,MONSTER,1002,'Poring',2,-place?.south,{hp:60,most:60});
        add(110000003,MONSTER,1063,'Lunatic',-2,-place?.south,{hp:60,most:60});
    }

    get generation() { return this.#generation; }
    get state() { return this.#state; }
    get pending() { return this.#input.reduce((total,bytes) => total+bytes.length,0); }

    // At the login screen there is no server to reach.
    connect() { this.#input=[]; this.#state=this.#place ? 'open' : 'failed'; return ++this.#generation; }
    close() { this.#state='closed'; this.#input=[]; clearTimeout(this.#attack); clearInterval(this.#talk); }

    read(out) {
        const next=this.#input[0];
        if (!next) return this.#state==='open' ? 'would-block' : this.#state;
        const count=Math.min(out.length,next.length);
        out.set(next.subarray(0,count));
        if (count<next.length) this.#input[0]=next.subarray(count); else this.#input.shift();
        return count;
    }

    write(bytes) {
        if (this.#state!=='open') return this.#state;
        const copy=bytes.slice();
        this.#answer(new DataView(copy.buffer),copy);
        return bytes.length;
    }

    #send(...fields) { if (this.#state==='open') this.#input.push(packet(...fields)); }

    #answer(view,bytes) {
        const kind=view.getUint16(0,true);
        if (kind===ENTER) this.#send([2,0x2eb],[4,now()],[3,cell(this.#place.x,this.#place.y,4)],[1,5],[1,5],[2,0]);
        else if (kind===READY) this.#fill();
        else if (kind===TIME) this.#send([2,0x7f],[4,now()]);
        else if (kind===MOVE) {
            clearTimeout(this.#attack);
            this.#walk({x:bytes[2]<<2 | bytes[3]>>6,y:(bytes[3]&63)<<4 | bytes[4]>>4});
        } else if (kind===CHAT) this.#send([2,0x8e],[2,bytes.length+1],[bytes.length-4,bytes.subarray(4)],[1,0]);
        else if (kind===NAME) this.#name(view.getUint32(2,true));
        else if (kind===ACT) this.#act(view.getUint32(2,true),bytes[6]);
    }

    // The character's state and what stands around it.
    #fill() {
        this.#send([2,0xb1b]);
        for (const [type,value] of [[0,SPEED],[5,3400],[6,5000],[7,310],[8,500],[11,99],[55,50],[24,6000],[25,28000],[41,102],[42,25],[43,125],[44,90],[45,84],[46,12],[47,94],[48,8],[49,339],[50,258],[51,6],[52,16],[53,340]])
            this.#send([2,0xb0],[2,type],[4,value]);
        for (let stat=13;stat<19;++stat) this.#send([2,0x141],[4,stat],[4,50],[4,stat%2]);
        // Four kinds of items for the inventory: index, item, type, count, nothing worn, no cards, no end, identified.
        const items=[[2,501,0,25],[3,502,0,10],[4,601,2,40],[5,909,3,120]];
        this.#send([2,0xb08],[2,5],[1,0]);
        this.#send([2,0xb09],[2,5+34*items.length],[1,0],...items.flatMap(([index,item,type,count]) => [[2,index],[4,item],[1,type],[2,count],[4,0],[16,0],[4,0],[1,1]]));
        this.#send([2,0xb0b],[1,0],[1,0]);
        for (const unit of this.#units.values()) this.#show(unit);
        clearInterval(this.#talk);
        this.#talk=setInterval(() => this.#say(this.#units.get(2000001),'Hello! This is a preview.'),6000);
    }

    #show({id,kind,job,name,x,y,hp,most,font=0}) {
        this.#send([2,0x9ff],[2,108],[1,kind],[4,id],[4,kind===PC ? id : 0],[2,200],[2,0],[2,0],[4,0],[2,job],[2,kind===PC ? 2 : 0],[8,0],[2,0],[2,0],[2,0],[2,0],[2,0],
            [2,0],[2,0],[4,0],[2,0],[2,0],[4,0],[1,0],[1,0],[3,cell(x,y,4)],[1,5],[1,5],[1,0],[2,kind===PC ? 80 : 1],[2,font],[4,most || 0xffffffff],[4,most ? hp : 0xffffffff],[1,0],[2,0],[24,name]);
    }

    #say(unit,text) {
        const line=`${unit.name} : ${text}`;
        this.#send([2,0x8d],[2,9+line.length],[4,unit.id],[line.length+1,line]);
    }

    #name(id) {
        const unit=id===PLAYER ? {kind:PC,name:'Preview',party:'Preview party',guild:'Preview guild'} : this.#units.get(id);
        if (!unit) return;
        if (unit.kind===PC) this.#send([2,0xa30],[4,id],[24,unit.name],[24,unit.party],[24,unit.guild],[24,'Member'],[4,0]);
        else this.#send([2,0xadf],[4,id],[4,0],[24,unit.name],[24,'']);
    }

    // Where the walk has come to, in a straight line.
    #position() {
        const [a,b]=[this.#from,this.#to], far=Math.max(Math.abs(b.x-a.x),Math.abs(b.y-a.y));
        const part=far ? Math.min(1,(now()-this.#left)/SPEED/far) : 1;
        return {x:Math.round(a.x+(b.x-a.x)*part),y:Math.round(a.y+(b.y-a.y)*part)};
    }

    // Returns how long the walk takes.
    #walk(to) {
        this.#from=this.#position();
        this.#to=to;
        this.#left=now();
        this.#send([2,0x87],[4,this.#left],[6,route(this.#from,to)]);
        return SPEED*Math.max(Math.abs(to.x-this.#from.x),Math.abs(to.y-this.#from.y));
    }

    #action(target,type,damage) {
        this.#send([2,0x8c8],[4,PLAYER],[4,target],[4,now()],[4,480],[4,288],[4,damage],[1,0],[2,1],[1,type],[4,0]);
    }

    #act(id,action) {
        if (action===2 || action===3) return this.#action(0,action,0); // Sit and stand.
        const unit=this.#units.get(id);
        if (!unit?.hp) return;
        clearTimeout(this.#attack);
        const at=this.#position(), side=(a,b) => b+Math.sign(a-b)*Math.min(REACH,Math.abs(a-b));
        const near=Math.max(Math.abs(at.x-unit.x),Math.abs(at.y-unit.y))<=REACH;
        const wait=near ? 0 : this.#walk({x:side(at.x,unit.x),y:side(at.y,unit.y)});
        const hit=() => {
            const damage=15+Math.floor(Math.random()*10);
            unit.hp=Math.max(0,unit.hp-damage);
            this.#action(id,0,damage);
            this.#send([2,0x977],[4,id],[4,unit.hp],[4,unit.most]);
            if (unit.hp) { if (action===7) this.#attack=setTimeout(hit,700); return; }
            setTimeout(() => this.#send([2,0x80],[4,id],[1,1]),500);
            setTimeout(() => { unit.hp=unit.most; this.#show(unit); },5000);
        };
        this.#attack=setTimeout(hit,wait);
    }
}
