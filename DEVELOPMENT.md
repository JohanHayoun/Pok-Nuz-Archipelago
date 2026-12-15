# Nuz' — Windows working setup (taken over from beta 1 C250)

Pokémon Nuz' = Nuzlocke-rules Archipelago world built on the FRLG APWorld (LeafGreen Rev 1).
The friend's handover (French) is the reference for rules and history; this repo is where we change things.

## Folder map (`D:\Apps\Beta LeafGreen\`)

| Folder | What | Edit? |
|---|---|---|
| `nuz\` (this git repo) | Editable sources of the player pack + our tools/tests | **yes** |
| `historique_c250\` | Full restored C250 dev tree (33,968 files, 5 GB): native C/asm sources, all `integration_*` steps, `SUIVI_PROJET.md` log, rules in `CONTINUITE\` | read-only reference |
| `_extrait\NUZ_PASSATION_C250\` | All 6 handover volumes extracted (docs in `01_DOCUMENTATION`) | read-only |
| `NUZ_PASSATION_C250\`, `Nuz_Beta1_RC_C250\` | Original delivered files, untouched | never |
| `env\` | Test environment (below) | tools only |

### Repo layout
- `kit/` – launcher (`nuz.py`, `launch_nuz.py`, `save_worker.py`, `Nuz.cmd`) and Lua connector (`connector/`)
- `apworld/pokemon_nuz/` – the APWorld (Python; native hook binaries `*.bin`, `candidate_*.py`)
- `tracker_en/`, `tracker_fr/` – PopTracker packs
- `tests/` – the friend's 4 regression suites (+ fixtures, reference C242 connector)
- `tools/` – `build_pack.py`, `run_tests.py`, `run_lua_win.py`, `restore_c250_windows.py`

Branch `main` = exact C250. Make each change on a branch.

## Test environment (`env\`)
- `Archipelago-0.6.8\` – isolated copy of your AP install (your real one in `C:\ProgramData\Archipelago` is untouched). Nuz installed in its `custom_worlds`; `host.yaml` points `pokemon_nuz_settings.leafgreen_rom_file` at your ROM and has `bizhawkclient_options.rom_start: false` (Nuz ROMs must start via the launcher).
- `BizHawk-2.11.1\` (official win-x64), `PopTracker-0.36.0\poptracker\` (both tracker packs in `packs\`)
- `llvm-19.1.7\bin\` – clang / ld.lld / llvm-objcopy for native ARM7TDMI Thumb code
- `profiles\` – Nuz save profiles (one per ROM SHA-256)
- `downloads\` – the original release archives

## GitHub and releases
Public GitHub repo JohanHayoun/Pok-Nuz-Archipelago (front page `README.md`, MIT `LICENSE`). A release = `py -3 tools/make_release.py --version 0.2.0-beta --build C270 --notes "..." [--publish]`
-> `dist/release/<version>/` (`pokemon_nuz.apworld` = the only release file, RELEASE_NOTES.md = description with FR/EN install
steps, link to `kit_testers/LISEZ-MOI_README.txt` and the SHA-256); `--publish` creates
the GitHub release (tag `v<version>`, pre-release) with GitHub CLI. Names: fixes 0.2.1-beta, features 0.3.0-beta, 1.0.0 when stable;
C-numbers stay internal (branches, commits, notes).
Commits use the GitHub noreply address (history rewritten before the first push).

## Everyday workflow

```powershell
cd "D:\Apps\Beta LeafGreen\nuz"
git checkout -b fix/my-change
# edit kit/, apworld/, tracker_*/
py -3 tools\build_pack.py --label C253        # -> dist\Nuz\ and dist\Nuz_Beta1_C253.zip
py -3 tools\run_tests.py                       # 291 checks
```

Install the new APWorld in the test AP (the installer refuses to overwrite a different Nuz world, by design):
```powershell
Remove-Item "..\env\Archipelago-0.6.8\custom_worlds\pokemon_nuz.apworld"
py -3 dist\Nuz\nuz.py install "..\env\Archipelago-0.6.8"
```

Generate, patch, play a solo seed:
```powershell
cd "..\env\Archipelago-0.6.8"          # YAMLs go in Players\ (NuzSolo.yaml is a ready example)
.\ArchipelagoGenerate.exe --seed 1234 --spoiler 2
# unzip output\AP_<seed>.zip, then patch:
.\ArchipelagoBizHawkClient.exe --nogui "output\<dir>\AP_<seed>_P1_NuzSolo.apnuzleafgreen"   # .gba appears next to it; close client
.\ArchipelagoServer.exe "output\<dir>\AP_<seed>.archipelago"
.\ArchipelagoBizHawkClient.exe --connect localhost:38281
py -3 "D:\Apps\Beta LeafGreen\nuz\dist\Nuz\nuz.py" play "<path to .gba>" --bizhawk "D:\Apps\Beta LeafGreen\env\BizHawk-2.11.1" --profiles "D:\Apps\Beta LeafGreen\env\profiles"
```
Then open `env\PopTracker-0.36.0\poptracker\poptracker.exe`, load the EN *or* FR pack, connect to `localhost:38281`, slot `NuzSolo`.
Inspect a closed profile read-only: `py -3 dist\Nuz\nuz.py audit "<profile dir>"`.

### Regenerate the real-ROM test ROMs (needed by `run_tests.py`)
Unzip `historique_c250\integration_c241\evidence\matrix\output\AP_26033157985314145957.zip` into `env\Archipelago-0.6.8\output\c241_matrix\` and patch its 4 `.apnuzleafgreen` files as above. The results are byte-identical to the friend's ROMs (checked against `integration_c242\evidence\rom_identity.json`).

## Native (in-ROM) code
Each native feature is a C file compiled to a `.bin` blob embedded in `apworld/pokemon_nuz/` and referenced by SHA-256 from its `candidate_*.py` (pattern: `historique_c250\integration_c230\build_native.sh` + `build_c230.py`). Find a feature's source with `_extrait\...\01_DOCUMENTATION\INDEX_FICHIERS_C250.tsv` or by searching `historique_c250`. Build on Windows:
```powershell
$L="D:\Apps\Beta LeafGreen\env\llvm-19.1.7\bin"
& "$L\clang.exe" --target=arm-none-eabi -mcpu=arm7tdmi -mthumb -Os -ffreestanding -fno-builtin -fno-stack-protector -c autosave.c -o autosave.o
& "$L\ld.lld.exe" -T autosave.ld --entry=entry autosave.o -o autosave.elf
& "$L\llvm-objcopy.exe" -O binary autosave.elf autosave.bin
```
Verified: this reproduces the shipped `candidate_autosave_c228.bin` byte-for-byte. When you replace a blob, update the SHA-256 in its `candidate_*.py`.

## Restoring the history again
`historique_c250` was rebuilt with `tools\restore_c250_windows.py` (phase1 with `py -3.14` for zstd, phase2 with `py -3.10` because 3.14's zlib-ng changes DEFLATE bytes). Every file was SHA-256-checked against the friend's manifests. The only Windows difference: one file that differs only by letter case from another was saved with a `.__casedup1` suffix (see `historique_c250\CASE_COLLISIONS.txt`).

## Ground rules inherited from the friend
Respect established gameplay decisions (`historique_c250\CONTINUITE\REGLES_CONFIRMEES_*`, `options.py`); keep bugs, known limitations and improvements separate; never activate `NUZ_MANAGED_PILOT`; never treat old `candidate_*`/`integration_*` steps as live; keep C250 (`main` first commit) as the reference.

## Status (2026-12-14) — `main` = C253 (C250 + 8 fixes + Pokémon-only mode)
1. **Windows start** (`989e395`): the connector could not find BizHawk's main window on Windows (indexed `OpenForms` returns nil under .NET Framework) → launcher refused every session. Now enumerates.
2. **Silent save stall, all OSes** (`edfe635`): identity check included SaveBlock2 byte 9 (a warp flag the game flips itself) → after one flip, no save was secured for the rest of the session and the launcher refused the next start. Identity is now name + gender + trainer ID.

3. **Random generation failures, 4% of seeds** (`4557ab3`): `accessibility: minimal` could leave a Nuzlocke zone unreachable (audit refused the seed) → Nuz forces `full`. A legendary starter broke `trainers: …except_legendaries` (the rival uses the starters) → starters now respect the trainer species filter.

Generation sweep: `tools\gen_sweep.py` rolls every template option per seed (concrete YAML kept per seed). 401/401 solo seeds OK; multiworld OK with ChecksFinder, Hollow Knight, Stardew Valley + The Witness, and two Nuz players.
`skip_intro: true` is refused by design except in Connected mode without Turn-Over (clear error message).

4. **Beta feedback (Chima/Piway), C252**: Safari Ball captures unguarded in Connected without Turn-Over (`1af3672`, new native guard, checked in BizHawk with `tools\native_safari\`); Pokémon receipts silent when sent by another world (`007fac2`); tracker panels emptied during every battle (`5fbc266`); Challenge zone objectives green too early in PopTracker (`172c618`, `tools\gen_zone_challenge_lua.py`). By design: statics not catchable in Connected. Design choice left open: early key items (AP progression balancing). Details in the bug report.

5. **New item setting `nuzlocke_item_randomization: pokemon_uniquement`** (C253): no item is shuffled; badges, HMs and key items stay in their native places. Checks = zone objectives (43 in Connected) + 3 Kanto spots for the Sevii-relocated HM06, HM07 and Sun Stone. Default unchanged (`objets_de_progression_uniquement`, ~72 checks; `complet` ~214). 60-seed sweep OK; patched ROM keeps 1730/1733 native item values (only the 3 spots become checks). Not yet played in game.

6. **In-game scenario tests** (`tools\ingame\`, `py -3 tools\ingame\run_all.py`, ~2.5 min): scripted play through the real launcher, connector, AP server and client. Scenarios: new game, starter + rival, Connected Route 1 check + server receipt, Pokémon-only (Route 1 reward is a Pokémon, Oak's Parcel given natively), the bot's battle moves, and **journey** (~4 min, Challenge mode): Route 1 5 wild wins, Oak's Parcel delivery and Pokédex, all 5 Viridian Forest trainers, Brock and the Boulder Badge, server validation of the seed's zones, a manual save, then a restart through the launcher that continues the save (same place, badge, Pokédex, team; client reconnects).

7. **One-button launcher for testers** (C254, `apworld/pokemon_nuz/play.py`): a "Pokemon Nuz'" card in the Archipelago Launcher, FR/EN, runs on Archipelago's own Python (no Python install). Solo (options form, local hidden server), Host (archipelago.gg upload or server on this PC), Join (**address + player name only**: the patch is carried in `slot_data["nuz_patch"]` and rebuilt with the apworld's base patches; same ROM bytes as the host's file), Make my YAML. The Nuz launcher kit (launch_nuz.py, save_worker.py, connector/) is embedded in the apworld (`kit/`) by `build_pack.py`, which also writes `dist/Nuz_Testeurs_Testers_<label>.zip` (apworld + trackers + `kit_testers/LISEZ-MOI_README.txt`). Solo and host+join tested end to end through `ArchipelagoLauncher.exe` (`tools/ingame/run_play.py`); dialogs not clicked through by a human yet.
8. **Recommended settings** (C255, `play.py` `PRESETS`): the options form starts with a preset picker (Recommended = Connected, Challenge, Team Turn-Over, progression items, level cap, Set, no battle items, random starters with similar stats; Challenge = Chima's strict setup; Relaxed; Pokémon only); every field stays editable and the picker shows "Custom" when they differ. Host window = one row per player: name + preset/custom settings (written as YAML by `write_players`) or a received YAML file; CLI `--host [dir] --player NAME=PRESET`. Check: `tests/test_presets.py` (11, in `run_tests.py`: every preset generates and reaches the spoiler).
9. **Tester play log + bug snapshots** (C257, `kit/connector/nuz_log.lua`): launched through the testers' card, each play session gets `<Archipelago>/nuz_logs/<date>_<rom>/` with `events.txt` (places, battles with both teams and the result, catches, faints, level-ups, badges, AP connector and save-bridge lines), `launcher.txt` and the session's Archipelago logs (`ap_*.txt`). **F12** or **L + R + Select held 1 s** saves a bug snapshot in `bugs/`: screenshot, savestate, both save files, an info file with place, team and the last 400 events. Read only, guarded (any error turns the logger off). The 30 newest sessions are kept, plus any with a bug snapshot. Read a log with map names: `py -3 tools\read_play_log.py <session folder> [--bugs]`. The in-game test scenario `journey` now reaches the Boulder Badge and restarts from the save.
10. **PopTracker opens by itself** (C258): the apworld carries both tracker packs (`pokemon_nuz/tracker/`); `play.py` starts PopTracker 0.36 with the pack in the launcher's language, `--ap-host/--ap-slot` = the same server and slot as the BizHawk client (slot read from the patch), for Solo, Join and the host's own game. poptracker.exe is found (saved choice, next to BizHawk/Archipelago, Downloads, Desktop) or asked once (No = never asked again; "PopTracker…" button to change). CLI: `--poptracker <exe>|none`. Tested: `run_play.py` checks PopTracker joins the server as the player and captures its window. The testers' zip no longer has separate tracker zips.
11. **Shared BizHawk controls + PopTracker install** (C259): each game (ROM) has its own BizHawk profile, so a new seed started from BizHawk's own config and lost the player's bindings (user report). `launch_nuz.py` now keeps inputs, hotkeys and sound in `<profiles>/bizhawk_prefs.json`: applied to every game at launch, saved when BizHawk closes; the first time it takes them from the newest game whose controls differ from BizHawk's. The launcher's PopTracker question offers "Download and install it": the official 0.36.0 Windows zip from GitHub, checked against a pinned SHA-256, unpacked to `<Archipelago>/nuz_poptracker` (no admin). CLI `--poptracker install`. Tests: `tests/test_shared_prefs.py` (11, offline), real download once via `run_play.py`.
12. **Turn-Over team panel in new games** (C260, user report): PopTracker's "Party by seniority" stayed on "Waiting for game data" until the game had been continued from a save once: the team heartbeat required the game's save status (`0x030052f0`) to be 1, and a new game keeps 0 even after saving. `candidate_tracker_heartbeat.py` accepts 0 and 1 (the value read guards the sample; other statuses refused). Verified in game with PopTracker; `tests/test_tracker_heartbeat.py` (7, fails on C259).
13. **Resume a game + room links** (C261, user request): the launcher records each game in `<Archipelago>/nuz_play/games.json`; "Resume a game" (GUI) / `--resume last|<id>` (CLI) restarts the local server on the same game for solo / hosted-on-this-PC games, or reconnects a joined game (a downloaded patch is checked against the server's seed). Join accepts an archipelago.gg room link: opening the room page wakes a sleeping room and `/api/room_status` gives its (possibly new) port. Bug found on the way: hidden local servers were killed, losing their progress since the last periodic save; they now get `/exit` and save. Tests: `tests/test_resume.py` (28), `run_play.py --flow resume|room` (the room flow uses a fake archipelago.gg whose server starts on another port at each wake). Checked on the real archipelago.gg (2026-12-14): uploaded test game, joined by room link, room stopped by its owner's `/exit` (asleep, port closed), `--resume last` woke it (about 5 s) and the client reconnected.
14. **Presets + Advanced options** (C262, user request): Recommended / Pokémon only: trainers' Pokémon random (similar stats), items allowed in battle; Challenge: wild and trainers' Pokémon completely random (still no items in battle); Relaxed: random starters and trainers (similar stats). The settings form has "Advanced options…": every other Toggle/Choice/Range of `options.OPTION_GROUPS` (lists stay YAML-only, the Archipelago group is left out), only the values that differ from the default go to the YAML. `tests/test_presets.py` (13) generates them and checks the spoiler.
15. **Automatic archipelago.gg upload** (C263, user request): Host > On archipelago.gg uploads the generated zip (`upload_game`: POST /uploads, then /new_room/<seed>, anonymous, as the site's own page does) and shows the room link (Copy) and "Play now" for the host's player; if the upload fails, the old manual steps open. CLI `--host ... --upload` prints `ROOM <link>` (`NUZ_WEBHOST` points tests at a fake site). Tested by `run_play.py --flow room` (fake site accepts the upload) and for real on archipelago.gg (2026-12-14: uploaded, room created, joined by the link). Known test flake (any play flow): when the PC is busy, the AP BizHawk client (Kivy window + asyncio in one thread) stalls past the connector's 5 s timeout and a check arrives late; the failing runs match a slow client start in its log (GL init 5-20 s instead of 0.4 s). Rerun on a quiet machine.
16. **Games mixed with other games** (C264, user question): hosting with other games' YAMLs works when their worlds are installed (tested with Hollow Knight: the Nuz player's 43 Pokémon land in Hollow Knight, by the default non-local rule). Fixes: the room window no longer crashes when no player is a Nuz player (no "Play now" row); when the other games are too small for a Nuz player's non-local Pokémon (e.g. ChecksFinder, 25 locations), the launcher explains it in FR/EN instead of a traceback (`explain_generation_error`, accent-tolerant since generator output is decoded with the Windows code page). `tests/test_presets.py` (15) generates Nuz + ChecksFinder and checks the message.
17. **All in one window** (C265, after Piway's Nuz' Studio, `P1W4Y/Nuz-Studio`, Linux/X11 prototype): the launcher's "All in one window" box (saved in `nuz_play` config, off by default; CLI `--one-window`) gathers BizHawk, PopTracker, the Archipelago client and BizHawk's Lua console in one window (`apworld/pokemon_nuz/one_window.py`). Each program keeps its own top-level window, made borderless and owned by the dock window and kept over its pane: Nuz' Studio re-parented windows as children, and a child BizHawk never becomes WinForms' active form, so it ignores the keyboard unless background input is on (`MainForm.AllowInput`). The drawer (client + Lua) closes by moving them off-screen, so they keep running. Detach and closing the dock give every window back (style, owner, place). BizHawk's pid comes from the kit's `NUZ EMU PID` line. Checks: `tests/test_one_window.py` (17, stand-in programs, no input sent) and `run_play.py --flow onewindow` (real game to Viridian with the four windows docked, composite screenshots in `results/one_window_*.png`). Not checked yet: real keyboard/gamepad play inside the dock (needs a person at the PC), high-DPI screens. Separate tracker panels as in Nuz' Studio need its modified PopTracker build: not used. C266 (tester report: tracker cropped, keyboard and gamepad confirmed working in the dock): PopTracker never shrinks a layout, and the pack's two-column layout (item column 420 px + map) was cut off in a narrow pane. The packs (EN/FR) gain a `tracker_vertical` layout (items above, map below) that PopTracker picks by itself for a tall window, and the dock's tracker pane keeps its width (`tracker_w`, min 460) while the game takes the rest.
18. **Atlas layout** (C267, the multi-panel "Atlas" profile of Nuz' Studio): with "All in one window", the sub-box "Tracker panels around the game" (on by default; CLI `--layout atlas|classic`) starts **our PopTracker build** with `NUZ_VIEWS` so it opens one window per pack layout, all one tracker: map that follows the player, pinned Kanto map and fly destinations stacked on the left, team/objective/items on the right, the game in the middle; the full tracker window goes to the drawer with the client and Lua. The build = PopTracker 0.36.0 + `native/poptracker_views/patch_poptracker.py` (GPL-3.0: patch and Windows build steps in that folder, also embedded in the apworld under `poptracker_nuz/`); binary `native/poptracker_views/bin/poptracker_nuz.exe` (15 MB, 6 MB zipped; kept out of git since the GitHub move, build it or take it from a release's apworld), copied next to the player's PopTracker as `poptracker_nuz.exe` (it uses that folder's `assets`); without it the dock falls back to the classic layout. Checks: `test_one_window.py` +8 (stand-in panels: placement, columns, drawer, swap, saved sizes) and `run_play.py --flow atlas` (real game, 8 windows docked). Not checked yet: tester feedback on panel choice and sizes. C268 (user idea): an **item history** panel under the right column, like Archipelago's text client: "who sent what to whom" (`Misty → Bike Voucher → Ash (Cerulean Gym)`), colored (me, other players, items, places, hints), "Only mine" filter, sizes and filter remembered. It reads the Archipelago client's own log file (`<Archipelago>/logs/*Client_*.txt`, the one whose first line names the client's process; its `FileLog` lines are the server's messages as text), so no extra connection to the server; the server's help text and tracker joins are left out. Checks: `test_one_window.py` +5 (31) and `run_play.py --flow atlas` (the real client's log is found). C269: the hint line under the dock's toolbar is removed (user request). C271 (user question "does it work with other versions?"): the save protection (`nuz_flush.lua`, `connector_c127.lua`) only accepts BizHawk 2.11.1 (it reads BizHawk internals), so the launcher now checks EmuHawk.exe's version (`bizhawk_version`, read from its version resource) before starting. Not 2.11.1 or no BizHawk: it offers to install the official BizHawk 2.11.1 (`install_bizhawk`: 98 MB zip pinned by SHA-256, into `<Archipelago>/nuz_bizhawk/BizHawk-2.11.1`, the player's own BizHawk untouched, its `config.ini` copied when it is 2.10 or newer so keys/gamepad carry over) or to pick another folder; a BizHawk that does not start points to BizHawk-Prereqs. CLI: `--bizhawk install`, and a wrong version stops with a clear line. Archipelago newer than 0.6.8 gets an orange "tested with 0.6.8" line on the card (older than 0.6.7 does not load the world). Checks: `tests/test_bizhawk_check.py` (13, with the real official zip from `env/downloads`). C270 (user request): the launcher has one box, "All in one window (Atlas)", **ticked by default** (`one_window` in the `nuz_play` config, default true); the classic layout is left only as the fallback when our PopTracker build is missing, and for `--layout classic` in tests.
19. **Received Pokémon stuck with Team Turn-Over** (C272, beta 2026-12-15, 3-player room): items from other players never arrived (Pokémon, then everything after them); the client logged `Nuz: delivery suspended (journal-unavailable)`. Cause: C252 made the in-game notice show for every received Nuzlocke Pokémon (`receipt_display`), but the Turn-Over receipt journal (`turnover_publication_journal.encode`, and `recovery_payload`) still checked the old rule, so it refused the publisher's payload for a Pokémon found by another player, and delivery stopped there for good. Fix: the journal uses `receipt_display` (records kept by an older client with the old rule are still read). Also: items sent by the server itself (player 0: `/send`, start inventory) were refused as `invalid` without a message; both the publisher and the journal now accept player 0. Second report: the level cap in the tracker turned to "—" during battles, because the client only reads it outside battle and the panel blanked a value older than 5 s; it now keeps the last value while connected to the same slot. Checks: `tests/test_receipt_journal_c272.py` (5: drives the real receipt gate with a fake connection; fails with `journal-unavailable` on C271) and the in-game scenario `turnover_receive` (Turn-Over on: a seed Pokémon sent by the server joins the team, a Potion after it still arrives; fails on C271). The runner now writes server commands in UTF-8 (`/send … Pokémon: …`). A Pokémon that is not one of the seed's rewards (only possible with `/send`) still blocks the native mailbox; real games only send the seed's own rewards.

Verified on Windows 11: 291/291 checks (`tools\run_tests.py`), real play: saves secured across both byte-9 flips, clean exits, resume OK.
Not yet exercised: PopTracker autotracking, long sessions, mid/late game and endgame in real play, real multiworld play.
Bug report for the friend: `docs\RAPPORT_BUGS_2026-12-13.md`. Evidence: `env\evidence\`, `env\profiles_diag`, `env\profiles_fix9`, `env\diag\*.log`.
Diagnostic logging build: branch `diag/save-bridge` (set `NUZ_DIAG_LOG=<file>`); never ship it.
