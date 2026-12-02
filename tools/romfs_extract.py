"""Extract files from the recomp's packed romfs.bin (read-only) and decompress .zs files with TotK's ZsDic dictionaries.

usage: python romfs_extract.py <out_dir> <regex> [<regex> ...]
"""
import json, os, re, struct, sys, io
import zstandard as zstd

# The recomp's packed RomFS folder (romfs.bin + index.json). Set TOTK_ROMFS to <game folder>\romfs.
ROMFS = os.environ.get("TOTK_ROMFS", "")
if not ROMFS or not os.path.isfile(os.path.join(ROMFS, "index.json")):
    sys.exit("Set TOTK_ROMFS to the recomp's romfs folder (the one with romfs.bin and index.json), "
             "e.g. set TOTK_ROMFS=C:\\Games\\Tears of the Kingdom\\romfs")

def load_index():
    with open(os.path.join(ROMFS, "index.json"), "r", encoding="utf-8") as f:
        return {e["path"]: e for e in json.load(f)["files"]}

def read_raw(fh, e):
    fh.seek(e["offset"]); return fh.read(e["size"])

def parse_sarc(data):
    assert data[:4] == b"SARC", data[:4]
    hdr_len, bom = struct.unpack_from("<HH", data, 4)
    data_off = struct.unpack_from("<I", data, 0x0C)[0]
    sfat = 0x14
    assert data[sfat:sfat+4] == b"SFAT"
    count = struct.unpack_from("<H", data, sfat + 6)[0]
    nodes = [struct.unpack_from("<IIII", data, sfat + 12 + i*16) for i in range(count)]
    sfnt = sfat + 12 + count*16
    assert data[sfnt:sfnt+4] == b"SFNT"
    names_base = sfnt + 8
    out = {}
    for h, attr, s, e in nodes:
        name_off = (attr & 0xFFFF) * 4
        n = data[names_base+name_off:data.index(b"\0", names_base+name_off)].decode()
        out[n] = data[data_off+s:data_off+e]
    return out

def dicts(fh, idx):
    raw = zstd.ZstdDecompressor().decompress(read_raw(fh, idx["Pack/ZsDic.pack.zs"]), max_output_size=1 << 26)
    return {k: zstd.ZstdCompressionDict(v) for k, v in parse_sarc(raw).items()}

def pick_dict(path, ds):
    if path.endswith(".bcett.byml.zs"): return ds["bcett.byml.zsdic"]
    if path.endswith(".pack.zs"): return ds["pack.zsdic"]
    return ds["zs.zsdic"]

def main():
    out, pats = sys.argv[1], [re.compile(p) for p in sys.argv[2:]]
    idx = load_index()
    with open(os.path.join(ROMFS, "romfs.bin"), "rb") as fh:
        ds = dicts(fh, idx)
        for p, e in idx.items():
            if not any(r.search(p) for r in pats): continue
            raw = read_raw(fh, e)
            dst = os.path.join(out, "raw", p); os.makedirs(os.path.dirname(dst), exist_ok=True)
            open(dst, "wb").write(raw)
            if p.endswith(".zs"):
                dec = zstd.ZstdDecompressor(dict_data=pick_dict(p, ds)).decompress(raw, max_output_size=1 << 28)
                d2 = os.path.join(out, "dec", p[:-3]); os.makedirs(os.path.dirname(d2), exist_ok=True)
                open(d2, "wb").write(dec)
                print(f"{p}: {len(raw)} -> {len(dec)}")
            else:
                print(f"{p}: {len(raw)}")

if __name__ == "__main__":
    main()
