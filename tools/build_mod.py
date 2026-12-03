"""Build the ShrineSkip mod folder: extract the shrine-open flows from the game, patch, verify, compress with TotK's
zs.zsdic dictionary.

usage: python build_mod.py <out mod folder>      (e.g. build/ShrineSkip)
"""
import os, sys, subprocess, tempfile
sys.path.insert(0, os.path.dirname(__file__))
import zstandard as zstd
import romfs_extract as X

FILES = ["Event/EventFlow/DmF_SY_SmallDungeon1Open.bfevfl.zs", "Event/EventFlow/DmF_SY_SmallDungeon1Open.101.bfevfl.zs"]
HERE = os.path.dirname(os.path.abspath(__file__))

def main():
    out = sys.argv[1]
    mode = sys.argv[2] if len(sys.argv) > 2 else "full"   # full | clear | bless | noop (test builds)
    idx = X.load_index()
    with open(os.path.join(X.ROMFS, "romfs.bin"), "rb") as fh, tempfile.TemporaryDirectory() as tmp:
        ds = X.dicts(fh, idx)
        for path in FILES:
            raw = X.read_raw(fh, idx[path])
            orig = zstd.ZstdDecompressor(dict_data=ds["zs.zsdic"]).decompress(raw, max_output_size=1 << 28)
            a, b = os.path.join(tmp, "orig.bfevfl"), os.path.join(tmp, "patched.bfevfl")
            open(a, "wb").write(orig)
            for script, args in (("patch_shrine_open.py", [a, b, mode]), ("verify_patch.py", [a, b, mode])):
                subprocess.run([sys.executable, "-P", os.path.join(HERE, script)] + args, check=True,
                               stdout=subprocess.DEVNULL)
            patched = open(b, "rb").read()
            comp = zstd.ZstdCompressor(level=19, dict_data=ds["zs.zsdic"]).compress(patched)
            assert zstd.ZstdDecompressor(dict_data=ds["zs.zsdic"]).decompress(comp) == patched
            dst = os.path.join(out, "romfs", path); os.makedirs(os.path.dirname(dst), exist_ok=True)
            open(dst, "wb").write(comp)
            print(f"{path}: {len(orig)} -> {len(patched)} bytes, {len(comp)} compressed")
        # the event's preloaded sub flow list must name GetPouchContent, or the event does not start
        if mode == "noop": return
        path = "RSDB/GameAnalyzedEventInfo.Product.143.rstbl.byml.zs"
        orig = zstd.ZstdDecompressor(dict_data=ds["zs.zsdic"]).decompress(X.read_raw(fh, idx[path]), max_output_size=1 << 28)
        a = os.path.join(tmp, "info.byml")
        open(a, "wb").write(orig)
        # The list must be transitive: GetPouchContent calls OpenActionGuideScreen, which calls Common (the goal scene
        # lists all three). DmF_SY_SmallDungeon1Open already lists Common.
        # Dm_SY_0025 (returning a crystal to its altar) runs DmF_SY_SmallDungeon1Open<Parts_PostSequence>, which
        # holds the second hook, so it needs the same sub flows preloaded, Common included, or the event stalls.
        for event in ("DmF_SY_SmallDungeon1Open", "Dm_SY_0025"):
            b = a + "." + event
            subprocess.run([sys.executable, "-P", os.path.join(HERE, "patch_event_info.py"), a, b,
                            event, "Common", "GetPouchContent", "OpenActionGuideScreen"], check=True)
            a = b
        patched = open(a, "rb").read()
        comp = zstd.ZstdCompressor(level=19, dict_data=ds["zs.zsdic"]).compress(patched)
        assert zstd.ZstdDecompressor(dict_data=ds["zs.zsdic"]).decompress(comp) == patched
        dst = os.path.join(out, "romfs", path); os.makedirs(os.path.dirname(dst), exist_ok=True)
        open(dst, "wb").write(comp)
        print(f"{path}: {len(orig)} -> {len(patched)} bytes, {len(comp)} compressed")

if __name__ == "__main__":
    main()
