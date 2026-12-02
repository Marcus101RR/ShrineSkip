"""BFEVFL relocation table (RELT) read/write.

Layout: 'RELT', u32 table offset, u32 section count, u32 pad; sections of 0x18 bytes
(u64 ptr, u32 base, u32 size, u32 first entry, u32 entry count); entries of 8 bytes
(u32 offset, u32 mask: bit i = a u64 pointer at offset + 8*i).
"""
import struct

def read_relt(d):
    off = struct.unpack_from("<I", d, 0x18)[0]
    assert d[off:off+4] == b"RELT"
    nsec = struct.unpack_from("<I", d, off + 8)[0]
    assert nsec == 1
    _, base, size, first, count = struct.unpack_from("<QIIII", d, off + 0x10)
    ents = off + 0x10 + 0x18*nsec
    pos = []
    for k in range(count):
        o, m = struct.unpack_from("<II", d, ents + 8*k)
        for i in range(32):
            if m >> i & 1: pos.append(o + 8*i)
    return off, pos

def build_relt(positions, table_off, data_end=None):
    """data_end: end of the relocated data before the RELT's 8-byte alignment padding (section size)."""
    ps = sorted(set(positions))
    entries = []; i = 0
    while i < len(ps):
        o = ps[i]; m = 0
        while i < len(ps) and ps[i] < o + 256:
            m |= 1 << ((ps[i] - o) // 8); i += 1
        entries.append((o, m))
    out = bytearray(b"RELT" + struct.pack("<III", table_off, 1, 0))
    out += struct.pack("<QIIII", 0, 0, table_off if data_end is None else data_end, 0, len(entries))
    for o, m in entries: out += struct.pack("<II", o, m)
    return bytes(out)
