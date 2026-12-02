"""Add sub flow flowcharts to an event's SubFlowList in RSDB/GameAnalyzedEventInfo (BYML v7).

The game preloads the flowcharts an event's SubFlowList names; a sub flow call into an unlisted one stops the event
from starting. The row's list may be shared with other rows (identical containers are deduplicated), so a new array
is appended at the end of the file and only this row's SubFlowList slot points at it. Every name must already be in
the file's string table.

usage: python patch_event_info.py <in.byml> <out.byml> <event> <flowchart> [<flowchart> ...]
"""
import struct, sys, os
sys.path.insert(0, os.path.dirname(__file__))
import byml

def dict_slot(B, o, key):
    d = B.d; assert d[o] == 0xC1
    n = int.from_bytes(d[o+1:o+4], "little")
    for i in range(n):
        e = o + 4 + 8*i
        if B.keys[int.from_bytes(d[e:e+3], "little")] == key: return e  # entry; value at e+4, type at e+3
    return None

def main():
    src, dst, event, flows = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:]
    d = open(src, "rb").read(); B = byml.Byml(d)
    root = B.root_off; assert d[root] == 0xC0
    n = int.from_bytes(d[root+1:root+4], "little"); vo = root + 4 + ((n + 3) & ~3)
    row = None
    for i in range(n):
        o = struct.unpack_from("<I", d, vo + 4*i)[0]
        e = dict_slot(B, o, "__RowId")
        if B.strs[struct.unpack_from("<I", d, e + 4)[0]] == event: row = o; break
    assert row is not None, f"{event} not found"
    e = dict_slot(B, row, "SubFlowList"); assert e is not None, "row has no SubFlowList (adding the key is not supported)"
    assert d[e + 3] == 0xC0
    cur = B.node(0xC0, struct.unpack_from("<I", d, e + 4)[0])
    names = sorted(set(cur) | set(flows))
    for f in names: assert f in B.strs, f"{f} not in the string table"
    out = bytearray(d)
    while len(out) % 4: out.append(0)
    arr = len(out); k = len(names)
    out += bytes([0xC0]) + k.to_bytes(3, "little") + bytes([0xA0]) * k
    while len(out) % 4: out.append(0)
    for f in names: out += struct.pack("<I", B.strs.index(f))
    struct.pack_into("<I", out, e + 4, arr)
    open(dst, "wb").write(out)
    # check
    r = byml.Byml(bytes(out)).root(); r0 = byml.Byml(d).root()
    diff = [a["__RowId"] for a, b in zip(r0, r) if a != b]
    got = next(x for x in r if x["__RowId"] == event)["SubFlowList"]
    print(f"{event}: SubFlowList {cur} -> {got}; rows changed: {diff}; {len(d)} -> {len(out)} bytes")
    assert diff == [event] and got == names

if __name__ == "__main__":
    main()
