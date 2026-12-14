"""Test the one-button launcher (apworld play.py) end to end, as a tester would run it.

  py -3 tools/ingame/run_play.py [--frames N] [--timeout S]

Runs `ArchipelagoLauncher.exe "Pokemon Nuz'" --solo <yaml> --bizhawk <dir>` from the installed apworld
(the real Solo path: generate, hidden local server, patch, embedded Nuz launcher kit, BizHawk client)
with NUZ_PLAY_TEST_WRAPPER so the scenario tools/ingame/play/solo.lua drives the game.
Map data comes from the most recent env/ingame run (maps do not depend on the seed).
"""
import argparse, os, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENV = HERE.parents[2] / 'env'
AP, BIZ = ENV / 'Archipelago-0.6.8', ENV / 'BizHawk-2.11.1'
# PopTracker: '--poptracker install' = the real download + SHA-256 check the first time (into <AP>/nuz_poptracker),
# then the installed copy.
sys.path.insert(0, str(HERE))
from run_ingame import write_yaml  # noqa: E402

a = argparse.ArgumentParser(); a.add_argument('--frames', type=int, default=400000); a.add_argument('--timeout', type=int, default=900)
a.add_argument('--flow', choices=('solo', 'hostjoin'), default='solo')
args = a.parse_args()
work = ENV / 'ingame' / time.strftime(f'play_{args.flow}_%Y%m%d_%H%M%S'); (work / 'results').mkdir(parents=True)
yaml = work / 'yamls' / 'tester.yaml'; yaml.parent.mkdir()
write_yaml(yaml, {'nuzlocke_check_mode': 'enter_zone'})
LAUNCHER = [str(AP / 'ArchipelagoLauncher.exe'), "Pokemon Nuz'", '--']
mapdata = sorted(ENV.glob('ingame/*/mapdata.lua'), key=lambda p: p.stat().st_mtime)[-1]
env = dict(os.environ, NUZ_PLAY_TEST_WRAPPER=str(HERE / 'nuz_test_wrapper.lua'), NUZ_TEST_OUT=str(work / 'results'),
           NUZ_TEST_SCENARIO=str(HERE / 'play' / ('solo.lua' if args.flow == 'solo' else 'join.lua')), NUZ_TEST_FRAME_LIMIT=str(args.frames),
           NUZ_TEST_MAPDATA=str(mapdata), NUZ_TEST_NAV=str(HERE / 'nav.lua'), NUZ_TEST_SERVER_LOG_DIR=str(AP / 'logs'))
host = None
if args.flow == 'solo':
    cmd = LAUNCHER + ['--solo', str(yaml), '--bizhawk', str(BIZ), '--poptracker', 'install', '--work', str(work / 'session')]
else:
    # Host = Tester's YAML file (test pins) + a player "Friend" added by name with the Recommended preset (no YAML).
    port = 38291
    before = set((AP / 'logs').glob('Server_*'))
    host = subprocess.Popen(LAUNCHER + ['--host', str(yaml.parent), '--player', 'Friend=recommended', '--local-server', str(port), '--wait',
                                        '--work', str(work / 'host')],
                            cwd=AP, stdout=open(work / 'host.log', 'w'), stderr=subprocess.STDOUT)
    for _ in range(120):
        new = set((AP / 'logs').glob('Server_*')) - before
        if new and 'listening' in next(iter(new)).read_text(encoding='utf-8', errors='replace'): break
        time.sleep(1)
    else:
        sys.exit('host server did not start; see ' + str(work / 'host.log'))
    env['NUZ_TEST_SERVER_LOG'] = str(next(iter(new)))
    # Join by slot name only: the patch is downloaded from the host's server (no file sent by the host).
    cmd = LAUNCHER + ['--slot', 'Tester', '--connect', f'localhost:{port}', '--bizhawk', str(BIZ), '--poptracker', 'install',
                      '--work', str(work / 'join')]
started = time.time()
# Screenshots of the PopTracker window every 8 s while the game runs (results/poptracker_*.png).
import threading
from stall_hunt import shoot_windows
done = threading.Event()
def watch_tracker():
    k = 0
    while not done.wait(8):
        out = subprocess.run(['powershell', '-NoProfile', '-Command', '(Get-Process poptracker -ErrorAction SilentlyContinue).Id'],
                             capture_output=True, text=True).stdout
        pids = [int(x) for x in out.split()]
        if pids:
            k += 1; d = work / 'results' / f'poptracker_{k:02d}'; d.mkdir(exist_ok=True)
            try: shoot_windows(pids, d)
            except Exception as e: print('capture failed:', e)
threading.Thread(target=watch_tracker, daemon=True).start()
with open(work / 'launcher.log', 'w', encoding='utf-8') as log:
    try:
        code = subprocess.run(cmd, cwd=AP, env=env, stdout=log, stderr=subprocess.STDOUT, timeout=args.timeout).returncode
    except subprocess.TimeoutExpired:
        code = 'timeout'
done.set()
if host:
    subprocess.run(['taskkill', '/F', '/T', '/PID', str(host.pid)], capture_output=True)
res = work / 'results' / 'results.tsv'
rows = [l.split('\t') for l in res.read_text(encoding='utf-8').splitlines()] if res.exists() else [['status', 'no results']]
# PopTracker (started by play.py with the embedded pack) joined the server as a tracker for the player's slot.
import re
server_logs = [f for f in (AP / 'logs').glob('Server_*.txt') if f.stat().st_mtime >= started - 120]
joins = [l for f in server_logs for l in f.read_text(encoding='utf-8', errors='replace').splitlines()
         if re.search(r"Tester \(Team #1\).*has joined.*'PopTracker'", l)]
rows.append(['PASS' if joins else 'FAIL', 'PopTracker connected to the server as Tester', joins[0][-90:] if joins else ''])
for r in rows[1:]: print(f'{r[0]}  {r[1]}' + (f'  ({r[2]})' if len(r) > 2 and r[2] else ''))
ok = code == 0 and rows[0][1] == 'done' and len(rows) > 1 and all(r[0] == 'PASS' for r in rows[1:])
print(f'PLAY {args.flow.upper()}: {"PASS" if ok else "FAIL"} (launcher exit {code}, {rows[0][1]})  logs: {work}')
sys.exit(0 if ok else 1)
