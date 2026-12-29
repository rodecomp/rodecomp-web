// Decodes GRF 3 entries in the browser. It follows rodecomp's CGPak::Extract and
// PakAuxiliary, and uses rodecomp's own PakCipher and CAES. local/archive.py is the server's copy.
#include "Archive/PakCipher.h"
#include "Utility/Cipher/AES.h"
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstring>
#include <map>
#include <random>
#include <span>
#include <vector>
#include <emscripten.h>
#include <lz4.h>
#include <xxhash.h>
#include <zlib.h>

namespace {
using Bytes=std::span<const std::uint8_t>;
using Block=std::array<std::uint8_t,16>;
using Material=std::array<std::uint8_t,60>;
constexpr std::uint8_t sealed=0x80,mixed=2,prefix=4,compressed=1;

// PakAuxiliary::Apply's built-in archive keys, as (id, material) records.
constexpr std::uint8_t archiveKeys[]={
    0x01,0x00,0x00,0x00,0x2c,0x94,0x21,0x96,0x40,0x67,0x35,0xfe,0xd0,0xc6,0xfc,0x9e,
    0x15,0xb9,0x48,0x06,0x17,0x19,0x6b,0x53,0x4e,0xaf,0x25,0xac,0x03,0x50,0x81,0xf2,
    0xb6,0xd4,0xa3,0x71,0x51,0xcd,0xaf,0x68,0x47,0x78,0x6d,0xd3,0xe4,0x04,0x03,0x2f,
    0x86,0x03,0x38,0x3e,0xc7,0x49,0x20,0x03,0x8a,0x9e,0x63,0x04,0x07,0x57,0x7e,0x0b,
    0x02,0x00,0x00,0x00,0x2a,0x08,0xda,0x55,0x41,0x0a,0x5d,0xd3,0x4a,0xb5,0xc1,0xa4,
    0x04,0xb1,0x67,0xd9,0xcd,0x6b,0x60,0xe3,0x49,0xfa,0x8a,0x60,0x25,0xbd,0x0d,0x28,
    0x2c,0x05,0x50,0xbd,0x4c,0x60,0x67,0x59,0xc3,0xdc,0x9e,0xb2,0x56,0xb1,0x45,0x5b,
    0x74,0x3e,0x81,0xf9,0xbc,0x8a,0x06,0x6e,0x76,0xb6,0x05,0x4f,0x11,0xc1,0xa3,0x01,
};
std::vector<std::map<std::uint32_t,Material>> archives;

template<class T> T load(const std::uint8_t* bytes) {
    T value;
    std::memcpy(&value,bytes,sizeof(value));
    return value;
}

Block digest(Bytes bytes) {
    const auto hash=XXH3_128bits(bytes.data(),bytes.size());
    Block result;
    std::memcpy(result.data(),&hash.low64,8);
    std::memcpy(result.data()+8,&hash.high64,8);
    return result;
}

// utility::FillRandomBytes with seed 9999.
const std::array<std::uint8_t,32>& headerKey() {
    static const auto key=[] {
        std::array<std::uint8_t,32> result;
        std::mt19937 source(9999);
        for (auto& byte:result) byte=static_cast<std::uint8_t>(source());
        return result;
    }();
    return key;
}

void aes(const std::uint8_t* key,const std::uint8_t* iv,std::uint8_t* data,std::size_t size) {
    if (!size) return;
    CAES cipher(16,16);
    cipher.MakeKey(reinterpret_cast<const char*>(key),reinterpret_cast<const char*>(iv),16,16);
    std::vector<std::uint8_t> output(size);
    cipher.Decrypt(reinterpret_cast<const char*>(data),reinterpret_cast<char*>(output.data()),size,CAES::CBC);
    std::memcpy(data,output.data(),size);
}

std::uint32_t multiply(std::uint32_t a,std::uint32_t b) {
    return std::uint64_t(a ? a : 65536)*(b ? b : 65536)%65537&65535;
}

// IDEA-CBC over the 16 bytes that make an entry's mask.
Block idea(const Block& key,const std::uint8_t* iv,const Block& data) {
    std::array<std::uint32_t,52> k;
    for (int i=0;i<52;++i)
        k[i]=i<8 ? key[2*i]<<8|key[2*i+1] : (k[(i&~7)-8+(i+1)%8]<<9|k[(i&~7)-8+(i+2)%8]>>7)&65535;
    Block result;
    for (int at=0;at<16;at+=8) {
        std::uint32_t x[4];
        for (int i=0;i<4;++i) x[i]=(data[at+2*i]^iv[2*i])<<8|(data[at+2*i+1]^iv[2*i+1]);
        auto& [a,b,c,d]=x;
        for (int i=0;i<48;i+=6) {
            a=multiply(a,k[i]); b=b+k[i+1]&65535; c=c+k[i+2]&65535; d=multiply(d,k[i+3]);
            auto t=multiply(a^c,k[i+4]);
            const auto u=multiply(t+(b^d)&65535,k[i+5]);
            t=t+u&65535;
            a^=u; d^=t;
            const auto old=b;
            b=c^u; c=old^t;
        }
        const std::uint32_t y[4]={multiply(a,k[48]),c+k[49]&65535,b+k[50]&65535,multiply(d,k[51])};
        for (int i=0;i<4;++i) { result[at+2*i]=y[i]>>8; result[at+2*i+1]=y[i]; }
        iv=result.data()+at;
    }
    return result;
}

void mask(std::uint8_t* data,std::size_t size,const Block& key) {
    for (std::size_t i=0;i<size;++i) data[i]^=key[i&15];
}

bool inflateTo(Bytes source,std::span<std::uint8_t> output) {
    uLongf length=output.size();
    return uncompress(output.data(),&length,source.data(),source.size())==Z_OK && length==output.size();
}

bool unseal(std::span<std::uint8_t> data,Bytes name,const std::map<std::uint32_t,Material>& keys,std::span<std::uint8_t> output) {
    if (data.size()<104 || data[0]>1) return false;
    const auto named=digest(name);
    auto* header=data.data()+8;
    if (const auto kind=data[1]) {
        Block iv;
        if (kind==1) std::copy_n(headerKey().data()+16,16,iv.data());
        else if (kind==2) iv=named;
        else if (kind==15) iv=digest(data.subspan(4,4));
        else return false;
        aes(headerKey().data(),iv.data(),header,96);
    }
    if (XXH32(header,96,0)!=load<std::uint32_t>(data.data()+4)) return false;
    const auto cipher=load<std::uint16_t>(header);
    const auto compression=header[2];
    const auto padded=load<std::uint32_t>(header+4),stored=load<std::uint32_t>(header+8);
    if (load<std::uint32_t>(header+12)!=output.size() || padded>data.size()-104) return false;
    const auto hashed=load<Block>(header+16);
    Material material;
    if (const auto id=load<std::uint16_t>(header+32)) {
        const auto found=keys.find(id);
        if (found==keys.end()) return false;
        material=found->second;
    } else material=load<Material>(header+36);
    const auto body=data.subspan(104,padded);
    std::size_t size=padded;
    if (padded>128) {
        auto rest=body.subspan(128);
        if (cipher==0x80) {
            const bool small=rest.size()<0xc00;
            aes(&material[44],&material[28],rest.data()+(small ? 0 : 0x800),small ? rest.size()&~15 : 0x400);
            mask(rest.data(),rest.size(),idea(hashed,&material[0x31],named));
        } else if (cipher==5) {
            // The padded AES block shrinks, so the masked part moves down behind it.
            const auto block=std::min<std::size_t>(rest.size(),1040);
            if (block%16) return false;
            aes(&material[0],&material[16],rest.data(),block);
            const auto padding=rest[block-1];
            if (!padding || padding>16) return false;
            mask(rest.data()+block,rest.size()-block,idea(named,&material[0x30],hashed));
            std::memmove(rest.data()+block-padding,rest.data()+block,rest.size()-block);
            size-=padding;
        } else return false;
    }
    if (stored>size) return false;
    const Bytes packed=body.first(stored);
    if (compression==1) {
        if (!inflateTo(packed,output)) return false;
    } else if (compression==2) {
        if (LZ4_decompress_safe(reinterpret_cast<const char*>(packed.data()),reinterpret_cast<char*>(output.data()),
                                packed.size(),output.size())!=static_cast<int>(output.size())) return false;
    } else {
        if (packed.size()!=output.size()) return false;
        std::memcpy(output.data(),packed.data(),packed.size());
    }
    return digest(output)==hashed;
}
}

extern "C" {
EMSCRIPTEN_KEEPALIVE int pak_inflate(const std::uint8_t* source,std::uint32_t size,std::uint8_t* output,std::uint32_t decoded) {
    return inflateTo({source,size},{output,decoded});
}

// Registers an archive by its key block and returns its number. A block encrypted
// for a login server gives no keys, so the entries that need one fail to decode.
EMSCRIPTEN_KEEPALIVE int pak_open(const std::uint8_t* block,std::uint32_t size) {
    auto& keys=archives.emplace_back();
    if (size>=20 && block[0]<=1 && !block[1]) {
        const auto records=load<std::uint32_t>(block+12);
        if (records<=sizeof(archiveKeys) && XXH32(archiveKeys,records,0)==load<std::uint32_t>(block+16))
            for (std::uint32_t at=0;at+64<=records;at+=64) keys[load<std::uint32_t>(archiveKeys+at)]=load<Material>(archiveKeys+at+4);
    }
    return archives.size()-1;
}

// Decodes one entry; `data` is changed. The name is the archive's own bytes, in lower case.
EMSCRIPTEN_KEEPALIVE int pak_extract(int archive,std::uint8_t* data,std::uint32_t size,std::uint32_t stored,std::uint32_t flags,
                                     const std::uint8_t* name,std::uint32_t nameSize,std::uint8_t* output,std::uint32_t decoded) {
    if (flags&sealed) return unseal({data,size},{name,nameSize},archives.at(archive),{output,decoded});
    std::vector<std::uint8_t> plain;
    if (flags&(mixed|prefix)) {
        // The cipher works on whole blocks. Its round keys are always zero, whatever the key.
        if (!size || size%8) return false;
        constexpr std::uint8_t key[8]={};
        const myGPack::PakCipher cipher(key);
        plain.resize(size);
        int length=0,digits=1;
        for (auto rest=stored;rest>=10;rest/=10) ++digits;
        if (flags&mixed) cipher.Decode(data,size,plain.data(),&length,digits);
        else cipher.DecodePrefix(data,size,plain.data(),&length);
        data=plain.data();
    }
    if (flags&compressed) return inflateTo({data,size},{output,decoded});
    if (size<decoded) return false;
    std::memcpy(output,data,decoded);
    return true;
}
}
