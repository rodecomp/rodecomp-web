from hashlib import sha256
from sandbox import ROOT, BUILD


def generate(name,digest,edits):
    path='upstream/rodecomp/Source/'+name+'.cpp'
    data=(ROOT/path).read_bytes()
    if sha256(data).hexdigest()!=digest:
        raise ValueError(f'Review native file and clock boundaries in {path}')
    lines=data.splitlines(keepends=True)
    for first,last,body in edits:
        lines[first-1:last]=[body+b'\n']+[b'\n']*(last-first)
    (BUILD/'modes'/(name.split('/')[-1]+'.inc')).write_bytes(f'#line 1 "{path}"\n'.encode()+b''.join(lines))


if __name__=='__main__':
    generate('Client/Replay/Replay','7c86aa9d4a0842990931f2250720205c292378f7b00296d5b585ab97630ab419',[
        (670,703,b''),
        # Other units call it too.
        (1115,1115,b'bool Replay::Record(std::uint16_t bytes, const void* packet, int event, std::uint32_t delay) {'),
        (1116,1116,b'  if (bytes < sizeof(std::uint16_t) || !this->file) {'),
        (1177,1178,b'  if (this->fileOffset > INT32_MAX - record.size() || std::fseek(this->file, static_cast<long>(this->fileOffset), SEEK_SET) != 0 || std::fwrite(record.data(), record.size(), 1, this->file) != 1) return false;'),
        (1245,1245,b''),
    ])
    generate('Contents/Skills/ClientSkills','8966c1a4312feb33d5788cb4accbd4a3de7a5cc060973f80f68fcf9a96a4ec66',[
        (883,884,b'  const auto localTime=localFields();'),
        (891,892,b'  strcpy_s(path,sizeof(path),"/ProhibitionLog.gd");'),
        (895,898,b''),
        # Nothing calls the function that writes this log.
        (1166,1238,b''),
        (1245,1250,b'  strcpy_s(path,sizeof(path),"/ProhibitionLog.gd");'),
    ])
