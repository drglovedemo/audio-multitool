"""Gives the display font a plain full stop and colon (development tool, v.8.10.0, VIS-17).

    python design/doto_dots.py [assets/fonts/Doto-900.ttf]      (after make_fonts.py; only Python itself is needed)

Doto draws "." and ":" as little plus signs of five dots, so "1:12" read as "1‡12". Here they become one and two single
dots on the font's own grid, as in its "…". Everything else, the widths too, stays. Running it again changes nothing.
"""
import struct
import sys
from pathlib import Path

DOT, STEP = 90, 100                         # a dot's side and the grid, in font units (a digit is 5 x 7 dots)
NEW = {'.': [(2, 0)], ':': [(2, 1), (2, 5)]}   # column, row from the baseline


def checksum(data: bytes) -> int:
    data += bytes(-len(data) % 4)
    return sum(struct.unpack(f'>{len(data) // 4}L', data)) & 0xffffffff


def dots(places) -> bytes:
    """A glyph of square dots."""
    corners = []
    for column, row in places:
        x, y = column * STEP + 5, row * STEP + 5
        corners += [(x, y), (x, y + DOT), (x + DOT, y + DOT), (x + DOT, y)]
    xs, ys = [x for x, _ in corners], [y for _, y in corners]
    data = struct.pack('>5h', len(places), min(xs), min(ys), max(xs), max(ys))
    data += struct.pack(f'>{len(places)}H', *range(3, 4 * len(places), 4)) + struct.pack('>H', 0)
    data += bytes([1] * len(corners))                               # every point is a corner
    for values in (xs, ys):
        data += struct.pack(f'>{len(values)}h', *(b - a for a, b in zip([0] + values, values)))
    return data + bytes(-len(data) % 4)


def glyph_number(cmap: bytes, char: str) -> int:
    for i in range(struct.unpack('>H', cmap[2:4])[0]):
        at = struct.unpack('>L', cmap[8 + 8 * i:12 + 8 * i])[0]
        if struct.unpack('>H', cmap[at:at + 2])[0] != 4:
            continue
        count = struct.unpack('>H', cmap[at + 6:at + 8])[0] // 2
        ends, starts, deltas, offsets = (at + 14 + 2 * count * n + (2 if n else 0) for n in range(4))
        for segment in range(count):
            end, start, delta, offset = (struct.unpack('>H', cmap[p + 2 * segment:p + 2 * segment + 2])[0]
                                         for p in (ends, starts, deltas, offsets))
            if start <= ord(char) <= end:
                if not offset:
                    return (ord(char) + delta) & 0xffff
                place = offsets + 2 * segment + offset + 2 * (ord(char) - start)
                return (struct.unpack('>H', cmap[place:place + 2])[0] + delta) & 0xffff
    raise ValueError(f'The font has no {char!r}.')


def changed(font: bytes) -> bytes:
    count = struct.unpack('>H', font[4:6])[0]
    tables = {}
    for i in range(count):
        tag, _sum, at, length = struct.unpack('>4sLLL', font[12 + 16 * i:28 + 16 * i])
        tables[tag] = font[at:at + length]
    if struct.unpack('>h', tables[b'head'][50:52])[0] != 1:
        raise ValueError('Only fonts with long glyph addresses are handled.')
    places = struct.unpack(f'>{len(tables[b"loca"]) // 4}L', tables[b'loca'])
    glyphs = [tables[b'glyf'][a:b] for a, b in zip(places, places[1:])]
    margins, wide = bytearray(tables[b'hmtx']), struct.unpack('>H', tables[b'hhea'][34:36])[0]
    for char, where in NEW.items():
        number = glyph_number(tables[b'cmap'], char)
        glyphs[number] = dots(where)
        # the space left of the glyph: beside its width, or for the later glyphs (same width) in a list of its own
        place = 4 * number + 2 if number < wide else 4 * wide + 2 * (number - wide)
        margins[place:place + 2] = glyphs[number][2:4]
    tables[b'hmtx'] = bytes(margins)
    starts = [0]
    for glyph in glyphs:
        starts.append(starts[-1] + len(glyph))
    tables[b'glyf'], tables[b'loca'] = b''.join(glyphs), struct.pack(f'>{len(starts)}L', *starts)
    head = tables[b'head']
    tables[b'head'] = head[:8] + bytes(4) + head[12:]               # the whole file's checksum goes in last
    listing, body, at = b'', b'', 12 + 16 * count
    for tag in sorted(tables):
        data = tables[tag]
        listing += struct.pack('>4sLLL', tag, checksum(data), at + len(body), len(data))
        body += data + bytes(-len(data) % 4)
    made = font[:12] + listing + body
    place = at + sum(len(tables[tag]) + -len(tables[tag]) % 4 for tag in sorted(tables) if tag < b'head') + 8
    return made[:place] + struct.pack('>L', (0xB1B0AFBA - checksum(made)) & 0xffffffff) + made[place + 4:]


if __name__ == '__main__':
    path = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parent.parent / 'assets' / 'fonts' / 'Doto-900.ttf')
    path.write_bytes(changed(path.read_bytes()))
    print(path.name, 'has plain dots now.')
