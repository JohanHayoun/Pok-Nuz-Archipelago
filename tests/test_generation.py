"""Generation regression: the 16 option sets that failed on C250/C251 in a 400-seed sweep
(tools/gen_sweep.py, template tests/fixtures/sweep_template.yaml, skip_intro=false).
11 had accessibility=minimal (zone audit failed), 5 had a legendary starter with
trainers=completely_random_except_legendaries (rival refused). All must generate.

usage: py -3 tests/test_generation.py <pack dir> <Archipelago dir>
Installs the pack's apworld into <Archipelago dir>/custom_worlds (test environment only).
"""
import shutil, subprocess, sys, tempfile
from pathlib import Path

SEEDS = [12, 24, 27, 35, 61, 96, 119, 136, 227, 290, 296, 320, 321, 376, 384, 391]
pack, ap = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
root = Path(__file__).resolve().parents[1]
shutil.copy2(pack / 'pokemon_nuz.apworld', ap / 'custom_worlds' / 'pokemon_nuz.apworld')
work = Path(tempfile.mkdtemp(prefix='nuz_gen_'))
ok = 0
for s in SEEDS:
    out = subprocess.run([sys.executable, str(root / 'tools' / 'gen_sweep.py'), str(ap), str(root / 'tests' / 'fixtures' / 'sweep_template.yaml'),
                          str(work), str(s), '1', '1', 'skip_intro=false'], capture_output=True, text=True).stdout.split()
    passed = len(out) > 1 and out[1] == 'OK'
    ok += passed
    print(('PASS' if passed else 'FAIL'), 'generation seed', s)
print('TOTAL', ok, '/', len(SEEDS))
shutil.rmtree(work, ignore_errors=True)
sys.exit(0 if ok == len(SEEDS) else 1)
