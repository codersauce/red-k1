"""Verify Kitty text-cell placements from the terminal stream."""

import re

PLACEHOLDER = chr(0x10EEEE).encode()
# The first fifty entries of Kitty's row/column diacritic table.
MARKS = (
    0x305, 0x30D, 0x30E, 0x310, 0x312, 0x33D, 0x33E, 0x33F, 0x346, 0x34A,
    0x34B, 0x34C, 0x350, 0x351, 0x352, 0x357, 0x35B, *range(0x363, 0x370),
    *range(0x483, 0x488), *range(0x592, 0x596), *range(0x597, 0x59A),
    *range(0x59C, 0x5A2), 0x5A8, 0x5A9,
)


def row(index, width):
    start = PLACEHOLDER + chr(MARKS[index]).encode()
    return b"".join(start + chr(MARKS[x]).encode() for x in range(width))


def color(number):
    assert 0 < number <= 0xffffff, number
    return b";".join(str(n).encode() for n in number.to_bytes(3, "big"))


def verify_cells(data, number, width, first, height):
    # A terminal sees the image number as an RGB foreground. Every
    # run must have both the right color and the right source coordinates.
    attr = rb"\x1b\[0;38;2;" + color(number) + rb";48;2;\d+;\d+;\d+m"
    rows = re.findall(attr + rb"(" + PLACEHOLDER + rb"[^\x1b]*)", data)
    assert rows == [row(y, width) for y in range(first, first + height)], (len(rows), width, first, height)


def placement_id(packet, width, height):
    position, body = packet
    assert position is None, position
    match = re.fullmatch(rb"a=p,U=1,i=(\d+),c=%d,r=%d,q=2" % (width, height), body)
    assert match, body[:100]
    return int(match[1])


def check_large_tmux(rust, port, frames):
    assert rust[0][-1] == (b"\x1b[2;5H", b"a=p,i=1,p=1,c=50,r=12,q=2,z=-1")
    assert rust[1] == [(b"\x1b[3;5H", b"a=p,i=1,p=1,x=0,y=10,w=128,h=110,c=50,r=11,q=2,z=-1")]
    assert rust[2] == [rust[0][-1]] and rust[3] == [(None, b"a=d,d=A,q=2")]
    number = placement_id(port[0][-1], 50, 12)
    assert port[0][0] == rust[0][0] == (None, b"i=31,s=1,v=1,a=q,t=d,f=24;AAAA")
    assert port[0][1][1].startswith(b"a=t,f=32,s=128,v=128,i=%d,q=2," % number)
    assert port[0][1][1].replace(b"i=%d," % number, b"i=1,", 1) == rust[0][1][1]
    assert port[0][2:-1] == rust[0][2:-1]
    # The whole image has one ID. Revealing the source moves the
    # starting row without another upload, crop, or cursor placement.
    assert port[1] == port[2] == []
    assert port[3] == [(None, b"a=d,d=I,i=%d,q=2" % number)]
    for data, start in zip(frames, (0, 1, 0), strict=True):
        assert data.count(PLACEHOLDER) == 50 * (12 - start)
        verify_cells(data, number, 50, start, 12 - start)
