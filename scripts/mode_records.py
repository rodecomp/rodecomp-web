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
    generate('Client/Replay/ReplayPacketRecorder','b2daab7cb061049e1aa52cb33bb65822b32925dbc4414798a2c9158a9d3812bb',[
        (31,31,b'bool Replay::Record(std::uint16_t bytes, const void* packet, int event, std::uint32_t delay) {'),
        (32,32,b'  if (bytes < sizeof(std::uint16_t) || !this->file) {'),
        (93,94,b'  if (this->fileOffset > INT32_MAX - record.size() || std::fseek(this->file, static_cast<long>(this->fileOffset), SEEK_SET) != 0 || std::fwrite(record.data(), record.size(), 1, this->file) != 1) return false;'),
    ])
    generate('Client/Replay/Replay','e200d4e395dd3a81cf61972d74c9bbc9623a424227f4dcd8bfe390b6ccc9d2da',[(697,736,b'')])
    generate('Contents/Skills/ClientSkills','084bf5318c47c96abc613bc68222ee17eff55913f56b967a0c03711b75e34775',[
        (583,583,b'  const std::tm local=localCalendar(time);'),
        (850,851,b'  const auto localTime=localFields();'),
        (858,859,b'  strcpy_s(path,sizeof(path),"/ProhibitionLog.gd");'),
        (862,865,b''),
        (1050,1055,b'  strcpy_s(path,sizeof(path),"/ProhibitionLog.gd");'),
    ])
