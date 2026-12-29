"""Generate private C++ lookup tables from the strict Python CP949 codec."""
from pathlib import Path


def generate():
    forward = []
    reverse = {}
    for lead in range(0x81, 0xff):
        for trail in range(0x41, 0xff):
            pair = bytes((lead, trail))
            try:
                char = pair.decode('cp949')
            except UnicodeDecodeError:
                forward.append(0)
                continue
            if char.encode('cp949') != pair or not 128 <= ord(char) <= 0xffff:
                raise ValueError(f'Unexpected mapping {pair.hex()}')
            reverse[ord(char)] = int.from_bytes(pair, 'big')
            forward.append(ord(char))
    if len(reverse) != 17048:
        raise ValueError('Incomplete CP949 codec')
    output = Path(__file__).resolve().parents[2] / 'build/platform/cp949.inc'
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('w', encoding='ascii', newline='\n') as f:
        f.write('constexpr unsigned short decoded[] = {\n')
        for start in range(0, len(forward), 16):
            f.write(','.join(map(str, forward[start:start+16])) + ',\n')
        f.write('};\nconstexpr Mapping encoded[] = {\n')
        for code, pair in sorted(reverse.items()):
            f.write(f'{{{code},{pair}}},\n')
        f.write('};\n')


if __name__ == '__main__':
    generate()
