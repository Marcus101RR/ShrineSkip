"""Minimal BYML (v2-v7, little endian) reader -> Python objects.

usage: python byml.py <file.byml> [substring filter for top-level printing]
"""
import struct, sys

class Byml:
    def __init__(s, d):
        s.d = d
        assert d[:2] in (b"YB", b"BY"), d[:2]; s.e = "<" if d[:2] == b"YB" else ">"
        s.ver = struct.unpack_from(s.e + "H", d, 2)[0]
        s.keys = s.strtab(struct.unpack_from(s.e + "I", d, 4)[0])
        s.strs = s.strtab(struct.unpack_from(s.e + "I", d, 8)[0])
        s.root_off = struct.unpack_from(s.e + "I", d, 12)[0]
    def strtab(s, o):
        if o == 0: return []
        assert s.d[o] == 0xC2
        n = s.u24(s.d[o+1:o+4])
        out = []
        for i in range(n):
            a = struct.unpack_from(s.e + "I", s.d, o + 4 + 4*i)[0]
            e = s.d.index(b"\0", o + a)
            out.append(s.d[o+a:e].decode("utf-8", "replace"))
        return out
    def u24(s, b): return int.from_bytes(b, "little" if s.e == "<" else "big")
    def root(s): return s.node(s.d[s.root_off], s.root_off) if s.root_off else None
    def node(s, t, o):  # o = offset of container
        d = s.d
        if t == 0xC0:
            n = s.u24(d[o+1:o+4])
            types = d[o+4:o+4+n]; vo = o + 4 + ((n + 3) & ~3)
            return [s.value(types[i], vo + 4*i) for i in range(n)]
        if t == 0xC1:
            n = s.u24(d[o+1:o+4]); out = {}
            for i in range(n):
                e = o + 4 + 8*i
                k = s.u24(d[e:e+3]); ty = d[e+3]
                out[s.keys[k]] = s.value(ty, e + 4)
            return out
        raise ValueError(hex(t))
    def value(s, t, at):
        d = s.d; v = struct.unpack_from(s.e + "I", d, at)[0]
        if t in (0xC0, 0xC1): return s.node(t, v)
        if t == 0xA0: return s.strs[v]
        if t == 0xD0: return bool(v)
        if t == 0xD1: return struct.unpack_from(s.e + "i", d, at)[0]
        if t == 0xD2: return struct.unpack_from(s.e + "f", d, at)[0]
        if t == 0xD3: return v
        if t in (0xD4, 0xD5, 0xD6): return struct.unpack_from(s.e + {0xD4: "q", 0xD5: "Q", 0xD6: "d"}[t], d, v)[0]
        if t == 0xFF: return None
        if t == 0xA1: n = struct.unpack_from(s.e + "I", d, v)[0]; return d[v+4:v+4+n]
        return ("?", hex(t), v)

if __name__ == "__main__":
    import json
    b = Byml(open(sys.argv[1], "rb").read()).root()
    print(json.dumps(b, indent=1, default=repr, ensure_ascii=False)[:20000])

