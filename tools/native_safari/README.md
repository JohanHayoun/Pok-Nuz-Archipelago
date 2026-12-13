# Native Safari Ball check (BizHawk, disposable)

Checks the Connected-without-Turn-Over Safari guard in the real game.

1. `py -3 -I tools/native_safari/place_save.py <SaveRAM> <out SaveRAM> 11 0 3 6`
   copies a save of the same ROM and sets its continue warp to the Safari Zone entrance
   (needs 500 money). Never use a player's real save in place.
2. Put the ROM and `SaveRAM/<ROM title>.SaveRAM` in a scratch folder, and point a copy of a
   Nuz profile `config.ini` at it (GBA Base + Save RAM paths, ClockThrottle false).
3. `set SAFARI_OUT=<file>` then
   `EmuHawk.exe --config <config.ini> --lua tools/native_safari/safari_test.lua <rom>`.

Result line: `REFUSED` (ball count unchanged after up to 4 throws) or `THROWN`.
2026-12-14: guarded ROM (Shiny Clause entry and refuse-only entry) REFUSED, 30/30 balls,
battle menu returns, Pokemon may still flee as usual; unguarded control ROM THROWN (30 -> 29).
