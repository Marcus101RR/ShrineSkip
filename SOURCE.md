# ShrineSkip source

Build tools for the ShrineSkip mod (see `README.md` for the mod itself). Everything is plain Python. They read the
game data from your own recomp install. No game files are included here.

## Requirements

- Python 3.11 or newer
- `pip install zstandard`
- The Tears of the Kingdom recomp, game version 1.4.3 (its `romfs` folder has `romfs.bin` and `index.json`)

## Build the mod

```
set TOTK_ROMFS=C:\path\to\Tears of the Kingdom\romfs
python -P tools\build_mod.py build\ShrineSkip
```

This writes `build\ShrineSkip\romfs\...` (the three files of the release). It extracts the originals from
`romfs.bin`, patches them, checks the result (`verify_patch.py`), and compresses them with the game's zstd
dictionary. Copy `build\ShrineSkip` into the game's `mods` folder.

Test builds: `python -P tools\build_mod.py <out> bless` (blessing only, no clear), `diag` (sets
`DungeonState.Dungeon048 = Enter` before the chain), `noop` (rebuilt files, no behaviour change).

## Tools

| file | what it does |
|---|---|
| `build_mod.py` | extract → patch → verify → compress the mod's three files |
| `patch_shrine_open.py` | patches `DmF_SY_SmallDungeon1Open(.101).bfevfl`: tutorial gate, the 152-shrine chain, the blessing sub flow. Appends new data and rebuilds the relocation table. |
| `verify_patch.py` | checks a patched flow: every pointer relocated, original events unchanged, the chain and locks wired as intended |
| `patch_event_info.py` | adds sub flow flowcharts to an event's `SubFlowList` in `RSDB/GameAnalyzedEventInfo` (BYML) |
| `romfs_extract.py` | extracts files from the recomp's packed `romfs.bin` by regex and decompresses `.zs` with TotK's ZsDic dictionaries |
| `evfl_dump.py` | BFEVFL (v3) reader: dumps actors, entry points and the event graph as text |
| `relt.py` | BFEVFL relocation table (RELT) read/write |
| `byml.py` | BYML v7 reader (little and big endian) |
| `gamedata.py` | GameDataList lookup by name (names are murmur3-32 hashed). Expects `GameData/GameDataList.Product.140.byml` extracted to `extracted\dec\` first: `python -P tools\romfs_extract.py extracted "GameData/GameDataList"` |
| `nso_unpack.py` | unpacks an NSO (`exefs\main`) into a flat image, for searching the game's strings |

Look at an event flow:

```
python -P tools\romfs_extract.py extracted "Event/EventFlow/DmF_SY_SmallDungeon1Open"
python -P tools\evfl_dump.py extracted\dec\Event\EventFlow\DmF_SY_SmallDungeon1Open.101.bfevfl
```

## Things learned along the way

- **Switch/query results:** case **0 = true**, case **1 = false**. For example, `IsClearDungeon` case 0 in
  `DmF_SY_SmallDungeonGoal` is the already-cleared path.
- **Shrine state** is the enum `DungeonState.Dungeon000`…`Dungeon151` (`Hidden, Appear, Open, Enter, Clear`).
  Activating a shrine sets `Open`, finishing it sets `Clear`. `GameDataActor.EventTriggerSetGameDataEnum` can set it
  from any event.
- **`GameSystemActor.EventTriggerSetDungeonClear`** only works inside a shrine. From the entrance it does nothing.
- **Shrine number:** `DgnObj_ZonauShrineEntranceGate_A_01.EventQueryIsSameDungeonNo {DungeonNo: N}` is true when
  the gate's `DungeonIndexStr` is `DungeonNNN`.
- **Sub flows to other flowcharts:** the event's `SubFlowList` in `RSDB/GameAnalyzedEventInfo.Product.143` must
  name every flowchart reachable through them, including indirect ones (`GetPouchContent` calls
  `OpenActionGuideScreen`, which calls `Common`). Otherwise the event doesn't start. This also applies to events
  that call into the patched flowchart: `Dm_SY_0025` (returning a crystal) runs
  `DmF_SY_SmallDungeon1Open<Parts_PostSequence>`, so its row needs the same names (v1.1).
- **Resource size table:** the recomp raises its entries for mod files that grew. Other platforms need the table
  edited by hand.
- **The tutorial flag:** `FirstIsland_IsClearAllSmallDungeon` (BoolExp) is `Dungeon060`, `061` and `062` all
  `Clear`. `Dungeon063` is the fourth Great Sky Island shrine.
- **Data layout:** BFEVFL pointers are absolute file offsets, listed in the RELT. Each RELT entry is a u32 offset
  plus a u32 mask, where bit i marks a u64 pointer at offset + 8·i. The section size is the data end before the
  8-byte alignment padding.
