"""C259: BizHawk controls shared by every Nuz game, and the PopTracker install check.

usage: py -3 tests/test_shared_prefs.py <pack dir> <poptracker zip>
1. kit launch_nuz.py: load_prefs/save_prefs on fake profiles (the bug: a new seed started from BizHawk's
   config and lost the player's bindings).
2. apworld play.py install_poptracker on a local file:// copy of the official zip: accepted with the pinned
   SHA-256, refused with another one, and a zip with '..' paths is refused.
"""
import importlib.util, json, os, sys, tempfile, zipfile
from pathlib import Path

pack, popzip = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
ok = total = 0
def check(name, cond, detail=''):
    global ok, total
    total += 1; ok += bool(cond)
    print('PASS' if cond else 'FAIL', 'prefs', name, '' if cond else detail, flush=True)

sys.path.insert(0, str(pack))
import launch_nuz as l  # noqa: E402

work = Path(tempfile.mkdtemp(prefix='nuz_prefs_'))
base = {'HotkeyBindings': {'Fast Forward': 'Tab'}, 'AllTrollers': {'GBA Controller': {'A': 'X'}}, 'SoundVolume': 100, 'Other': 1}
custom = {'HotkeyBindings': {'Fast Forward': 'X1 RightTrigger'}, 'AllTrollers': {'GBA Controller': {'A': 'X1 A'}}, 'SoundVolume': 40, 'Other': 2}
def profile(name, cfg, mtime):
    d = work / name; d.mkdir(); f = d / 'config.ini'; f.write_text(json.dumps(cfg), encoding='utf-8-sig'); os.utime(f, (mtime, mtime)); return f
# the user's case: game A customised at 13:05, then games B and C started from BizHawk's defaults at 13:32
profile('a', custom, 1000); profile('b', base, 2000); profile('c', base, 2001)
check('no shared file: picks the newest customised game', l.load_prefs(work, base) == l.pick_prefs(custom), l.load_prefs(work, base))
check('only preference keys', 'Other' not in l.load_prefs(work, base))
empty = Path(tempfile.mkdtemp(prefix='nuz_prefs_empty_'))
check('nothing customised: nothing applied', l.load_prefs(empty, base) == {})
# a game closes after the player changed a binding: saved for the next game
cfg = dict(base, HotkeyBindings={'Fast Forward': 'Space'})
f = profile('d', cfg, 3000)
l.save_prefs(work, f, l.pick_prefs(base))
check('changes saved on exit', json.loads((work / 'bizhawk_prefs.json').read_text())['HotkeyBindings'] == {'Fast Forward': 'Space'})
check('shared file wins over profiles', l.load_prefs(work, base)['HotkeyBindings'] == {'Fast Forward': 'Space'})
before = (work / 'bizhawk_prefs.json').stat().st_mtime_ns
l.save_prefs(work, f, l.pick_prefs(cfg))
check('unchanged: not rewritten', (work / 'bizhawk_prefs.json').stat().st_mtime_ns == before)
bad = work / 'bad.ini'; bad.write_text('{not json', encoding='utf-8')
l.save_prefs(work, bad, {})
check('unreadable config: ignored', l.load_prefs(work, base)['HotkeyBindings'] == {'Fast Forward': 'Space'})

# --- PopTracker install (play.py from the packed apworld, no network: file:// URL)
with zipfile.ZipFile(pack / 'pokemon_nuz.apworld') as z:
    (work / 'play.py').write_bytes(z.read('pokemon_nuz/play.py'))
spec = importlib.util.spec_from_file_location('nuz_play', work / 'play.py'); play = importlib.util.module_from_spec(spec); spec.loader.exec_module(play)
url = popzip.as_uri()
exe = play.install_poptracker(lambda m: None, url=url, dest=work / 'pop_ok')
check('official zip installs', exe.is_file() and exe.name == 'poptracker.exe', exe)
try:
    play.install_poptracker(lambda m: None, url=url, sha256='0' * 64, dest=work / 'pop_bad'); refused = False
except ValueError as e:
    refused = 'refused' in str(e)
check('wrong SHA-256 refused', refused and not (work / 'pop_bad').exists())
evil = work / 'evil.zip'
with zipfile.ZipFile(evil, 'w') as z: z.writestr('../escape.txt', 'x'); z.writestr('poptracker/poptracker.exe', 'x')
import hashlib  # noqa: E402
try:
    play.install_poptracker(lambda m: None, url=evil.as_uri(), sha256=hashlib.sha256(evil.read_bytes()).hexdigest(), dest=work / 'pop_evil'); refused = False
except ValueError:
    refused = True
check('zip with .. paths refused', refused and not (work / 'escape.txt').exists())
check('pinned hash is the official 0.36.0 zip', play.POPTRACKER_SHA256 == hashlib.sha256(popzip.read_bytes()).hexdigest()
      and play.POPTRACKER_URL.endswith('/v0.36.0/poptracker_0-36-0_win64.zip'))
print(f'TOTAL {ok}/{total}')
sys.exit(0 if ok == total else 1)
