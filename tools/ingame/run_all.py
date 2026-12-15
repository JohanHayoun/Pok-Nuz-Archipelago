"""Run every in-game scenario (tools/ingame/scenarios/*.lua except common.lua) one after another.

  py -3 tools/ingame/run_all.py [scenario ...]

Each run generates its own seed, patches a ROM, starts BizHawk (and the AP server/client for
'connected' scenarios) and plays the scenario without input. Needs the built pack (dist/Nuz) and
its apworld installed in env/Archipelago-0.6.8. Exit 0 only if every scenario passes.
"""
import subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
def head(p): return p.read_text(encoding='utf-8').splitlines()[:3]
scen = list((HERE / 'scenarios').glob('*.lua'))
second = {l.split('then:', 1)[1].strip() for p in scen for l in head(p) if l.startswith('-- then:')}   # phase 2 only
names = sys.argv[1:] or sorted(p.stem for p in scen if p.stem != 'common' and p.stem not in second)
results = []
for name in names:
    t = time.time()
    r = subprocess.run([sys.executable, str(HERE / 'run_ingame.py'), name], capture_output=True, text=True)
    last = (r.stdout.strip().splitlines() or ['(no output)'])[-1]
    print(r.stdout.strip() if r.returncode else last, f'[{time.time() - t:.0f} s]', flush=True)
    results.append(r.returncode == 0)
if not sys.argv[1:]:   # one-button launcher flows (apworld play.py) through ArchipelagoLauncher.exe
    for flow in ('solo', 'hostjoin', 'resume', 'room', 'onewindow', 'atlas'):
        t = time.time()
        r = subprocess.run([sys.executable, str(HERE / 'run_play.py'), '--flow', flow], capture_output=True, text=True)
        last = (r.stdout.strip().splitlines() or ['(no output)'])[-1]
        print(r.stdout.strip() if r.returncode else last, f'[{time.time() - t:.0f} s]', flush=True)
        results.append(r.returncode == 0)
print(f'INGAME TOTAL {sum(results)}/{len(results)} scenarios', 'ALL PASS' if all(results) else 'FAILURES')
sys.exit(0 if all(results) else 1)
