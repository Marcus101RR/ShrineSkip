"""Check a patched shrine-open flow against the original.

- every pointer the reader follows (non-null u64 reads) is in the relocation table, and in range
- the original events are unchanged except the hooks' next; actors unchanged except GameDataActor's new action
- full: each hook walks IsSameDungeonNo 0..151; shrine n sets DungeonState.Dungeon<n> = Clear (Index -1); every
  path reaches the blessing sub flow, which continues to the hook's original next

usage: python verify_patch.py <orig.bfevfl> <patched.bfevfl> [full|bless|noop]
"""
import struct, sys, os
sys.path.insert(0, os.path.dirname(__file__))
import evfl_dump as E
import relt as RL
from patch_shrine_open import LOCKED

def pointer_check(path):
    reads = []
    orig_u64 = E.R.u64
    def u64(self, o):
        v = orig_u64(self, o)
        if v: reads.append((o, v))
        return v
    E.R.u64 = u64
    try: E.parse(path)
    finally: E.R.u64 = orig_u64
    d = open(path, "rb").read(); _, pos = RL.read_relt(d); P = set(pos)
    missing = sorted({o for o, v in reads if o not in P and o >= 0x20})
    bad = [o for o in P if struct.unpack_from("<Q", d, o)[0] >= len(d)]
    return len(set(o for o, _ in reads)), missing, bad

BLESS = {"ActorName": "Obj_DungeonClearSeal", "IsSuccess": True}

def main():
    a, b = sys.argv[1], sys.argv[2]
    mode = sys.argv[3] if len(sys.argv) > 3 else "full"
    for p in (a, b):
        n, missing, bad = pointer_check(p)
        print(f"{os.path.basename(p)}: {n} pointers followed, {len(missing)} not relocated, {len(bad)} out of range")
        assert not missing and not bad
    A, B = E.parse(a)[0], E.parse(b)[0]
    ne = len(A["events"])
    strip = lambda ev: {k: v for k, v in ev.items() if k not in ("idx", "next")}
    for i in range(ne): assert strip(A["events"][i]) == strip(B["events"][i]), i
    changed = [i for i in range(ne) if A["events"][i].get("next") != B["events"][i].get("next")]
    for x, y in zip(A["actors"], B["actors"]):
        if x != y:
            assert x["name"] == "GameDataActor" and y["actions"][:-1] == x["actions"] \
                and y["queries"][:len(x["queries"])] == x["queries"], x["name"]
            print("  actor", x["name"], "+", y["actions"][-1], "+", y["queries"][len(x["queries"]):])
    print("hooks rerouted:", changed)
    assert (changed == []) == (mode == "noop")
    act = lambda ev: B["actors"][ev["actor"]]
    for i in changed:
        orig_next = A["events"][i]["next"]; j = B["events"][i]["next"]
        cleared = {}
        if mode == "full":
            g = B["events"][j]
            assert g["type"] == 1 and act(g)["name"] == "GameDataActor" \
                and act(g)["queries"][g["query"]] == "EventQueryIsGameDataBoolExp" \
                and g["params"] == {"GameDataName": "FirstIsland_IsClearAllSmallDungeon"}, g
            gc = dict(g["cases"]); assert gc[1] == orig_next, gc   # false: unmodded flow
            print(f"  {i}: tutorial gate FirstIsland_IsClearAllSmallDungeon: true -> chain, false -> {orig_next}")
            j = gc[0]
        if mode == "diag":
            mk = B["events"][j]
            assert act(mk)["actions"][mk["action"]] == "EventTriggerSetGameDataEnum" and mk["params"] == \
                {"GameDataName": "DungeonState.Dungeon048", "Index": -1, "Value": "Enter"}, mk
            print(f"  {i}: marker DungeonState.Dungeon048 = Enter")
            j = mk["next"]
        locked = []; bl = None
        if mode in ("full", "diag"):
            for n in range(152):
                ev = B["events"][j]
                assert ev["type"] == 1 and act(ev)["queries"][ev["query"]] == "EventQueryIsSameDungeonNo" \
                    and ev["params"] == {"DungeonNo": n}, (n, ev)
                cases = dict(ev["cases"]); j = cases[1]   # query results: 0 = true (same shrine), 1 = false
                if n in LOCKED:
                    assert cases[0] == orig_next, (n, cases)  # tutorial shrine: unmodded flow
                    locked.append(n); continue
                st = B["events"][cases[0]]
                assert act(st)["name"] == "GameDataActor" and act(st)["actions"][st["action"]] == "EventTriggerSetGameDataEnum"
                cleared[n] = st["params"]; bl_from_set = st["next"]
                if bl is None: bl = bl_from_set
                assert bl_from_set == bl
            assert j == bl
            for n, p in cleared.items():
                assert p == {"GameDataName": f"DungeonState.Dungeon{n:03d}", "Index": -1, "Value": "Clear"}, p
        ev = B["events"][j]
        assert ev["type"] == 4 and (ev["flowchart"], ev["entry"]) == ("GetPouchContent", "GetPouchContentByActorName")
        assert ev["params"] == BLESS and ev["next"] == orig_next
        if mode in ("full", "diag"): assert locked == list(LOCKED) and len(cleared) == 152 - len(LOCKED)
        print(f"  {i}: {'152 shrine checks -> ' if cleared else ''}blessing -> {orig_next}; "
              f"locked (unmodded) {locked}; e.g. {cleared.get(48)}")
    print("events:", ne, "->", len(B["events"]), f"| OK ({mode})")

if __name__ == "__main__":
    main()
