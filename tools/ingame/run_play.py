"""Test the one-button launcher (apworld play.py) end to end, as a tester would run it.

  py -3 tools/ingame/run_play.py [--frames N] [--timeout S]

Runs `ArchipelagoLauncher.exe "Pokemon Nuz'" --solo <yaml> --bizhawk <dir>` from the installed apworld
(the real Solo path: generate, hidden local server, patch, embedded Nuz launcher kit, BizHawk client)
with NUZ_PLAY_TEST_WRAPPER so the scenario tools/ingame/play/solo.lua drives the game.
Map data comes from the most recent env/ingame run (maps do not depend on the seed).

--flow resume (C261): solo game played to Viridian and saved, then the launcher's --resume last restarts the
  same local server game (.apsave) and ROM: same save, progress reloaded, player reconnected.
--flow room (C261, C263): a fake archipelago.gg (uploads, new_room, room page, /api/room_status) whose AP server
  starts only when the room page is opened ("wakes"), on another port each time. The host uploads the game with
  --upload (the room link comes back), the player joins by that link, plays, saves; the room sleeps (server
  stopped), then --resume last wakes it and reconnects on the new port.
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

def run_resume_flows():
    """Two launcher runs: play + save, then --resume last. Returns the exit code."""
    import json, threading, uuid, base64
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    base = [str(AP / 'ArchipelagoLauncher.exe'), "Pokemon Nuz'", '--', '--bizhawk', str(BIZ), '--poptracker', 'none']
    room = {'server': None, 'port': 0, 'wakes': 0}
    rows = []
    if args.flow == 'resume':
        first = ['--solo', str(yaml), '--work', str(work / 'session')]
    else:
        rid = base64.urlsafe_b64encode(uuid.uuid4().bytes).rstrip(b'=').decode()
        sid = base64.urlsafe_b64encode(uuid.uuid4().bytes).rstrip(b'=').decode()
        site_dir = work / 'site'; site_dir.mkdir()
        uploaded = {}

        class Site(BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def redirect(self, to):
                self.send_response(303); self.send_header('Location', to); self.end_headers()
            def do_POST(self):
                if self.path != '/uploads': self.send_response(404); self.end_headers(); return
                data = self.rfile.read(int(self.headers['Content-Length']))
                import io, zipfile
                start = data.index(b'PK\x03\x04'); end = data.rindex(b'\r\n--')
                with zipfile.ZipFile(io.BytesIO(data[start:end])) as z:   # the generated game, as archipelago.gg reads it
                    name = next(n for n in z.namelist() if n.endswith('.archipelago'))
                    (site_dir / name).write_bytes(z.read(name)); uploaded['multidata'] = site_dir / name
                self.redirect(f'/seed/{sid}')
            def do_GET(self):
                if self.path == f'/seed/{sid}': body = b'<html>seed</html>'
                elif self.path == f'/new_room/{sid}': return self.redirect(f'/room/{rid}')
                elif self.path == f'/room/{rid}':
                    multidata = uploaded['multidata']
                    if room['server'] is None or room['server'].poll() is not None:   # asleep: wake up on another port
                        room['wakes'] += 1; room['port'] = 38300 + room['wakes']
                        room['server'] = subprocess.Popen([str(AP / 'ArchipelagoServer.exe'), '--port', str(room['port']), str(multidata)],
                                                          cwd=AP, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                                          stderr=subprocess.DEVNULL, creationflags=0x08000000)
                    body = b'<html>room</html>'
                elif self.path == f'/api/room_status/{rid}':
                    body = json.dumps({'last_port': room['port'], 'players': [['Tester', "Pokemon Nuz'"]]}).encode()
                else:
                    self.send_response(404); self.end_headers(); return
                self.send_response(200); self.end_headers(); self.wfile.write(body)
        site = ThreadingHTTPServer(('127.0.0.1', 0), Site)
        threading.Thread(target=site.serve_forever, daemon=True).start()
        # The host generates the game and uploads it (--upload): the launcher prints the room link.
        r = subprocess.run(base[:3] + ['--host', str(yaml.parent), '--player', 'Friend=recommended', '--upload', '--work', str(work / 'host')],
                           cwd=AP, capture_output=True, text=True, timeout=600,
                           env=dict(os.environ, NUZ_WEBHOST=f'http://127.0.0.1:{site.server_address[1]}'))
        (work / 'host.log').write_text(r.stdout + r.stderr, encoding='utf-8')
        link = next((l.split(' ', 1)[1].strip() for l in r.stdout.splitlines() if l.startswith('ROOM ')), '')
        rows.append(['PASS' if link.endswith(f'/room/{rid}') and 'multidata' in uploaded else 'FAIL',
                     'host uploaded the game and got the room link', link])
        first = ['--slot', 'Tester', '--connect', link, '--work', str(work / 'join')]
    try:
        for phase, extra, scen, out in ((1, first, 'save_then_resume.lua', 'results'), (2, ['--resume', 'last'], 'resume.lua', 'results2')):
            if phase == 2 and room['server']:   # the room goes to sleep (archipelago.gg saves and stops its server)
                room['server'].stdin.write(b'/exit\n'); room['server'].stdin.flush(); room['server'].wait(30); time.sleep(2)
            (work / out).mkdir(exist_ok=True)
            penv = dict(env, NUZ_TEST_SCENARIO=str(HERE / 'play' / scen), NUZ_TEST_OUT=str(work / out))
            with open(work / f'launcher{phase}.log', 'w', encoding='utf-8') as lg:
                try:
                    code = subprocess.run(base + extra, cwd=AP, env=penv, stdout=lg, stderr=subprocess.STDOUT, timeout=args.timeout).returncode
                except subprocess.TimeoutExpired:
                    code = 'timeout'
            res = work / out / 'results.tsv'
            got = [l.split('\t') for l in res.read_text(encoding='utf-8').splitlines()] if res.exists() else [['status', 'no results']]
            rows.append(['PASS' if code == 0 and got[0][1] == 'done' else 'FAIL', f'phase {phase} launcher exit {code}, {got[0][1]}'])
            rows += [[r[0], f'phase {phase}: {r[1]}'] + r[2:] for r in got[1:]]
            time.sleep(5)
        text = (work / 'launcher2.log').read_text(encoding='utf-8', errors='replace')
        rows.append(['PASS' if 'resume ' in text else 'FAIL', 'phase 2 resumed the recorded game'])
        if args.flow == 'room':
            rows.append(['PASS' if room['wakes'] == 2 else 'FAIL', f'room woken by the launcher in both phases ({room["wakes"]} wakes)'])
            rows.append(['PASS' if f'127.0.0.1:{room["port"]}' in text else 'FAIL', f'phase 2 found the new port {room["port"]}'])
    finally:
        if room['server']: subprocess.run(['taskkill', '/F', '/T', '/PID', str(room['server'].pid)], capture_output=True)
    for r in rows: print(f'{r[0]}  {r[1]}' + (f'  ({r[2]})' if len(r) > 2 and r[2] else ''))
    ok = all(r[0] == 'PASS' for r in rows)
    print(f'PLAY {args.flow.upper()}: {"PASS" if ok else "FAIL"}  logs: {work}')
    return 0 if ok else 1


a = argparse.ArgumentParser(); a.add_argument('--frames', type=int, default=400000); a.add_argument('--timeout', type=int, default=900)
a.add_argument('--flow', choices=('solo', 'hostjoin', 'resume', 'room', 'onewindow', 'atlas'), default='solo')
args = a.parse_args()
work = ENV / 'ingame' / time.strftime(f'play_{args.flow}_%Y%m%d_%H%M%S'); (work / 'results').mkdir(parents=True)
yaml = work / 'yamls' / 'tester.yaml'; yaml.parent.mkdir()
write_yaml(yaml, {'nuzlocke_check_mode': 'enter_zone'})
LAUNCHER = [str(AP / 'ArchipelagoLauncher.exe'), "Pokemon Nuz'", '--']
mapdata = sorted(ENV.glob('ingame/*/mapdata.lua'), key=lambda p: p.stat().st_mtime)[-1]
SCEN = {'solo': 'solo.lua', 'onewindow': 'solo.lua', 'atlas': 'solo.lua', 'hostjoin': 'join.lua', 'resume': 'save_then_resume.lua', 'room': 'save_then_resume.lua'}
env = dict(os.environ, NUZ_PLAY_TEST_WRAPPER=str(HERE / 'nuz_test_wrapper.lua'), NUZ_TEST_OUT=str(work / 'results'),
           NUZ_TEST_SCENARIO=str(HERE / 'play' / SCEN[args.flow]), NUZ_TEST_FRAME_LIMIT=str(args.frames),
           NUZ_TEST_MAPDATA=str(mapdata), NUZ_TEST_NAV=str(HERE / 'nav.lua'), NUZ_TEST_SERVER_LOG_DIR=str(AP / 'logs'))
host = None
if args.flow in ('resume', 'room'):
    sys.exit(run_resume_flows())
if args.flow in ('solo', 'onewindow', 'atlas'):
    cmd = LAUNCHER + ['--solo', str(yaml), '--bizhawk', str(BIZ), '--poptracker', 'install', '--work', str(work / 'session')]
    if args.flow == 'onewindow': cmd += ['--one-window', '--layout', 'classic']   # C265: everything in one window
    if args.flow == 'atlas': cmd += ['--one-window', '--layout', 'atlas']   # C267: tracker panels around the game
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
from stall_hunt import shoot_windows, shoot_dock
done = threading.Event()
dock_seen = []
def watch_tracker():
    k = 0
    while not done.wait(8):
        if args.flow in ('onewindow', 'atlas'):
            try:
                got = shoot_dock("Pok\u00e9mon Nuz' \u2014", work / 'results' / f'one_window_{k:02d}.png')
                if got is not None: dock_seen.append(got)
            except Exception as e: print('dock capture failed:', e)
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
if args.flow in ('onewindow', 'atlas'):
    text = (work / 'launcher.log').read_text(encoding='utf-8', errors='replace')
    roles = ['game', 'tracker', 'client', 'lua']
    if args.flow == 'atlas':
        roles += ['view:map_layout_vertical', 'view:overworld', 'view:fly_unlock_grid', 'view:main_item_layout_vertical']
        rows.append(['PASS' if 'one window: atlas layout' in text else 'FAIL', 'one window: Atlas layout used (our PopTracker build)', ''])
        rows.append(['PASS' if 'one window: item history from BizHawkClient_' in text else 'FAIL', 'one window: item history reads the client log (C268)', ''])
    for role in roles:
        rows.append(['PASS' if f'one window: {role} attached' in text else 'FAIL', f'one window: {role} attached', ''])
    owned = max(dock_seen, key=len) if dock_seen else []
    rows.append(['PASS' if len(owned) >= 3 else 'FAIL', 'one window: dock seen owning the windows', ' | '.join(owned)[:120]])
for r in rows[1:]: print(f'{r[0]}  {r[1]}' + (f'  ({r[2]})' if len(r) > 2 and r[2] else ''))
ok = code == 0 and rows[0][1] == 'done' and len(rows) > 1 and all(r[0] == 'PASS' for r in rows[1:])
print(f'PLAY {args.flow.upper()}: {"PASS" if ok else "FAIL"} (launcher exit {code}, {rows[0][1]})  logs: {work}')
sys.exit(0 if ok else 1)
