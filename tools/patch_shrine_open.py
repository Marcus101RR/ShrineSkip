"""Patch DmF_SY_SmallDungeon1Open(.101).bfevfl: activating a shrine also clears it and gives a Light of Blessing.

After every `DgnObj_ZonauShrineEntranceGate_A_01.EventTriggerSetOpenOwnGameData` event (the step that registers the
shrine and sets DungeonState.Dungeon<N> = Open), the flow runs, before its original next step (the autosave):
  1. a chain over N = 0..151: SWITCH gate.EventQueryIsSameDungeonNo {DungeonNo: N}
        yes -> GameDataActor.EventTriggerSetGameDataEnum {GameDataName: DungeonState.Dungeon<NNN>, Index: -1,
               Value: Clear} -> 2
        no  -> next N (after the last: -> 2)
     (GameSystemActor.EventTriggerSetDungeonClear, the goal scene's own step, does nothing outside the shrine.)
  2. SUBFLOW GetPouchContent<GetPouchContentByActorName> {ActorName: Obj_DungeonClearSeal, IsSuccess: true}
     (the goal scene's Light of Blessing step)

The original bytes are kept; new structures (strings, GameDataActor's action list, the events array, params
containers, entry point sub-flow lists) are appended after the old data, and the relocation table is rebuilt at the
end with every old pointer position plus the new ones. Parameter dictionaries are reused from containers already in
the file with the same keys (DungeonNo; Value/Index/GameDataName).

usage: python patch_shrine_open.py <in.bfevfl> <out.bfevfl> [full|bless|noop]
  full  = hook -> clear chain -> blessing -> next
  bless = hook -> blessing -> next (no clear)
  noop  = everything written, nothing leads to it
"""
import struct, sys, os
sys.path.insert(0, os.path.dirname(__file__))
import evfl_dump as E
import relt as RL

EV = 0x28  # event size
NUM_SHRINES = 152  # DungeonState.Dungeon000 .. Dungeon151
# Great Sky Island tutorial shrines: their goal scene runs story events (RaulAppear_Clear1stSmallDungeon,
# Golem_GiveBattery, Clear4thDungeon, the FirstIsland_IsClearSmallDungeon60And61.. flags). Activating one of them
# keeps the original behaviour: no clear, no blessing.
LOCKED = (60, 61, 62, 63)
# Second lock, before the chain: nothing happens until the game's own flag for "all four Great Sky Island shrines
# cleared" is true (the goal scene queries it the same way).
TUTORIAL_DONE = "FirstIsland_IsClearAllSmallDungeon"
OPEN_ACTION = "EventTriggerSetOpenOwnGameData"
SET_ENUM = "EventTriggerSetGameDataEnum"
SAME_DNO = "EventQueryIsSameDungeonNo"

class Out:
    def __init__(s, base):
        s.b = bytearray(base); s.ptrs = []  # new pointer positions
    def align(s, a):
        while len(s.b) % a: s.b.append(0)
    def put(s, data, a=8):
        s.align(a); o = len(s.b); s.b += data; return o
    def string(s, text):
        raw = text.encode("utf-8")
        return s.put(struct.pack("<H", len(raw)) + raw + b"\0", 2)
    def u16(s, o, v): struct.pack_into("<H", s.b, o, v)
    def u32(s, o, v): struct.pack_into("<I", s.b, o, v)
    def ptr(s, o, v):
        struct.pack_into("<Q", s.b, o, v); s.ptrs.append(o)
    def container(s, dic, items):
        """items: [(type, value)] in the dictionary's key order. 2 int, 3 bool, 5 string (value = string offset)."""
        c = s.put(bytes(0x10 + 8*len(items)))
        s.b[c] = 1; s.u16(c + 2, len(items)); s.ptr(c + 8, dic)
        for k, (t, v) in enumerate(items):
            it = s.put(bytes(0x18))
            s.b[it] = t; s.u16(it + 2, 1)
            if t == 5: s.ptr(it + 0x10, v)
            else: s.u32(it + 0x10, v & 0xFFFFFFFF)
            s.ptr(c + 0x10 + 8*k, it)
        return c

def reach(events, start):
    seen, todo = set(), [start]
    while todo:
        i = todo.pop()
        if i == 0xFFFF or i in seen: continue
        seen.add(i); ev = events[i]
        if ev["type"] in (0, 3, 4): todo.append(ev["next"])
        elif ev["type"] == 1: todo += [t for _, t in ev["cases"]]
        elif ev["type"] == 2: todo += ev["forks"] + [ev["join"]]
    return seen

def find_dict(r, fc, keys):
    """A params dictionary already in the file with exactly these keys -> (dict offset, its key order)."""
    evp = r.u64(r.u64(r.u64(0x28)) + 0x30)
    for i, ev in enumerate(fc["events"]):
        cp = r.u64(evp + EV*i + 0x10) if ev["type"] in (0, 1, 4) else 0
        if cp and r.u8(cp) == 1:
            dp = r.u64(cp + 8); ks = r.dic(dp)
            if sorted(ks) == sorted(keys): return dp, ks
    raise LookupError(keys)

def add_action(o, r, actors, ap, idx, name):
    a_off = ap + 0x38 * idx
    n = r.u16(a_off + 0x30); old = r.u64(a_off + 0x18)
    if name in actors[idx]["actions"]: return actors[idx]["actions"].index(name)
    s = o.string(name)
    lst = o.put(bytes(8 * (n + 1)))
    for k in range(n): o.ptr(lst + 8*k, r.u64(old + 8*k))
    o.ptr(lst + 8*n, s)
    struct.pack_into("<Q", o.b, a_off + 0x18, lst)  # position already relocated
    o.u16(a_off + 0x30, n + 1)
    return n

def add_query(o, r, actors, ap, idx, name):
    a_off = ap + 0x38 * idx
    n = r.u16(a_off + 0x32); old = r.u64(a_off + 0x20)
    if name in actors[idx]["queries"]: return actors[idx]["queries"].index(name)
    s = o.string(name)
    lst = o.put(bytes(8 * (n + 1)))
    for k in range(n): o.ptr(lst + 8*k, r.u64(old + 8*k))
    o.ptr(lst + 8*n, s)
    if old: struct.pack_into("<Q", o.b, a_off + 0x20, lst)  # position already relocated
    else: o.ptr(a_off + 0x20, lst)
    o.u16(a_off + 0x32, n + 1)
    return n

def main():
    src, dst = sys.argv[1], sys.argv[2]
    mode = sys.argv[3] if len(sys.argv) > 3 else "full"
    assert mode in ("full", "bless", "noop", "diag"), mode
    # diag: hook -> DungeonState.Dungeon048 = Enter (unconditional marker) -> the full chain -> blessing.
    # The save then reads Clear (chain matched), Enter (writes work, no match) or Open (writes do not stick).
    d = open(src, "rb").read()
    fc = E.parse(src)[0]; r = fc["r"]
    FC = r.u64(r.u64(0x28))
    relt_off, old_ptrs = RL.read_relt(d)
    data_end = struct.unpack_from("<I", d, relt_off + 0x1C)[0]

    actors = fc["actors"]; ap = r.u64(FC + 0x28)
    gate = next(i for i, a in enumerate(actors) if a["name"] == "DgnObj_ZonauShrineEntranceGate_A_01")
    gda = next(i for i, a in enumerate(actors) if a["name"] == "GameDataActor" and not a["sub"])
    open_act = actors[gate]["actions"].index(OPEN_ACTION)
    same_q = actors[gate]["queries"].index(SAME_DNO)
    hooks = [ev for ev in fc["events"] if ev["type"] == 0 and ev["actor"] == gate and ev["action"] == open_act]
    assert hooks, "no SetOpenOwnGameData event"
    dic_dno, _ = find_dict(r, fc, ["DungeonNo"])
    dic_gd, gd_keys = find_dict(r, fc, ["Value", "Index", "GameDataName"])

    o = Out(d[:data_end])
    set_enum = add_action(o, r, actors, ap, gda, SET_ENUM)
    is_boolexp = add_query(o, r, actors, ap, gda, "EventQueryIsGameDataBoolExp")
    # {GameDataName: FirstIsland_IsClearAllSmallDungeon}: the goal scene's one-key dictionary
    dic_gdn = o.put(b"DIC " + struct.pack("<I", 1) + bytes(16 * 2))
    for k, (bit, left, right, name) in enumerate([(0xFFFFFFFF, 1, 0, ""), (0, 0, 1, "GameDataName")]):
        e = dic_gdn + 8 + 16*k
        o.u32(e, bit); o.u16(e + 4, left); o.u16(e + 6, right); o.ptr(e + 8, o.string(name))
    cont_gate = o.container(dic_gdn, [(5, o.string(TUTORIAL_DONE))])

    # --- shared strings and params
    s = {t: o.string(t) for t in ("", "GetPouchContent", "GetPouchContentByActorName", "ActorName", "IsSuccess",
                                  "Obj_DungeonClearSeal", "Clear")}
    # blessing params {ActorName, IsSuccess}: the goal scene's dictionary (no such container in this file)
    dic_bless = o.put(b"DIC " + struct.pack("<I", 2) + bytes(16 * 3))
    for k, (bit, left, right, name) in enumerate([(0xFFFFFFFF, 1, 0, ""), (0, 0, 2, "ActorName"), (1, 1, 2, "IsSuccess")]):
        e = dic_bless + 8 + 16*k
        o.u32(e, bit); o.u16(e + 4, left); o.u16(e + 6, right); o.ptr(e + 8, s[name])
    cont_bless = o.container(dic_bless, [(5, s["Obj_DungeonClearSeal"]), (3, 0x80000001)])
    cont_dno, cont_set = [], []
    for n in range(NUM_SHRINES):
        cont_dno.append(o.container(dic_dno, [(2, n)]))
        vals = {"Value": (5, s["Clear"]), "Index": (2, -1), "GameDataName": (5, o.string(f"DungeonState.Dungeon{n:03d}"))}
        cont_set.append(o.container(dic_gd, [vals[k] for k in gd_keys]))

    # --- events: copy the array, append per hook: 152 switches, 152 sets, 1 blessing
    ep_old = r.u64(FC + 0x30); ne = r.u16(FC + 0x16)
    per = 2*NUM_SHRINES + 2 + (mode == "diag")  # switches, sets, blessing, tutorial gate (+ diag marker)
    total = ne + per*len(hooks)
    assert total < 0xFFFF
    ep_new = o.put(d[ep_old:ep_old + EV*ne] + bytes(EV * per * len(hooks)))
    for p in old_ptrs:  # pointer fields inside the copied events
        if ep_old <= p < ep_old + EV*ne: o.ptrs.append(ep_new + (p - ep_old))
    events = [dict(ev) for ev in fc["events"]] + [None] * (per * len(hooks))
    new_subflows = []
    for k, h in enumerate(hooks):
        b0 = ne + per*k
        sw = lambda n: b0 + n
        st = lambda n: b0 + NUM_SHRINES + n
        bl = b0 + 2*NUM_SHRINES
        for n in range(NUM_SHRINES):
            # switch: gate.IsSameDungeonNo {DungeonNo: n} -> case 0 (TRUE): set, case 1 (false): next switch (or
            # blessing). Query results are 0 = true, 1 = false: the goal scene's IsClearDungeon case 0 is the
            # already-cleared path, CheckCurrentBancWorkPath Dungeon060 case 0 plays that shrine's animation.
            # (a locked shrine's match goes straight to the hook's original next: the unmodded flow)
            e = ep_new + EV*sw(n); no = sw(n + 1) if n + 1 < NUM_SHRINES else bl
            yes = h["next"] if n in LOCKED else st(n)
            cases = o.put(struct.pack("<IHH", 0, yes, 0) + struct.pack("<IHH", 1, no, 0))
            o.ptr(e, o.string(f"ShrineSkip{k}_Is{n:03d}")); o.b[e + 8] = 1; o.u16(e + 0xA, 2)
            o.u16(e + 0xC, gate); o.u16(e + 0xE, same_q); o.ptr(e + 0x10, cont_dno[n]); o.ptr(e + 0x18, cases)
            events[sw(n)] = dict(type=1, cases=[(0, yes), (1, no)])
            # set: DungeonState.Dungeon<n> = Clear -> blessing
            e = ep_new + EV*st(n)
            o.ptr(e, o.string(f"ShrineSkip{k}_Clear{n:03d}")); o.b[e + 8] = 0; o.u16(e + 0xA, bl)
            o.u16(e + 0xC, gda); o.u16(e + 0xE, set_enum); o.ptr(e + 0x10, cont_set[n])
            events[st(n)] = dict(type=0, next=bl)
        e = ep_new + EV*bl
        o.ptr(e, o.string(f"ShrineSkip{k}_Blessing")); o.b[e + 8] = 4; o.u16(e + 0xA, h["next"])
        o.ptr(e + 0x10, cont_bless); o.ptr(e + 0x18, s["GetPouchContent"]); o.ptr(e + 0x20, s["GetPouchContentByActorName"])
        events[bl] = dict(type=4, next=h["next"])
        # tutorial gate: IsGameDataBoolExp {FirstIsland_IsClearAllSmallDungeon} -> case 0 (true): the chain,
        # case 1 (false, still on the Great Sky Island): the hook's original next, the unmodded flow
        gt = bl + 1; e = ep_new + EV*gt
        cases = o.put(struct.pack("<IHH", 0, sw(0), 0) + struct.pack("<IHH", 1, h["next"], 0))
        o.ptr(e, o.string(f"ShrineSkip{k}_TutorialDone")); o.b[e + 8] = 1; o.u16(e + 0xA, 2)
        o.u16(e + 0xC, gda); o.u16(e + 0xE, is_boolexp); o.ptr(e + 0x10, cont_gate); o.ptr(e + 0x18, cases)
        events[gt] = dict(type=1, cases=[(0, sw(0)), (1, h["next"])])
        first = {"full": gt, "bless": bl, "noop": h["next"], "diag": bl + 2}[mode]
        if mode == "diag":
            mk = bl + 2; e = ep_new + EV*mk
            vals = {"Value": (5, o.string("Enter")), "Index": (2, -1), "GameDataName": (5, o.string("DungeonState.Dungeon048"))}
            o.ptr(e, o.string(f"ShrineSkip{k}_DiagMarker")); o.b[e + 8] = 0; o.u16(e + 0xA, sw(0))
            o.u16(e + 0xC, gda); o.u16(e + 0xE, set_enum); o.ptr(e + 0x10, o.container(dic_gd, [vals[x] for x in gd_keys]))
            events[mk] = dict(type=0, next=sw(0))
        o.u16(ep_new + EV*h["idx"] + 0xA, first); events[h["idx"]]["next"] = first
        new_subflows.append(bl)
    struct.pack_into("<Q", o.b, FC + 0x30, ep_new)  # position already relocated
    o.u16(FC + 0x16, total)

    # --- entry points: add the new sub flow events reachable from each one to its sub-flow list
    epp = fc["epp"]
    for i, n in enumerate(fc["entry_names"]):
        p = epp + 0x20*i; main_ev = r.u16(p + 0x1C)
        add = [x for x in new_subflows if x in reach(events, main_ev)]
        if not add: continue
        cnt = r.u16(p + 0x18); old = [r.u16(r.u64(p) + 2*k) for k in range(cnt)]
        lst = o.put(struct.pack(f"<{cnt + len(add)}H", *(old + add)))
        o.ptr(p, lst); o.u16(p + 0x18, cnt + len(add))
        print(f"  entry {n}: sub flows {old} -> {old + add}")

    # --- relocation table + header
    o.align(4); end = len(o.b); o.align(8)
    table = len(o.b)
    o.b += RL.build_relt(old_ptrs + o.ptrs, table, end)
    o.u32(0x18, table); o.u32(0x1C, len(o.b))
    open(dst, "wb").write(o.b)
    print(f"{os.path.basename(src)} [{mode}]: hooks at events {[h['idx'] for h in hooks]}, events {ne} -> {total}, "
          f"{len(d)} -> {len(o.b)} bytes")

if __name__ == "__main__":
    main()
