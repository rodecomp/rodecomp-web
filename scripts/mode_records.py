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
    generate('Client/Replay/Replay','9937f55978e4ddd3361360684a6f6d1795aeb4df05f583727b9bc3032d4201c7',[
        (651,684,b''),
        # Other units call it too.
        (1096,1096,b'bool Replay::Record(std::uint16_t bytes, const void* packet, int event, std::uint32_t delay) {'),
        (1097,1097,b'  if (bytes < sizeof(std::uint16_t) || !this->file) {'),
        (1158,1159,b'  if (this->fileOffset > INT32_MAX - record.size() || std::fseek(this->file, static_cast<long>(this->fileOffset), SEEK_SET) != 0 || std::fwrite(record.data(), record.size(), 1, this->file) != 1) return false;'),
        (1226,1226,b''),
    ])
    generate('Contents/Skills/ClientSkills','805e71bda945dabaec2f0dfa4e7a1119bbc19870ae671582e45e873b0557044d',[
        (870,871,b'  const auto localTime=localFields();'),
        (878,879,b'  strcpy_s(path,sizeof(path),"/ProhibitionLog.gd");'),
        (882,885,b''),
        # Nothing calls the function that writes this log.
        (1153,1225,b''),
        (1232,1237,b'  strcpy_s(path,sizeof(path),"/ProhibitionLog.gd");'),
    ])
