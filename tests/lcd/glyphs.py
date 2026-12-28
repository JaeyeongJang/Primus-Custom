"""Compare all generated Caramel A4 glyphs to a saved 0.19 header, without an ESP build."""
import re
import sys
from pathlib import Path


def read(path, packed):
    source = path.read_text()
    masks = {}
    count = 0
    for size, body in re.findall(r'static const uint8_t neo_bits(\d+)\[\]=\{([^}]*)\}', source):
        masks[size] = bytes(map(int, re.findall(r'\d+', body)))
    glyphs = {}
    for size, body in re.findall(r'static const neo_glyph neo(\d+)\[\]=\{(.*?)\};', source, re.S):
        data = masks[size]
        for line in body.strip().splitlines():
            code, advance, a, b, c, d, face, pos = map(int, re.findall(r'-?\d+', line))
            assert str(face) == size
            w,h,x,y = (a,b,c,d) if packed else (c,d,a,b)
            length = w*h//2
            if packed:
                offset = pos+(length+3)//4
                last = 0
                pixels = bytearray()
                for i in range(length):
                    tag = data[pos+i//4] >> (2*(i%4)) & 3
                    if tag == 3:
                        last = data[offset]
                        offset += 1
                    pixels.append((0,255,last,last)[tag])
            else:
                pixels = data[pos:pos+length]
            glyphs[size,code] = (advance,x,y,w,h,bytes(pixels))
            count += 1
    assert count == len(glyphs) and count > 0
    return glyphs, sum(map(len, masks.values())) + count*(12 if packed else 20)


if __name__ == '__main__':
    before, old = read(Path(sys.argv[1]), False)
    after, new = read(Path('build/diagnostic/naoken_fw/src/ui/glyphs.h'), True)
    assert before.keys() == after.keys(), before.keys() ^ after.keys()
    for key in before:
        assert before[key] == after[key], key
    assert new < old
    print(f'PASS {len(after)} exact A4 masks and metrics. ESP32 glyph data {old} -> {new} bytes, saved {old-new}.')
