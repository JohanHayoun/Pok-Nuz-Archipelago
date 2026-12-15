#!/usr/bin/env python3
"""Run the friend's four C250 regression suites against a built pack (Windows).

  py -3 tools/build_pack.py && py -3 tools/run_tests.py

Expected (C250 reference): install 11 + save/resume 42 + real-ROM Lua 43 + bridge Lua 27 = 123 (+11 identity checks added 2026-12-13).
Needs, relative to the workspace parent (D:\\Apps\\Beta LeafGreen):
  env/BizHawk-2.11.1 (for lua54.dll), env/Archipelago-0.6.8 (classic FRLG apworld for the
  install suite, falls back to C:/ProgramData/Archipelago), and the 4 C241 matrix ROMs in
  env/Archipelago-0.6.8/output/c241_matrix (see README: "Regenerate test ROMs").
The real-ROM suite compares the new nuz_flush.lua with the C242 one kept in tests/reference/.
"""
import json, re, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]; BASE = ROOT.parent; T = ROOT / 'tests'; PACK = ROOT / 'dist' / 'Nuz'
BIZ = BASE / 'env' / 'BizHawk-2.11.1'; AP = BASE / 'env' / 'Archipelago-0.6.8'
ROMS = [AP / 'output' / 'c241_matrix' / f'AP_26033157985314145957_{n}.gba' for n in ('P1_Challenge', 'P2_ExploreTurn', 'P3_StdManual', 'P4_StdTimed')]
CLASSIC = next((p for p in (AP / 'custom_worlds' / 'pokemon_frlg.apworld', Path('C:/ProgramData/Archipelago/custom_worlds/pokemon_frlg.apworld')) if p.is_file()), None)
PY = sys.executable

def run(name, cmd, expected, count):
    r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace')
    n = count(r.stdout)
    ok = r.returncode == 0 and n == expected
    print(f"{'PASS' if ok else 'FAIL'}  {name}: {n}/{expected} (exit {r.returncode})")
    if not ok: print((r.stdout + r.stderr)[-3000:])
    return ok, n

def main():
    if not (PACK / 'nuz.py').is_file(): sys.exit('Build first: py -3 tools/build_pack.py')
    results = []
    if CLASSIC: results.append(run('install (test_distribution)', [PY, str(T / 'test_distribution.py'), str(PACK), str(CLASSIC)], 11, lambda s: s.count('"test"')))
    else: print('SKIP  install: classic pokemon_frlg.apworld not found')
    results.append(run('save/resume (test_c241)', [PY, str(T / 'test_c241.py'), str(PACK), str(T / 'fixtures')], 42, lambda s: s.count('"test"')))
    runner = [PY, str(ROOT / 'tools' / 'run_lua_win.py'), str(BIZ)]
    total = lambda s: int(m.group(1)) if (m := re.search(r'TOTAL (\d+)', s)) else 0
    if all(p.is_file() for p in ROMS):
        results.append(run('real ROM Lua (test_real_rom)', runner + [str(T / 'test_real_rom.lua'), str(PACK / 'connector' / 'nuz_flush.lua'), str(T / 'reference' / 'nuz_flush_c242.lua')] + [str(p) for p in ROMS], 43, total))
    else: print('SKIP  real ROM Lua: matrix ROMs missing (see README)')
    with tempfile.TemporaryDirectory() as d:
        results.append(run('bridge Lua (test_bridge_c243)', runner + [str(T / 'test_bridge_c243.lua'), str(PACK / 'connector' / 'nuz_flush.lua'), str(T / 'fixtures' / 'gen1.SaveRAM.fixture'), str(T / 'fixtures' / 'primary.SaveRAM'), d], 27, total))
    results.append(run('save identity byte 9 (py)', [PY, str(T / 'test_save_identity.py'), str(PACK)], 5, lambda s: s.count('"test"')))
    results.append(run('save identity byte 9 (lua)', runner + [str(T / 'test_save_identity.lua'), str(PACK / 'connector' / 'nuz_flush.lua'), str(T / 'fixtures'), str(T / 'reference' / 'nuz_flush_c250.lua')], 6, total))
    results.append(run('C252 feedback fixes (py)', [PY, str(T / 'test_feedback_c252.py'), str(ROOT / 'apworld' / 'pokemon_nuz'), str(ROMS[0]), str(ROMS[1])], 6, lambda s: s.count('"ok": true')))
    results.append(run('C252 zone objectives (lua)', runner + [str(T / 'test_zone_challenge.lua'), str(ROOT / 'tracker_en')] , 1, lambda s: s.count('PASS zone access')))
    results.append(run('C252 zone objectives FR (lua)', runner + [str(T / 'test_zone_challenge.lua'), str(ROOT / 'tracker_fr')] , 1, lambda s: s.count('PASS zone access')))
    results.append(run('Pokemon-only item mode (4 seeds)', [PY, str(T / 'test_pokemon_only.py'), str(PACK), str(AP)], 4, lambda s: s.count('PASS pokemon_only')))
    results.append(run('recommended settings (launcher presets)', [PY, str(T / 'test_presets.py'), str(PACK), str(AP)], 15, lambda s: s.count('PASS preset')))
    with tempfile.TemporaryDirectory() as d:
        results.append(run('tester play log + bug snapshot (C257 lua)', runner + [str(T / 'test_nuz_log.lua'), str(PACK / 'connector' / 'nuz_log.lua'), d], 22, total))
    popzip = BASE / 'env' / 'downloads' / 'poptracker_0-36-0_win64.zip'   # official zip, kept locally (no network in tests)
    if popzip.is_file(): results.append(run('shared BizHawk controls + PopTracker install (C259)', [PY, str(T / 'test_shared_prefs.py'), str(PACK), str(popzip)], 11, lambda s: s.count('PASS prefs')))
    else: print('SKIP  C259 prefs/PopTracker: env/downloads/poptracker_0-36-0_win64.zip missing')
    results.append(run('BizHawk 2.11.1 check and install (C271)', [PY, str(T / 'test_bizhawk_check.py'), str(ROOT / 'apworld' / 'pokemon_nuz'), str(ROOT.parent / 'env' / 'BizHawk-2.11.1')]
                       + ([str(ROOT.parent / 'env' / 'downloads' / 'BizHawk-2.11.1-win-x64.zip')] if (ROOT.parent / 'env' / 'downloads' / 'BizHawk-2.11.1-win-x64.zip').is_file() else []),
                       13 if (ROOT.parent / 'env' / 'downloads' / 'BizHawk-2.11.1-win-x64.zip').is_file() else 12, lambda s: s.count('PASS bizhawk')))
    results.append(run('received Pokemon from other players + cap in battle (C272)', [PY, str(T / 'test_receipt_journal_c272.py'), str(ROOT / 'apworld' / 'pokemon_nuz')], 5, lambda s: s.count('"ok": true')))
    results.append(run('Atlas: team row fits, item names on hover (C273)', [PY, str(T / 'test_atlas_fit_c273.py')], 2, lambda s: s.count('"ok": true')))
    results.append(run('Exp. Share at start, gift Pokemon randomized, reusable TMs (C274-C275)', [PY, str(T / 'test_beta_rules_c274.py'), str(PACK), str(AP)], 6, lambda s: s.count('"ok": true')))
    results.append(run('Resume a game + archipelago.gg room links (C261)', [PY, str(T / 'test_resume.py'), str(ROOT / 'apworld' / 'pokemon_nuz')], 29, lambda s: s.count('PASS resume')))
    if sys.platform == 'win32': results.append(run('all-in-one window (C265-C269)', [PY, str(T / 'test_one_window.py')], 32, lambda s: sum(l.startswith('PASS ') for l in s.splitlines())))
    results.append(run('Turn-Over team panel in a new game (C260)', [PY, str(T / 'test_tracker_heartbeat.py'), str(ROOT / 'apworld' / 'pokemon_nuz')], 7, lambda s: s.count('PASS heartbeat')))
    results.append(run('generation regression (16 seeds)', [PY, str(T / 'test_generation.py'), str(PACK), str(AP)], 16, lambda s: s.count('PASS generation')))
    print(f"\nTOTAL {sum(n for _, n in results)} checks; {'ALL PASS' if all(ok for ok, _ in results) else 'FAILURES'}")
    sys.exit(0 if all(ok for ok, _ in results) else 1)

if __name__ == '__main__': main()
