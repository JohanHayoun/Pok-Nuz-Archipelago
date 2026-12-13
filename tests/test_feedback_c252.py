"""Regression checks for the C252 beta-feedback fixes (Safari guard, receipt notice).

  py -3 tests/test_feedback_c252.py <apworld source dir> <Connected non-Turn-Over ROM> <Turn-Over ROM>
Prints JSON, exit 0 if all pass. The ROMs are the c241_matrix test ROMs (built before
the Safari step existed, so their Safari action is still vanilla).
"""
import hashlib, importlib.util, json, struct, sys, types
from pathlib import Path
src, rom_connected, rom_turnover = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
pkg = types.ModuleType('pn'); pkg.__path__ = [str(src)]; sys.modules['pn'] = pkg
def load(n):
    spec = importlib.util.spec_from_file_location('pn.' + n, src / (n + '.py'))
    m = importlib.util.module_from_spec(spec); sys.modules['pn.' + n] = m; spec.loader.exec_module(m); return m
ids = load('nuzlocke_ids'); load('candidate_shiny'); sc = load('candidate_safari_connected')
guard = (src / 'candidate_assets/integration_beta_shiny/guard.bin').read_bytes()
results = []
def test(name, fn):
    try: fn(); results.append({'test': name, 'ok': True})
    except Exception as e: results.append({'test': name, 'ok': False, 'error': repr(e)})
def receipt():
    r = ids.receipt_display
    assert r(32768, 0, 2, 1) == 1 and r(62489, 0, 2, 1) == 1   # Pokemon rewards from another world
    assert r(62490, 0, 2, 1) == 0 and r(5, 0, 2, 1) == 0       # ordinary filler from another world
    assert r(5, 1, 2, 1) == 1 and r(5, 0, 1, 1) == 1           # progression, own item
def guard_source():
    built = (src.parents[1] / 'native/safari_connected/guard.bin').read_bytes()
    assert built == sc.CODE_BYTES and hashlib.sha256(built).hexdigest() == sc.CODE_SHA
rom = rom_connected.read_bytes()
def shiny_entry():
    out = sc.patch(rom, guard)
    assert struct.unpack_from('<I', out, sc.ACTION)[0] == sc.SHINY_ENTRY
    assert out[sc.CODE:sc.CODE + len(sc.CODE_BYTES)] == sc.CODE_BYTES
    changed = sum(1 for a, b in zip(rom[sc.CODE - 16:sc.CODE + 256], out[sc.CODE - 16:sc.CODE + 256]) if a != b)
    assert changed <= len(sc.CODE_BYTES)
def refuse_entry():
    off = bytearray(rom); off[0xf0003c] = 0   # Shiny Clause guard present but option off
    out = sc.patch(bytes(off), guard)
    assert struct.unpack_from('<I', out, sc.ACTION)[0] == sc.REFUSE_ENTRY
def refuses_twice():
    try: sc.patch(sc.patch(rom, guard), guard)
    except ValueError: return
    raise AssertionError('patched twice')
def refuses_turnover():
    try: sc.patch(rom_turnover.read_bytes(), guard)
    except ValueError: return
    raise AssertionError('accepted a Turn-Over ROM')
for n, f in [('receipt notice rule', receipt), ('Safari guard binary = source build', guard_source),
             ('Safari guard Shiny Clause entry', shiny_entry), ('Safari guard refuse-only entry', refuse_entry),
             ('Safari guard refuses double patch', refuses_twice), ('Safari guard refuses Turn-Over ROM', refuses_turnover)]:
    test(n, f)
ok = all(r['ok'] for r in results)
print(json.dumps(results, indent=1)); sys.exit(0 if ok else 1)
