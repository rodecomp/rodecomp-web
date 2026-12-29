"""Decode encrypted GRF 3 entries, following rodecomp's CGPak::Extract, PakCipher and PakAuxiliary."""
import random
import struct
import zlib

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
import lz4.block
import xxhash

SEALED,MIXED,PREFIX=0x80,2,4
# PakCipher.cpp's tables.
INITIAL=bytes.fromhex(
    '3a322a221a120a023c342c241c140c043e362e261e160e06403830282018100839312921191109013b332b231b130b03'
    '3d352d251d150d053f372f271f170f07')
FINAL=bytes.fromhex(
    '280830103818402027072f0f37173f1f26062e0e36163e1e25052d0d35153d1d24042c0c34143c1c23032b0b33133b1b'
    '22022a0a32123a1a2101290931113919')
EXPANSION=bytes.fromhex(
    '20010203040504050607080908090a0b0c0d0c0d0e0f101110111213141514151617181918191a1b1c1d1c1d1e1f2001')
ROUND=bytes.fromhex(
    '100714151d0c1c11010f171a05121f0a0208180e201b0309130d1e06160b0419')
SUBSTITUTION=bytes.fromhex(
    '0e00040f0d070104020e0f020b0d0801030a0a06060c0c0b0509090500030708040f010c0e0808020d04060902010b07'
    '0f050c0b0903070e030a0a000506000d0f03010d08040e07060f0b020308040e090c070002010d0a0c060009050b0a05'
    '000d0e08070a0b010a03040f0d040102050b08060c07060c09000305020e0f090a0d000709000e09060303040f06050a'
    '01020d080c05070e0b0c040b020f08010d01060a040d090008060f09030800070b04010f020e0c03050b0a050e02070c'
    '070d0d080e0b03050006060f09000a03010402070802050c0b010c0a040e0f090a03060f090000060c0a0b01070d0d08'
    '0f09010403050e0b050c02070802040e020e0c0b0402010c07040a070b0d060108050500030f0f0a0d0300090e080906'
    '040b0208010c0b070a010d0e0702080d0f06090f0c000509060a030400050e030c0a010f0a040f020907020c06090805'
    '00060d01030d040e0e00070b05030b0809040e030f02050c020908050c0f030a070b000e04010a0701060d000b08060d'
    '040d0b00020b0e070f04000908010d0a030e0c030905070c05020a0f060801060106040b0b0d0d080c010304070a0e07'
    '0a090f050600080f000e05020903020c0d01020f080d0408060a0f030b0701040a0c090503060e0b0500000e0c090702'
    '07020b01040e010709040c0a0e08020d000f060c0a090d000f0303050506080b')
# PakAuxiliary::Apply's built-in archive keys, as (id, material) records.
ARCHIVE_KEYS=bytes.fromhex(
    '010000002c942196406735fed0c6fc9e15b9480617196b534eaf25ac035081f2b6d4a37151cdaf6847786dd3e404032f'
    '8603383ec74920038a9e630407577e0b020000002a08da55410a5dd34ab5c1a404b167d9cd6b60e349fa8a6025bd0d28'
    '2c0550bd4c606759c3dc9eb256b1455b743e81f9bc8a066e76b6054f11c1a301')
SWAPPED=bytearray(range(256))
for first,second in ((0,43),(185,192),(254,235),(108,128),(1,104),(119,72),(96,255)):
    SWAPPED[first],SWAPPED[second]=second,first


def boxes():
    """The cipher is one DES round with zero round keys: one lookup per S-box, over the whole block."""
    result=[]
    for box in range(8):
        table=[]
        for value in range(64):
            substituted=SUBSTITUTION[64*box+value]<<(28-4*box)
            permuted=sum(1<<(63-i) for i in range(32) if substituted>>(32-ROUND[i])&1)
            table.append(sum(1<<(63-i) for i in range(64) if permuted>>(64-FINAL[i])&1))
        result.append(([64-INITIAL[31+EXPANSION[box*6+i]] for i in range(6)],table))
    return result


BOXES=boxes()


def decode_block(block):
    source=result=int.from_bytes(block,'big')
    for shifts,table in BOXES:
        value=0
        for shift in shifts: value=value<<1|(source>>shift&1)
        result^=table[value]
    return result.to_bytes(8,'big')


def decode_prefix(data):
    return b''.join(decode_block(data[at:at+8]) for at in range(0,min(160,len(data)),8))+data[160:]


def decode_mixed(data,stored):
    digits=len(str(stored))
    cycle=1 if digits<3 else digits+1 if digits<5 else digits+9 if digits<7 else digits+15
    result=bytearray(data)
    plain=0
    for block in range(len(data)//8):
        at=block*8
        if block<20 or block%cycle==0: result[at:at+8]=decode_block(data[at:at+8])
        else:
            if plain and plain%7==0:
                a,b,c,d,e,f,g,h=data[at:at+8]
                result[at:at+8]=bytes((d,e,g,a,b,c,f,SWAPPED[h]))
            plain+=1
    return bytes(result)


def header_key():
    """The first 32 bytes of utility::FillRandomBytes with seed 9999 (std::mt19937, low byte of each draw)."""
    state=[9999]
    for i in range(1,624): state.append((1812433253*(state[-1]^state[-1]>>30)+i)&0xffffffff)
    source=random.Random()
    source.setstate((3,(*state,624),None))
    return bytes(source.getrandbits(32)&255 for _ in range(32))


HEADER_KEY=header_key()


def digest(data):
    """XXH3_128bits as the client stores it: little endian."""
    return xxhash.xxh3_128(data).digest()[::-1]


def aes(key,iv,data):
    return Cipher(algorithms.AES(key),modes.CBC(iv)).decryptor().update(data)


def multiply(a,b):
    return (a or 65536)*(b or 65536)%65537&65535


def idea(key,iv,data):
    """IDEA-CBC encryption without padding."""
    schedule,whole=[],int.from_bytes(key,'big')
    while len(schedule)<52:
        schedule+=[whole>>(112-16*i)&65535 for i in range(8)]
        whole=(whole<<25|whole>>103)&((1<<128)-1)
    result=b''
    for at in range(0,len(data),8):
        a,b,c,d=(x^y for x,y in zip(struct.unpack('>4H',data[at:at+8]),struct.unpack('>4H',iv)))
        for i in range(0,48,6):
            k=schedule[i:i+6]
            a,b,c,d=multiply(a,k[0]),b+k[1]&65535,c+k[2]&65535,multiply(d,k[3])
            t=multiply(a^c,k[4])
            u=multiply(t+(b^d)&65535,k[5])
            t=t+u&65535
            a,b,c,d=a^u,c^u,b^t,d^t
        k=schedule[48:]
        iv=struct.pack('>4H',multiply(a,k[0]),c+k[1]&65535,b+k[2]&65535,multiply(d,k[3]))
        result+=iv
    return result


def mask(data,key):
    size=len(data)
    repeated=(key*(size//16+1))[:size]
    return (int.from_bytes(data,'little')^int.from_bytes(repeated,'little')).to_bytes(size,'little')


def archive_keys(block):
    """The sealed entries' keys, by id. A block encrypted for a login server gives none."""
    if len(block)<20: return {}
    version,encrypted,_,_,size,checksum=struct.unpack_from('<BBHQII',block)
    records=ARCHIVE_KEYS[:size]
    if version>1 or encrypted or len(records)!=size or xxhash.xxh32_intdigest(records)!=checksum: return {}
    return {struct.unpack_from('<I',records,at)[0]:records[at+4:at+64] for at in range(0,size,64)}


def unseal(data,name,keys):
    kind=data[1]
    named=digest(name)
    header=data[8:104]
    if kind:
        iv={1:HEADER_KEY[16:],2:named,15:digest(data[4:8])}.get(kind)
        if iv is None: raise ValueError('unknown header cipher')
        header=aes(HEADER_KEY[:16],iv,header)
    if data[0]>1 or xxhash.xxh32_intdigest(header)!=struct.unpack_from('<I',data,4)[0]: raise ValueError('damaged header')
    cipher,compression,_,padded,stored,size=struct.unpack_from('<HBBIII',header)
    hashed,number=header[16:32],struct.unpack_from('<H',header,32)[0]
    material=header[36:96] if number==0 else keys.get(number)
    if material is None: raise ValueError(f'no archive key {number}')
    body=data[104:104+padded]
    rest=body[128:]
    if rest:
        if cipher==0x80:
            key=idea(hashed,material[0x31:0x39],named)
            start,end=(0,len(rest)&~15) if len(rest)<0xc00 else (0x800,0xc00)
            rest=mask(rest[:start]+aes(material[44:60],material[28:44],rest[start:end])+rest[end:],key)
        elif cipher==5:
            key=idea(named,material[0x30:0x38],hashed)
            block=aes(material[:16],material[16:32],rest[:1040])
            rest=block[:-block[-1]]+mask(rest[1040:],key)
        else: raise ValueError(f'unsupported cipher {cipher:#x}')
    packed=(body[:128]+rest)[:stored]
    result=(zlib.decompress(packed) if compression==1 else
            lz4.block.decompress(packed,uncompressed_size=size) if compression==2 else packed)
    if digest(result)!=hashed: raise ValueError('damaged entry')
    return result


def extract(data,name,flags,stored,keys):
    """One entry's file. `name` is the archive's own bytes, `data` the aligned entry."""
    if flags&SEALED: return unseal(data,name.lower(),keys)
    if flags&MIXED: data=decode_mixed(data,stored)
    elif flags&PREFIX: data=decode_prefix(data)
    return zlib.decompress(data) if flags&1 else data
