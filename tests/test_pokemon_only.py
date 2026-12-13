"""Item randomization 'pokemon_uniquement': only zone objectives + the 3 Kanto relocation
spots are checks; every badge, HM and key item stays in its native place.

usage: py -3 tests/test_pokemon_only.py <pack dir> <Archipelago dir>
Generates Connected seeds with the sweep template (other options random) and reads the spoilers.
"""
import shutil, subprocess, sys, tempfile, zipfile
from pathlib import Path

SEEDS = [1, 2, 3, 4]
RELOCATED = {'HM06 Rock Smash', 'HM07 Waterfall', 'Sun Stone'}
pack, ap = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
root = Path(__file__).resolve().parents[1]
shutil.copy2(pack / 'pokemon_nuz.apworld', ap / 'custom_worlds' / 'pokemon_nuz.apworld')
work = Path(tempfile.mkdtemp(prefix='nuz_pkonly_'))
ok = 0
for s in SEEDS:
    subprocess.run([sys.executable, str(root / 'tools' / 'gen_sweep.py'), str(ap), str(root / 'tests' / 'fixtures' / 'sweep_template.yaml'),
                    str(work), str(s), '1', '1', 'skip_intro=false', 'game_mode=nuzlocke_connected',
                    'nuzlocke_item_randomization=pokemon_uniquement'], capture_output=True, text=True)
    why = ''
    try:
        (z,) = (work / str(s)).rglob('AP_*.zip')
        with zipfile.ZipFile(z) as f:
            text = f.read(next(n for n in f.namelist() if n.endswith('Spoiler.txt'))).decode('utf-8-sig').replace('\r\n', '\n')
        block = text[text.index('\nLocations:\n'):].split('\n')[3:]
        locs = block[:block.index('')]
        zones = [l for l in locs if l.startswith('Nuzlocke : ')]
        native = [l for l in locs if not l.startswith('Nuzlocke : ')]
        items = [l[l.index(': ', len('Nuzlocke : ') if l.startswith('Nuzlocke : ') else 0) + 2:] for l in locs]
        nonpk = [i for i in items if not i.startswith('Pokémon: ')]
        if len(native) != 3: why = f'{len(native)} native checks'
        elif sorted(nonpk) != sorted(RELOCATED): why = f'non-Pokemon items {nonpk}'
        elif len(zones) < 30: why = f'only {len(zones)} zones'
    except Exception as e:
        why = repr(e)
    ok += not why
    print('PASS' if not why else 'FAIL', 'pokemon_only seed', s, why)
print('TOTAL', ok, '/', len(SEEDS))
shutil.rmtree(work, ignore_errors=True)
sys.exit(0 if ok == len(SEEDS) else 1)
