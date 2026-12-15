"""Run an in-game scenario end to end, with no human input.

  py -3 tools/ingame/run_ingame.py <scenario> [--connected] [--seed N] [--set option=value ...]
                                   [--keep] [--frames N] [--timeout S] [--work DIR]

1. Writes a player YAML (tools/ingame/base.yaml + scenario pins + --set) and generates a seed.
2. Patches the ROM with the real AP BizHawk client.
3. Verifies the built pack (dist/Nuz), copies it to the work dir and swaps in
   nuz_test_wrapper.lua as connector_nuz.lua (the original stays next to it).
4. --connected: starts ArchipelagoServer (admin commands via stdin) and the BizHawk client.
5. Runs the real launcher (launch_nuz.py) with a fresh profile; the scenario drives the game,
   writes results.tsv / scenario.log / screenshots, and closes BizHawk.
Prints PASS/FAIL per check; exit 0 only if every check passed.

Scenarios: tools/ingame/scenarios/<name>.lua. First line may pin options:
  -- options: game_mode=nuzlocke_connected nuzlocke_item_randomization=pokemon_uniquement
A line '-- then: <other scenario>' adds a second phase: after BizHawk closes, the launcher is started again on
the same ROM and profile (the game must resume from the save) with that scenario; results in results_<other>/.
Requests from the scenario (T.request) are server console commands, e.g. "/send Tester Potion".
"""
import argparse, json, os, re, shutil, subprocess, sys, threading, time, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENV = ROOT.parent / 'env'
AP = ENV / 'Archipelago-0.6.8'
BIZ = ENV / 'BizHawk-2.11.1'
HERE = Path(__file__).resolve().parent
PLAYER = 'Tester'


def sh(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def write_yaml(path, pins):
    text = (HERE / 'base.yaml').read_text(encoding='utf-8')
    for key, value in pins.items():
        pat = re.compile(rf'^(  {re.escape(key)}:)[^\n]*$', re.M)
        if not pat.search(text):
            raise SystemExit(f'base.yaml has no option {key}')
        text = pat.sub(lambda m: f'{m.group(1)} {value}', text)
    path.write_text(text, encoding='utf-8')


def generate(work, seed, pins):
    players = work / 'players'; players.mkdir()
    write_yaml(players / "tester.yaml", pins)
    r = sh([str(AP / 'ArchipelagoGenerate.exe'), '--player_files_path', str(players), '--outputpath', str(work / 'out'),
            '--seed', str(seed), '--spoiler', '2'], cwd=AP)
    (work / 'generate.log').write_text(r.stdout + r.stderr, encoding='utf-8')
    zips = list((work / 'out').glob('AP_*.zip'))
    if r.returncode or not zips:
        raise SystemExit('generation failed, see ' + str(work / 'generate.log'))
    with zipfile.ZipFile(zips[0]) as z:
        z.extractall(work / 'out')
    return next((work / 'out').glob('*.apnuzleafgreen')), next((work / 'out').glob('*.archipelago'))


def patch(patch_file):
    rom = patch_file.with_suffix('.gba')
    proc = subprocess.Popen([str(AP / 'ArchipelagoBizHawkClient.exe'), '--nogui', str(patch_file)], cwd=AP,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(120):
        if rom.exists() and rom.stat().st_size >= 0x1000000:
            time.sleep(2); break
        time.sleep(1)
    proc.kill()
    if not rom.exists():
        raise SystemExit('patching failed')
    return rom


def prepare_pack(work):
    r = sh([sys.executable, str(ROOT / 'dist' / 'Nuz' / 'nuz.py'), 'verify'])
    if r.returncode:
        raise SystemExit('pack verification failed:\n' + r.stdout + r.stderr)
    pack = work / 'pack'
    shutil.copytree(ROOT / 'dist' / 'Nuz', pack)
    conn = pack / 'connector'
    (conn / 'connector_nuz.lua').rename(conn / 'connector_nuz_real.lua')
    shutil.copy2(HERE / 'nuz_test_wrapper.lua', conn / 'connector_nuz.lua')
    cfg = json.loads((BIZ / 'config.ini').read_text(encoding='utf-8-sig'))
    cfg['ClockThrottle'] = False; cfg['SoundEnabled'] = False
    (work / 'config_source.ini').write_text(json.dumps(cfg), encoding='utf-8')
    return pack


class Server:
    def __init__(self, work, multidata, port):
        self.log = open(work / 'server.log', 'w', encoding='utf-8')
        self.proc = subprocess.Popen([str(AP / 'ArchipelagoServer.exe'), '--port', str(port), str(multidata)], cwd=AP,
                                     stdin=subprocess.PIPE, stdout=self.log, stderr=subprocess.STDOUT, text=True, encoding="utf-8")

    def command(self, cmd):
        self.proc.stdin.write(cmd + '\n'); self.proc.stdin.flush()

    def stop(self):
        try: self.command('/exit')
        except OSError: pass
        try: self.proc.wait(10)
        except subprocess.TimeoutExpired: self.proc.kill()
        self.log.close()


def main():
    a = argparse.ArgumentParser()
    a.add_argument('scenario'); a.add_argument('--connected', action='store_true'); a.add_argument('--seed', type=int, default=1)
    a.add_argument('--set', action='append', default=[]); a.add_argument('--keep', action='store_true')
    a.add_argument('--frames', type=int, default=200000); a.add_argument('--timeout', type=int, default=900)
    a.add_argument('--work'); a.add_argument('--port', type=int, default=38299)
    args = a.parse_args()
    scen = HERE / 'scenarios' / (args.scenario + '.lua')
    first = scen.read_text(encoding='utf-8').splitlines()[0]
    pins = dict(kv.split('=', 1) for kv in first.split('options:', 1)[1].split()) if 'options:' in first else {}
    pins.update(dict(kv.split('=', 1) for kv in args.set))
    if 'connected' in first.split('options:', 1)[0]: args.connected = True
    for l in scen.read_text(encoding='utf-8').splitlines()[:3]:   # '-- frames: N' = a longer scenario's default
        if l.startswith('-- frames:') and '--frames' not in sys.argv: args.frames = int(l.split(':', 1)[1])
    work = Path(args.work) if args.work else ENV / 'ingame' / f'{args.scenario}_{time.strftime("%Y%m%d_%H%M%S")}'
    work.mkdir(parents=True)
    print('work', work, flush=True)

    patch_file, multidata = generate(work, args.seed, pins)
    rom = patch(patch_file)
    pack = prepare_pack(work)
    extracted = work / 'extracted_data.json'
    with zipfile.ZipFile(AP / 'custom_worlds' / 'pokemon_nuz.apworld') as z:
        extracted.write_bytes(z.read('pokemon_nuz/data/extracted_data.json'))
    r = sh([sys.executable, str(HERE / 'mapdata.py'), str(rom), str(extracted), str(work / 'mapdata.lua')])
    if r.returncode: raise SystemExit('mapdata failed:\n' + r.stdout + r.stderr)
    out = work / 'results'; out.mkdir()
    requests = work / 'requests.txt'; requests.write_text('', encoding='utf-8')

    server = client = None
    if args.connected:
        server = Server(work, multidata, args.port)
        time.sleep(8)
        client = subprocess.Popen([str(AP / 'ArchipelagoBizHawkClient.exe'), '--nogui', '--connect', f'localhost:{args.port}'],
                                  cwd=AP, stdout=open(work / 'client.log', 'w'), stderr=subprocess.STDOUT)

    stop = threading.Event()
    def relay():
        seen = 0
        while not stop.is_set():
            lines = requests.read_text(encoding='utf-8').splitlines()
            for cmd in lines[seen:]:
                if server: server.command(cmd)
                print('request:', cmd, flush=True)
            seen = len(lines); time.sleep(0.5)
    threading.Thread(target=relay, daemon=True).start()

    phases = [(scen, out, 'launcher.log')]
    then = next((l.split('then:', 1)[1].strip() for l in scen.read_text(encoding='utf-8').splitlines()[:3] if l.startswith('-- then:')), None)
    if then:
        phases.append((HERE / 'scenarios' / (then + '.lua'), work / f'results_{then}', f'launcher_{then}.log'))
    status, checks = 'no results', []
    for scen_path, out_dir, log_name in phases:
        if scen_path != scen: time.sleep(5)   # let the first BizHawk and its save worker finish closing
        out_dir.mkdir(exist_ok=True)
        env = dict(os.environ, NUZ_TEST_OUT=str(out_dir), NUZ_TEST_SCENARIO=str(scen_path), NUZ_TEST_REQUESTS=str(requests),
                   NUZ_TEST_FRAME_LIMIT=str(args.frames),
                   NUZ_TEST_MAPDATA=str(work / 'mapdata.lua'), NUZ_TEST_NAV=str(HERE / 'nav.lua'),
                   NUZ_TEST_SERVER_LOG=str(work / 'server.log') if args.connected else '',
                   NUZ_LOG_ROOT=str(work / 'nuz_logs'))   # tester play log (kit nuz_log.lua), as play.py sets it
        with open(work / log_name, 'w', encoding='utf-8') as lf:
            launcher = subprocess.Popen([sys.executable, str(pack / 'launch_nuz.py'), str(rom), '--bizhawk', str(BIZ),
                                         '--config-source', str(work / 'config_source.ini'), '--profiles', str(work / 'profiles')],
                                        env=env, stdin=subprocess.DEVNULL, stdout=lf, stderr=subprocess.STDOUT)
            try:
                launcher.wait(args.timeout)
            except subprocess.TimeoutExpired:
                sh(['taskkill', '/F', '/IM', 'EmuHawk.exe']); launcher.wait(30)
                print('TIMEOUT: BizHawk killed after', args.timeout, 's')
        res = out_dir / 'results.tsv'
        rows = [l.split('\t') for l in res.read_text(encoding='utf-8').splitlines()] if res.exists() else [['status', 'no results']]
        status = rows[0][1]
        prefix = '' if scen_path == scen else scen_path.stem + ': '
        checks += [[r[0], prefix + r[1]] + r[2:] for r in rows[1:]]
        if status != 'done': break
    stop.set()
    if client: client.kill()
    if server: server.stop()

    for r in checks: print(f'{r[0]}  {r[1]}' + (f'  ({r[2]})' if len(r) > 2 and r[2] else ''))
    ok = status == 'done' and checks and all(r[0] == 'PASS' for r in checks)
    print(f'SCENARIO {args.scenario}: {"PASS" if ok else "FAIL"} ({status}, {sum(r[0] == "PASS" for r in checks)}/{len(checks)} checks)  logs: {work}')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
