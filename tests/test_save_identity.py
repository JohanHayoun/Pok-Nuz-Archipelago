"""Regression: a native save that only flips SaveBlock2 byte 9 (game warp flag)
must be accepted as the same trainer; name/trainer-ID changes must still be refused.
Fixtures come from a real Windows play test (2026-12-13) where C250 stalled.

  py -3 tests/test_save_identity.py <pack dir>      (prints JSON, exit 0 if all pass)
"""
import importlib.util, json, sys
from pathlib import Path

T = Path(__file__).resolve().parent; F = T / 'fixtures'
def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
new = load(Path(sys.argv[1]).resolve() / 'save_worker.py', 'save_worker_new')
old = load(T / 'reference' / 'save_worker_c250.py', 'save_worker_c250')
fx = {n: (F / f'byte9_{n}.SaveRAM.fixture').read_bytes() for n in ('gen1', 'gen2', 'gen3', 'gen2_name_changed', 'gen2_tid_changed')}

cases = [  # (name, old, new, expected with fix)
    ('gen1 -> gen2 (byte 9 flips 00->02)', 'gen1', 'gen2', True),
    ('gen2 -> gen3 (byte 9 flips 02->00)', 'gen2', 'gen3', True),
    ('gen1 -> gen2 with changed name byte', 'gen1', 'gen2_name_changed', False),
    ('gen1 -> gen2 with changed trainer ID', 'gen1', 'gen2_tid_changed', False),
    ('gen1 -> gen3 (skips a generation)', 'gen1', 'gen3', False),
]
results = []; ok = True
for name, a, b, want in cases:
    got = new.adjacent(fx[a], fx[b]); c250 = old.adjacent(fx[a], fx[b])
    results.append({'test': name, 'expected': want, 'fixed': got, 'c250': c250})
    ok &= got == want
# document the bug: C250 refused the legitimate saves
ok &= results[0]['c250'] is False and results[1]['c250'] is False
print(json.dumps(results, indent=1)); sys.exit(0 if ok else 1)
