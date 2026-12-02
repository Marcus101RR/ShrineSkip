# ShrineSkip

A Tears of the Kingdom mod for the **TotK 1.4.3 recomp**: **activating a shrine also completes it.** When you
activate a shrine at its entrance (the scene where it becomes a travel point), the shrine is marked complete and you
receive its Light of Blessing right away. You never have to go inside.

The shrine stays a normal, completed shrine: blue on the map, a travel point, counted as complete. You can still go
in to collect its chests, and anything you skipped stays there.

## Download

Get `ShrineSkip-v1.0.zip` from the [Releases](https://github.com/Marcus101RR/ShrineSkip/releases) page.

## Requirements

- **The Tears of the Kingdom recomp, game version 1.4.3.** Tested with recomp release 0.5.1.
- **Not for emulators or console as-is.** Three game files get bigger, and the recomp raises their entries in the
  resource size table automatically. Other platforms need a resource size table update for these files, or the game
  won't start.

## Install

1. **Back up your saves first** (`profile\save` in the game folder, or zip the whole `profile` folder).
2. Copy the `ShrineSkip` folder from the zip into the game's `mods` folder, so you have
   `mods\ShrineSkip\romfs\...`.
3. Start the game. `logs\totk.log` should show:
   - `mods: ShrineSkip: 3 files served`
   - `resource size table: ... 3 entries raised for mod files`

To uninstall, delete `mods\ShrineSkip` or switch it off in the in-game Mods menu. Shrines it already completed stay
completed.

## What it does

The shrine activation scene (`Event/EventFlow/DmF_SY_SmallDungeon1Open`) gets these steps after the shrine
registers, before the game autosaves:

1. **Tutorial check.** If the Great Sky Island shrines aren't done yet (the game's own
   `FirstIsland_IsClearAllSmallDungeon` flag), nothing changes and the scene plays as normal.
2. **Find the shrine.** The entrance is asked "are you shrine #N?" for N = 0 to 151.
   - The match is set to `DungeonState.Dungeon<N> = Clear`, the same state the game sets when you finish a shrine.
   - The four Great Sky Island shrines (`Dungeon060` to `Dungeon063`) are never touched, because their endings run
     story scenes.
3. **Light of Blessing.** You receive one, with the usual "You got…" screen.

`RSDB/GameAnalyzedEventInfo` lists the extra flowcharts the scene now uses (`GetPouchContent`,
`OpenActionGuideScreen`). Without that, the activation scene doesn't start.

## Good to know

- **Only new activations.** Shrines you activated before installing stay as they are (activated, not complete).
  The activation scene only plays once per shrine.
- **The Great Sky Island tutorial is protected twice:** the mod is off until the first three tutorial shrines are
  cleared, and the four tutorial shrines are always left alone. This was checked in the patched files, not in a
  playthrough.
- **Crystal shrines** (opened by bringing a crystal) use other scenes, so this mod probably doesn't affect them.
  Not tested.
- **Conflicts:** this mod replaces `Event/EventFlow/DmF_SY_SmallDungeon1Open(.101).bfevfl.zs` and
  `RSDB/GameAnalyzedEventInfo.Product.143.rstbl.byml.zs`. Any other mod that ships one of these files will
  conflict; whichever is higher in the load order wins.

## Tested

- An unactivated shrine (A Spinning Device, `Dungeon048`): the activation scene plays, you get the Light of
  Blessing, and the shrine shows as complete. In the save, only `DungeonState.Dungeon048` changed, from `Appear` to
  `Clear`.
- With the activation scene skipped: same result.
- **Not yet tested in play:** the tutorial checks, the scene's second activation path (`Parts_PostSequence`), and
  crystal shrines.

Bug reports are welcome in [Issues](https://github.com/Marcus101RR/ShrineSkip/issues). Please include your
`logs\totk.log`.

## Building from source

The `tools` folder rebuilds the mod from your own game install. No game files are included in this repository.
See [SOURCE.md](SOURCE.md) for the build steps, what each tool does and what was learned about the game's data.

---

**Note:** this mod is built for the TotK 1.4.3 recomp, which is AI generated, so this project is based on AI
generated content.
