# In-game scenario tests

Automated play tests: each scenario generates a seed, patches a ROM with the real AP client, runs the
**real launcher and connector** in BizHawk, and plays a Lua script with no human input. Connected
scenarios also start `ArchipelagoServer` and the BizHawk client, so checks and receipts go through AP.

```
py -3 tools\ingame\run_all.py                       # every scenario (~2.5 min)
py -3 tools\ingame\run_ingame.py starter            # one scenario
py -3 tools\ingame\run_ingame.py starter --set game_mode=nuzlocke --seed 7 --frames 100000
```
Prerequisites: `dist\Nuz` built and its apworld installed in `env\Archipelago-0.6.8` (README "Build").
Results, screenshots, logs and the generated seed go to `env\ingame\<scenario>_<time>\`
(`results\scenario.log`, `results.tsv`, `*.png`, `server.log`, `client.log`, `launcher.log`).

## One-button launcher tests
`run_all.py` also runs `run_play.py --flow solo` and `--flow hostjoin`: the real
`ArchipelagoLauncher.exe "Pokemon Nuz'" -- --solo/--host/--slot ...` command-line paths of
`apworld/pokemon_nuz/play.py`, with `NUZ_PLAY_TEST_WRAPPER` chaining the scenario wrapper
(`play/*.lua`). `NUZ_PLAY_GUI_SELFTEST=<dir>` makes the GUI capture its windows (BMP) and exit.

## Files
- `run_ingame.py` — one run: YAML (`base.yaml` + pins) → generate → patch → `mapdata.py` → pack copy
  with `nuz_test_wrapper.lua` in place of `connector_nuz.lua` (the real one is chained) → launcher.
- `nuz_test_wrapper.lua` — the `T` API: memory, input (`press`, `hold`, `until_`, `until_real`),
  party/bag reads, `check`, `shot`, `request` (server console command), `server_log_has`, `make_strong`.
- `nav.lua` — `T.where`, `T.go(x,y)` (BFS on ROM collision), `T.travel(map)` (warps + connections),
  `T.face`, `T.interact`, `T.clear_text`; stops for battles (`T.on_battle`).
- `mapdata.py` — per-ROM map data (collision grid, warps, connections, NPCs) from the patched ROM.
- `scenarios\*.lua` — first line pins options: `-- [connected] options: key=value ...`; a line
  `-- then: <scenario>` adds a second phase: BizHawk closes, the launcher starts again on the same ROM and profile
  (the game must continue from its save) and runs that scenario (results in `results_<scenario>\`).
  `common.lua` has `new_game`, `get_starter`, `battle`.

## RAM facts used (this build, LeafGreen Rev 1 + Nuz)
| What | Where |
|---|---|
| SaveBlock1 / 2 pointers | `0x03004f58` / `0x03004f5c` |
| in overworld (`gMain.inOverworld`, AP guard) | `0x03003078` == 1 |
| script running (global script context mode) | `0x03000eb1` != 0 |
| player object (localId 0xFF), facing `+0x18`, frozen bit 8 | scanned, `0x020370dc` |
| party (`gPlayerParty`, 100 B each, stats plain at `+0x56..`) | `0x02024298` |
| bag pockets table (`gBagPockets`, items at sb1+0x360, key sb1+0x540) | `0x02039b30` |
| event flags (`T.flag(id)`; AP FRLG layout, **not** vanilla `+0xEE0`) | `sb1+0x1130` |
| battle mons (`gBattleMons`; a controller copy exists first) | scanned, 999-stat pattern |
`sb1+0x310` is the PC item box (starts with a Potion), not the bag. Flags used: `0x828` has a Pokemon,
`0x829` Pokedex, `0x262` parcel delivered, `0x820..` badges.

## Limits
- `T.make_strong()` is test-only (sets plain battle stats to 999) so fights are not RNG.
- Waits for the AP client use real time (`until_real`): the emulator runs unthrottled.
- Navigation does not surf, cut or use ledges backwards; scripts that need specific answers
  (yes/no) need explicit inputs in the scenario.

## Journey (longer run)
`journey` (Challenge mode, Pokemon-only items) plays Route 1 (5 wild wins) → Viridian Mart parcel → Oak (Pokedex)
→ Viridian Forest (all 5 trainers) → Pewter Gym (Brock, Boulder Badge) → manual save, then phase 2
`journey_resume` restarts the launcher, continues the save and compares place, badge, Pokedex and team.
Zones are a per-seed selection: `T.zone_in_seed(zone)` reads the seed's spoiler, and a zone check is expected from
the server only when the seed has it. Helpers: `T.grind(n)`, `T.fight_trainer(obj)`, `T.objects()`,
`T.save_game()` (Start menu, waits for the save bridge to publish), `T.commits`, `T.write_state`/`read_state`.
`T.travel` plans over (map, arrival point): a map split by ledges or trees (Route 2) is only left by exits
reachable from where the player is.

## Battles, speed and stall hunting
- `T.on_battle` (nav.lua) flees wild battles (`T.wild = 'fight'` fights them twice first) and attacks in trainer
  battles, alternating RUN with an attack that rotates over move slots 1-4. The bot's battle Pokemon gets test
  moves Surf, Shadow Ball, Flamethrower, Thunderbolt (together, nothing is immune to all four) written into
  every copy of the battle data, so randomized Ghost or Ground foes do not stall it. Pure attacking loops forever on a randomized Shedinja (Wonder Guard); pure fleeing
  loops forever on Arena Trap / Shadow Tag / Magnet Pull. After each battle `T.make_strong()` is re-applied
  (a level-up recalculates stats and undoes it; that once made the bot lose and wake up at home).
- The wrapper turns BizHawk's speed limit and sound off in every test, also through the real launcher
  (`NUZ_TEST_THROTTLE=1` keeps normal speed). AP waits use real time, so speed does not change results.
- `py -3 tools/ingame/stall_hunt.py [--runs N]` repeats host+join until a run stalls (heartbeat stopped, or the
  scenario log idle for `--no-progress` s) and captures window screenshots, CPU, sockets and logs in `<work>/stall/`,
  leaving the processes running.
