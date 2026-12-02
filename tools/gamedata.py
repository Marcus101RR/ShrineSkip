"""TotK GameDataList helpers: load the list, hash names, look names up.

usage: python gamedata.py <name> [<name> ...]     (prints type and entry for each name found)
"""
import os, sys, struct, zlib
sys.path.insert(0, os.path.dirname(__file__))
import byml

GDL = os.path.join(os.path.dirname(__file__), "..", "extracted", "dec", "GameData", "GameDataList.Product.140.byml")

def murmur3_32(data, seed=0):
    if isinstance(data, str): data = data.encode()
    c1, c2 = 0xcc9e2d51, 0x1b873593; h = seed; n = len(data); r = n & ~3
    for i in range(0, r, 4):
        k = struct.unpack_from("<I", data, i)[0]
        k = (k * c1) & 0xFFFFFFFF; k = ((k << 15) | (k >> 17)) & 0xFFFFFFFF; k = (k * c2) & 0xFFFFFFFF
        h ^= k; h = ((h << 13) | (h >> 19)) & 0xFFFFFFFF; h = (h * 5 + 0xe6546b64) & 0xFFFFFFFF
    k = 0; t = n & 3
    if t >= 3: k ^= data[r+2] << 16
    if t >= 2: k ^= data[r+1] << 8
    if t >= 1:
        k ^= data[r]; k = (k * c1) & 0xFFFFFFFF; k = ((k << 15) | (k >> 17)) & 0xFFFFFFFF; k = (k * c2) & 0xFFFFFFFF; h ^= k
    h ^= n; h ^= h >> 16; h = (h * 0x85ebca6b) & 0xFFFFFFFF; h ^= h >> 13; h = (h * 0xc2b2ae35) & 0xFFFFFFFF; h ^= h >> 16
    return h

HASH = murmur3_32

_index = None
def index():
    global _index
    if _index is None:
        data = byml.Byml(open(GDL, "rb").read()).root()["Data"]
        _index = {}
        for typ, entries in data.items():
            for e in entries:
                _index.setdefault(e["Hash"], []).append((typ, e))
    return _index

def lookup(name): return index().get(HASH(name), [])

if __name__ == "__main__":
    for n in sys.argv[1:]:
        print(n, hex(HASH(n)), [(t, {k: v for k, v in e.items() if k != "DefaultValue" or not isinstance(v, list)}) for t, e in lookup(n)])
