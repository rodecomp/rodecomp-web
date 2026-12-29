// The section and texture decoders follow the descriptions and JavaScript code of granny-ro-js
// (https://github.com/Stitchuuuu/granny-ro-js) and blendergranny
// (https://github.com/Rasetsuu/blendergranny). See LICENSE.txt in this folder.
#include "codec.h"

#include <algorithm>
#include <array>
#include <cstdlib>
#include <cstring>
#include <vector>

namespace {
struct Damaged {};
void require(bool valid) { if (!valid) throw Damaged{}; }

// Reads bits from little-endian words, lowest bit first. Reads past the end return zeros.
class Bits {
public:
    Bits(const std::uint8_t* data,std::size_t size) : data(data),size(size) {}
    std::uint32_t get(unsigned count) {
        while (available<count) {
            std::uint64_t word=0;
            for (unsigned i=0;i<4;++i) if (at+i<size) word|=std::uint64_t{data[at+i]}<<(8*i);
            at+=4;
            cache|=word<<available;
            available+=32;
        }
        const auto value=static_cast<std::uint32_t>(cache&((std::uint64_t{1}<<count)-1));
        cache>>=count;
        available-=count;
        return value;
    }
private:
    const std::uint8_t* data;
    std::size_t size,at=0;
    std::uint64_t cache=0;
    unsigned available=0;
};

// A 31-bit arithmetic decoder.
class Range {
public:
    Range(const std::uint8_t* data,std::size_t size) : bits(data,size),code(reversed(31)) {}
    std::uint32_t position(std::uint32_t scale) const {
        const auto value=(std::uint64_t{code-low+1}*scale-1)/(std::uint64_t{high}-low+1);
        return static_cast<std::uint32_t>(std::min<std::uint64_t>(value,scale-1));
    }
    void remove(std::uint32_t start,std::uint32_t count,std::uint32_t scale) {
        const auto width=std::uint64_t{high}-low+1;
        high=low+static_cast<std::uint32_t>(width*(start+count)/scale)-1;
        low+=static_cast<std::uint32_t>(width*start/scale);
        require(low<=high && high<=mask);
        while (!((high^low)&0x7F800000)) shift(8);
        if (!((high^low)&0x78000000)) shift(4);
        while (!((high^low)&0x40000000)) shift(1);
        while ((low&0x20000000) && !(high&0x20000000)) {
            code^=0x20000000;
            low&=0x1FFFFFFF;
            high|=0x20000000;
            low=low<<1&mask;
            high=(high<<1|1)&mask;
            code=(code<<1|bits.get(1))&mask;
        }
    }
    std::uint32_t value(std::uint32_t scale) {
        require(scale>0);
        const auto result=position(scale);
        remove(result,1,scale);
        return result;
    }
private:
    static constexpr std::uint32_t mask=0x7FFFFFFF;
    std::uint32_t reversed(unsigned count) {
        const auto value=bits.get(count);
        std::uint32_t result=0;
        for (unsigned i=0;i<count;++i) result=result<<1|(value>>i&1);
        return result;
    }
    void shift(unsigned count) {
        low=low<<count&mask;
        high=(high<<count|((1u<<count)-1))&mask;
        code=(code<<count|reversed(count))&mask;
    }
    Bits bits;
    std::uint32_t high=mask,low=0,code;
};

// Adaptive symbol frequencies. Entry 0 announces a symbol that has not occurred yet.
class Model {
public:
    explicit Model(std::uint32_t symbols) : unique(symbols) {
        require(symbols<65536);
        counts.resize((symbols+5)&~3u);
        values.resize(counts.size());
        chooseBins(symbols+1);
        add(0,3);
    }
    template<class ReadNew> std::uint32_t decode(Range& range,ReadNew readNew) {
        if (totals[15]>=16384) rescale();
        const std::uint32_t scale=totals[15];
        require(scale>0);
        const auto wanted=range.position(scale);
        const unsigned bin=std::upper_bound(totals.begin(),totals.end(),wanted)-totals.begin();
        require(bin<16);
        std::uint32_t start=bin?totals[bin-1]:0;
        std::size_t index=bin<15?std::size_t{bin}<<binShift:lastBin;
        while (index<counts.size() && wanted>=start+counts[index]) start+=counts[index++];
        require(index<counts.size());
        range.remove(start,counts[index],scale);
        add(index,1);
        if (index) return values[index];
        require(++used<counts.size());
        add(used,2);
        if (used==unique) add(0,-static_cast<int>(counts[0]));
        const std::size_t added=used;
        return values[added]=static_cast<std::uint16_t>(readNew());
    }
private:
    unsigned binOf(std::size_t index) const { return index<lastBin?index>>binShift:15; }
    void add(std::size_t index,int amount) {
        counts[index]+=amount;
        for (unsigned bin=binOf(index);bin<16;++bin) totals[bin]+=amount;
    }
    void chooseBins(std::uint32_t size) {
        binShift=15;
        lastBin=0;
        if (size<6) return;
        std::uint32_t best=~0u;
        for (unsigned shift=0;shift<16;++shift) {
            const std::uint32_t width=1u<<shift,bins=std::min((size+width-1)/width,16u);
            const auto last=std::max(size-width*(bins-1),width);
            if (last<best) { best=last; binShift=shift; }
            if (width>size) break;
        }
        lastBin=std::size_t{15}<<binShift;
    }
    // Halves all frequencies, drops rare symbols and moves the most frequent one to the start of the last bin.
    void rescale() {
        chooseBins(used+1);
        counts[0]>>=1;
        std::size_t largest=0;
        for (std::size_t i=1;i<=used;) {
            if (counts[i]<=1) {
                counts[i]=counts[used];
                values[i]=values[used];
                counts[used--]=0;
                continue;
            }
            counts[i]>>=1;
            if (!largest || counts[i]>counts[largest]) largest=i;
            ++i;
        }
        if (largest) {
            const auto target=std::max<std::size_t>(used<lastBin?used>>binShift<<binShift:lastBin,1);
            std::swap(counts[target],counts[largest]);
            std::swap(values[target],values[largest]);
        }
        if (used!=unique && !counts[0]) counts[0]=2;
        totals.fill(0);
        for (std::size_t i=0;i<=used;++i) totals[binOf(i)]+=counts[i];
        for (unsigned bin=1;bin<16;++bin) totals[bin]+=totals[bin-1];
    }
    std::array<std::uint16_t,16> totals{};
    std::vector<std::uint16_t> counts,values;
    std::size_t used=0,lastBin=0;
    unsigned binShift=0;
    std::uint32_t unique;
};

std::uint32_t word(const std::uint8_t* data) {
    return data[0]|data[1]<<8|data[2]<<16|std::uint32_t{data[3]}<<24;
}

void decompressBlock(Range& range,const std::uint8_t* header,std::uint8_t* output,std::size_t size,std::size_t& at,std::size_t stop) {
    constexpr unsigned lengths=65;
    const auto limits=word(header),unique=word(header+4),lengthSizes=word(header+8);
    const std::uint32_t maxByte=limits&511,maxOffset=limits>>9,lowOffsets=std::min(maxOffset,4u);
    Model bytes(unique&511),low(lowOffsets),high(unique>>9);
    std::vector<Model> lengthModels;
    lengthModels.reserve(lengths);
    for (unsigned i=0;i<lengths;++i) lengthModels.emplace_back(lengthSizes>>(3-std::min(i/16,3u))*8&255);
    const std::size_t start=at;
    unsigned previous=0;
    while (at<stop) {
        previous=lengthModels[previous].decode(range,[&]{ return range.value(lengths); });
        if (!previous) {
            output[at++]=static_cast<std::uint8_t>(bytes.decode(range,[&]{ return range.value(maxByte); }));
            continue;
        }
        static constexpr std::uint16_t longLengths[]={128,192,256,512};
        const std::size_t length=previous>=61?longLengths[previous-61]:previous+1;
        std::size_t distance=low.decode(range,[&]{ return range.value(lowOffsets); })+1;
        const auto seen=static_cast<std::uint32_t>(std::min<std::size_t>(maxOffset,at-start));
        distance+=std::size_t{high.decode(range,[&]{ return range.value((seen>>2)+1); })}<<2;
        require(distance<=at && length<=size-at);
        // The source may overlap the bytes being written, which repeats a pattern.
        for (std::size_t i=0;i<length;++i,++at) output[at]=output[at-distance];
    }
}

// One texture plane is stored as four levels of wavelet coefficients.
class Plane {
public:
    Plane(const std::uint8_t* arithmetic,std::size_t arithmeticSize,const std::uint8_t* raw,std::size_t rawSize)
        : range(arithmetic,arithmeticSize),bits(raw,rawSize) {}
    void decode(std::int16_t* out,int width,int height,std::uint8_t* rowMask) {
        smooth(out,width*16,width>>4,height>>4);
        for (int level=4;level>0;--level) {
            const int half=width>>level,row=width<<(level-1),pitch=width<<level;
            detail(out+half,pitch,half,height>>level);
            detail(out+row,pitch,half,height>>level);
            detail(out+row+half,pitch,half,height>>level);
        }
        if (!rowMask) return;
        const std::uint32_t zeros=range.value(height+1);
        for (int y=0;y<height;++y) {
            rowMask[y]=range.position(height)>=zeros;
            if (rowMask[y]) range.remove(zeros,height-zeros,height);
            else range.remove(0,zeros,height);
        }
    }
private:
    int sign(int value) { return value && bits.get(1)?-value:value; }
    static void fill(std::int16_t* out,int pitch,int width,int height,int value) {
        for (int y=0;y<height;++y) std::fill_n(out+std::ptrdiff_t{y}*pitch,width,static_cast<std::int16_t>(value));
    }
    void smooth(std::int16_t* out,int pitch,int width,int height) {
        if (bits.get(1)) return fill(out,pitch,width,height,static_cast<std::int16_t>(bits.get(16)));
        const std::uint32_t symbols=bits.get(16)+1;
        Model model(symbols);
        int previous=0;
        for (int y=0;y<height;++y,out+=pitch) for (int x=0;x<width;++x) {
            if (!x && !y) { out[0]=previous=static_cast<std::int16_t>(bits.get(16)); continue; }
            const int change=sign(model.decode(range,[&]{ return range.value(symbols); }));
            const int guess=!y?previous:!x?out[-pitch]:(previous+out[x-pitch])/2;
            out[x]=static_cast<std::int16_t>(previous=change+guess);
        }
    }
    static unsigned bitLength(std::uint32_t value) {
        return value>=16384?15:value?32-__builtin_clz(value):0;
    }
    void detail(std::int16_t* out,int pitch,int width,int height) {
        const int quantum=bits.get(16);
        if (bits.get(1)) return fill(out,pitch,width,height,static_cast<std::int16_t>(bits.get(16))*quantum);
        const std::uint32_t largest=bits.get(16),symbols=largest+1;
        std::vector<Model> models(bitLength(largest*quantum)+1,Model(symbols));
        Model literalRuns(64),zeroRuns(256);
        int above=sign(range.value(symbols))*quantum,aboveLeft=above,previous=above;
        out[0]=static_cast<std::int16_t>(above);
        // `at` is the next pixel and `from` the one above its right neighbor.
        std::int16_t* at=out+1;
        const std::int16_t* from=out;
        int left=width-1,rows=height;
        const auto nextRow=[&] {
            if (!--rows) return false;
            left=width;
            at+=pitch-width;
            from=at-pitch;
            previous=aboveLeft=above=*from++;
            return true;
        };
        const auto literal=[&](std::uint32_t sum) {
            Model& model=models[std::min<std::size_t>(bitLength(sum/4),models.size()-1)];
            const int value=sign(model.decode(range,[&]{ return range.value(symbols); }))*quantum;
            *at++=static_cast<std::int16_t>(value);
            return value;
        };
        if (!left && !nextRow()) return;
        for (int idle=0;;) {
            static constexpr int longLiterals[]={128,256,512,1024},longZeros[]={512,1024,2048,3072};
            int literals=literalRuns.decode(range,[&]{ return bits.get(6); });
            if (literals>=60) literals=longLiterals[literals-60];
            int zeros=zeroRuns.decode(range,[&]{ return bits.get(8); });
            if (zeros>=252) zeros=longZeros[zeros-252]+2;
            else if (zeros) zeros+=2;
            // Damaged data can decode to empty runs forever.
            idle=literals||zeros?0:idle+1;
            require(idle<=64);
            while (literals>0) {
                if (left>1) {
                    const int aboveRight=*from++;
                    previous=literal(std::abs(previous)+std::abs(aboveLeft)+std::abs(above)+std::abs(aboveRight));
                    aboveLeft=above;
                    above=aboveRight;
                    --left;
                    --literals;
                    continue;
                }
                if (left) {
                    literal(std::abs(previous)*2+std::abs(aboveLeft)+std::abs(above));
                    --literals;
                }
                if (!nextRow()) return;
            }
            while (zeros>0) {
                if (zeros>=left) {
                    zeros-=left;
                    at=std::fill_n(at,left,std::int16_t{0});
                    if (!nextRow()) return;
                } else {
                    at=std::fill_n(at,zeros,std::int16_t{0});
                    from+=zeros;
                    left-=zeros;
                    zeros=0;
                    previous=0;
                    above=from[-1];
                    aboveLeft=from[-2];
                }
            }
        }
    }
    Range range;
    Bits bits;
};

std::int16_t rounded(std::uint32_t sum) {
    const auto value=static_cast<std::int32_t>(sum);
    return static_cast<std::int16_t>((std::int64_t{value}+(value<0?-32768:32767))/65536);
}

// Joins `half` smooth and detail values into twice as many. `low` and `high` read by index; `write` stores a pair.
template<class Low,class High,class Write> void joinWavelet(int half,Low low,High high,Write write) {
    if (half<8) {
        for (int i=0;i<half;++i) {
            const auto halve=[](int value) { return static_cast<std::int16_t>((value+(value<0?-2:1))/2); };
            write(i,halve(low(i)*2+high(i)),halve(low(i)*2-high(i)));
        }
        return;
    }
    const auto l=[&](int i) -> std::uint32_t { return low(i<0?-i:i<half?i:2*half-1-i); };
    const auto h=[&](int i) -> std::uint32_t { return high(i<0?-1-i:i<half?i:2*half-2-i); };
    for (int i=0;i<half;++i) {
        const auto even=l(i)*51674-(l(i-1)+l(i+1))*2667-(h(i-2)+h(i+1))*1563+(h(i-1)+h(i))*24733;
        const auto odd=(l(i)+l(i+1))*27400-(l(i-1)+l(i+2))*4230-h(i)*55882-(h(i-2)+h(i+2))*2479+(h(i-1)+h(i+1))*7250;
        write(i,rounded(even),rounded(odd));
    }
}

void joinLevel(std::int16_t* plane,std::int16_t* scratch,int pitch,int width,int height,const std::uint8_t* rowMask) {
    for (int y=0;y<height;++y) {
        const std::int16_t* in=plane+std::ptrdiff_t{y}*pitch;
        std::int16_t* out=scratch+std::ptrdiff_t{y}*pitch;
        const bool detailed=!rowMask || rowMask[y];
        if (!detailed && width<16) {
            for (int i=0;i<width/2;++i) out[2*i]=out[2*i+1]=in[i];
            continue;
        }
        joinWavelet(width/2,[&](int i) { return in[i]; },[&](int i) { return detailed?in[width/2+i]:0; },
            [&](int i,std::int16_t even,std::int16_t odd) { out[2*i]=even; out[2*i+1]=odd; });
    }
    for (int x=0;x<width;++x) {
        const auto at=[&](std::int16_t* data,int y) -> std::int16_t& { return data[std::ptrdiff_t{y}*pitch+x]; };
        joinWavelet(height/2,[&](int i) { return at(scratch,2*i); },[&](int i) { return at(scratch,2*i+1); },
            [&](int i,std::int16_t even,std::int16_t odd) { at(plane,2*i)=even; at(plane,2*i+1)=odd; });
    }
}
}

namespace granny {
bool decompressSection(const std::uint8_t* packed,std::size_t packedSize,std::uint8_t* output,std::size_t size,
    std::uint32_t firstStop,std::uint32_t secondStop) try {
    if (!size) return true;
    constexpr std::size_t headers=36;
    require(packedSize>=headers);
    Range range(packed+headers,packedSize-headers);
    const std::size_t first=std::min<std::size_t>(firstStop,size),second=std::clamp<std::size_t>(secondStop,first,size);
    std::size_t at=0;
    const std::uint8_t* header=packed;
    for (const auto stop:{first,second,size}) {
        if (at<stop) decompressBlock(range,header,output,size,at,stop);
        header+=12;
    }
    return at==size;
} catch (const Damaged&) { return false; }

bool decodeTexture(const std::uint8_t* data,std::size_t size,int width,int height,bool alpha,std::uint8_t* pixels) try {
    require(width>0 && height>0 && width<=4096 && height<=4096);
    const std::size_t count=std::size_t(width)*height;
    // Very small textures are stored as plain pixels.
    if (count<=256) {
        const std::size_t channels=alpha?4:3;
        require(size>=count*channels);
        for (std::size_t i=0;i<count;++i) {
            std::memcpy(pixels+4*i,data+channels*i,channels);
            if (!alpha) pixels[4*i+3]=255;
        }
        return true;
    }
    require(width>=16 && height>=16 && !(width&15) && !(height&15));
    std::vector<std::int16_t> planes[4],scratch(count);
    std::vector<std::uint8_t> rowMask(height);
    std::size_t at=4;
    for (int plane=0;plane<(alpha?4:3);++plane) {
        require(at+8<=size);
        const std::size_t arithmetic=word(data+at),raw=word(data+at+4);
        at+=8;
        require(arithmetic<=size-at && raw<=size-at-arithmetic);
        auto& values=planes[plane];
        values.resize(count);
        Plane(data+at,arithmetic,data+at+arithmetic,raw).decode(values.data(),width,height,plane?nullptr:rowMask.data());
        at+=arithmetic+raw;
        for (int level=3;level>=0;--level)
            joinLevel(values.data(),scratch.data(),width<<level,width>>level,height>>level,plane||level?nullptr:rowMask.data());
    }
    if (!alpha) planes[3].assign(count,255);
    const auto byte=[](int value) { return static_cast<std::uint8_t>(std::clamp(value,0,255)); };
    for (std::size_t i=0;i<count;++i,pixels+=4) {
        const int red=planes[1][i],blue=planes[2][i],green=planes[0][i]-(red+blue)/4;
        pixels[0]=byte(red+green);
        pixels[1]=byte(green);
        pixels[2]=byte(blue+green);
        pixels[3]=byte(planes[3][i]);
    }
    return true;
} catch (const Damaged&) { return false; }
}
