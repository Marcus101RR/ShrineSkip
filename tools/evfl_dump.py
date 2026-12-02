"""Minimal BFEVFL (v3, TotK) reader: dumps actors, entry points and the event graph as text.

usage: python evfl_dump.py <file.bfevfl> [--graph]
"""
import struct, sys

class R:
    def __init__(s, d): s.d = d
    def u8(s, o): return s.d[o]
    def u16(s, o): return struct.unpack_from("<H", s.d, o)[0]
    def u32(s, o): return struct.unpack_from("<I", s.d, o)[0]
    def i32(s, o): return struct.unpack_from("<i", s.d, o)[0]
    def f32(s, o): return struct.unpack_from("<f", s.d, o)[0]
    def u64(s, o): return struct.unpack_from("<Q", s.d, o)[0]
    def s(s, o):
        p = s.u64(o)
        if p == 0: return None
        n = s.u16(p); return s.d[p+2:p+2+n].decode("utf-8", "replace")
    def strat(s, p):
        n = s.u16(p); return s.d[p+2:p+2+n].decode("utf-8", "replace")
    def dic(s, p):
        if p == 0: return []
        n = s.u32(p + 4)
        return [s.s(p + 8 + 16*(i+1) + 8) for i in range(n)]

TYPES = {0: "arg", 1: "container", 2: "int", 3: "bool", 4: "float", 5: "string", 6: "wstring",
         7: "int[]", 8: "bool[]", 9: "float[]", 10: "string[]", 11: "wstring[]", 12: "actor"}

def container(r, p):
    if p == 0: return None
    t = r.u8(p); n = r.u16(p + 2)
    keys = r.dic(r.u64(p + 8))
    out = {}
    for i in range(n):
        ip = r.u64(p + 0x10 + 8*i)
        out[keys[i]] = value(r, ip)
    return out

def value(r, ip):
    t = r.u8(ip); n = r.u16(ip + 2); v = ip + 0x10
    if t == 0: return ("arg", r.s(v))
    if t == 1: return container(r, ip)
    if t == 2: return r.i32(v)
    if t == 3: return bool(r.u32(v))
    if t == 4: return r.f32(v)
    if t in (5, 6): return r.s(v)
    if t == 7: return [r.i32(v + 4*i) for i in range(n)]
    if t == 8: return [bool(r.u32(v + 4*i)) for i in range(n)]
    if t == 9: return [r.f32(v + 4*i) for i in range(n)]
    if t in (10, 11): return [r.s(v + 8*i) for i in range(n)]
    if t == 12: return ("actor", r.s(v), r.s(v + 8))
    return (f"?type{t}", n)

def parse(path):
    d = open(path, "rb").read(); r = R(d)
    assert d[:6] == b"BFEVFL"
    fc = r.u64(0x20 + 0x8 * 0) if False else None
    # file header: 0x20 num flowcharts(u16) ... ; flowchart ptr table at 0x28
    nfc = r.u16(0x20)
    fcs = [r.u64(r.u64(0x28) + 8*i) for i in range(nfc)]
    res = []
    for fc in fcs:
        assert d[fc:fc+4] == b"EVFL"
        na, nac, nq, ne, nep = (r.u16(fc + 0x10 + 2*i) for i in range(5))
        name = r.s(fc + 0x20)
        ap, ep, edp, epp = r.u64(fc + 0x28), r.u64(fc + 0x30), r.u64(fc + 0x38), r.u64(fc + 0x40)
        actors = []
        for i in range(na):
            a = ap + 0x38*i
            acts = [r.s(r.u64(a + 0x18) + 8*j) for j in range(r.u16(a + 0x30))]
            qs = [r.s(r.u64(a + 0x20) + 8*j) for j in range(r.u16(a + 0x32))]
            actors.append(dict(name=r.s(a), sub=r.s(a + 8), arg=r.s(a + 0x10), actions=acts, queries=qs,
                               params=container(r, r.u64(a + 0x28))))
        events = []
        for i in range(ne):
            e = ep + 0x28*i; t = r.u8(e + 8)
            ev = dict(idx=i, name=r.s(e), type=t)
            if t == 0:
                ev.update(next=r.u16(e + 0xA), actor=r.u16(e + 0xC), action=r.u16(e + 0xE), params=container(r, r.u64(e + 0x10)))
            elif t == 1:
                nc = r.u16(e + 0xA); cp = r.u64(e + 0x18)
                ev.update(actor=r.u16(e + 0xC), query=r.u16(e + 0xE), params=container(r, r.u64(e + 0x10)),
                          cases=[(r.u32(cp + 8*k), r.u16(cp + 8*k + 4)) for k in range(nc)])
            elif t == 2:
                nf = r.u16(e + 0xA); fp = r.u64(e + 0x10)
                ev.update(join=r.u16(e + 0xC), forks=[r.u16(fp + 2*k) for k in range(nf)])
            elif t == 3:
                ev.update(next=r.u16(e + 0xA))
            elif t == 4:
                ev.update(next=r.u16(e + 0xA), params=container(r, r.u64(e + 0x10)), flowchart=r.s(e + 0x18), entry=r.s(e + 0x20))
            events.append(ev)
        ep_names = r.dic(edp)
        eps = []
        for i in range(nep):
            p = epp + 0x18*i
            eps.append((ep_names[i], r.u16(p + 0x14) if False else None, p))
        res.append(dict(name=name, actors=actors, events=events, entry_names=ep_names, epp=epp, r=r))
    return res

def entry_main(r, epp, i):
    # entry point: sub_flow_event_indices ptr(8), variable defs dict ptr(8), variable defs ptr(8), num_subflow u16, num_vars u16, main_event_idx u16
    p = epp + 0x20*i
    return p

def fmt_ev(fc, ev):
    A = fc["actors"]
    if ev["type"] == 0:
        a = A[ev["actor"]]
        return f"ACTION {a['name']}" + (f"[{a['sub']}]" if a['sub'] else "") + f".{a['actions'][ev['action']]} {ev['params'] or ''} -> {nx(ev['next'])}"
    if ev["type"] == 1:
        a = A[ev["actor"]]
        return f"SWITCH {a['name']}" + (f"[{a['sub']}]" if a['sub'] else "") + f".{a['queries'][ev['query']]} {ev['params'] or ''} cases={[(v, nx(t)) for v, t in ev['cases']]}"
    if ev["type"] == 2: return f"FORK {[nx(f) for f in ev['forks']]} join={ev['join']}"
    if ev["type"] == 3: return f"JOIN -> {nx(ev['next'])}"
    if ev["type"] == 4: return f"SUBFLOW {ev['flowchart'] or ''}<{ev['entry']}> {ev['params'] or ''} -> {nx(ev['next'])}"

def nx(i): return "END" if i == 0xFFFF else i

def main():
    path = sys.argv[1]
    for fc in parse(path):
        print("FLOWCHART", fc["name"])
        print("-- actors")
        for i, a in enumerate(fc["actors"]):
            print(f"  [{i}] {a['name']} sub={a['sub']!r} arg={a['arg']!r} params={a['params']}")
            print(f"       actions={a['actions']}")
            print(f"       queries={a['queries']}")
        print("-- entry points", fc["entry_names"])
        print("-- events")
        for ev in fc["events"]:
            print(f"  {ev['idx']:3} {ev['name']}: {fmt_ev(fc, ev)}")

if __name__ == "__main__":
    main()
