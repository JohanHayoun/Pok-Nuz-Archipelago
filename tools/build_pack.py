#!/usr/bin/env python3
"""Build a Nuz' player pack from this workspace.

  py -3 tools/build_pack.py                 -> dist/Nuz/ (+ dist/Nuz_<label>.zip)
  py -3 tools/build_pack.py --label C251    -> names the zip Nuz_Beta1_C251.zip
  py -3 tools/build_pack.py --check-c250 <path to C250 release/Nuz>
        rebuilds and compares every file *content* (inside the apworld/tracker
        zips too) with the friend's C250 pack. Zip bytes differ (timestamps),
        file contents must not, unless you changed them.

Layout: kit/ (launcher, connector, docs) + apworld/pokemon_nuz/ -> pokemon_nuz.apworld
        + tracker_en/ -> pokemon-nuz-en.zip + tracker_fr/ -> pokemon-nuz-fr.zip
SHA256SUMS is regenerated, so `nuz.py verify` passes on the result.
"""
import argparse, hashlib, shutil, stat, sys, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DT = (2026, 12, 13, 0, 0, 0)
sha = lambda b: hashlib.sha256(b).hexdigest()

def files_under(d):
    return sorted(p for p in d.rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.suffix != '.pyc')

def write_zip(out, entries):
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, data, mode in entries:
            i = zipfile.ZipInfo(name, DT); i.create_system = 3; i.external_attr = (stat.S_IFREG | mode) << 16
            z.writestr(i, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    with zipfile.ZipFile(out) as z: assert z.testzip() is None

def build(dist, label):
    pack = dist / 'Nuz'
    if pack.exists(): shutil.rmtree(pack)
    pack.mkdir(parents=True)
    for p in files_under(ROOT / 'kit'):
        if p.name == 'SHA256SUMS': continue
        t = pack / p.relative_to(ROOT / 'kit'); t.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(p, t)
    # The play launcher (apworld play.py) embeds the launcher kit: launch_nuz.py, save_worker.py, connector/.
    kit = [p for p in files_under(ROOT / 'kit') if p.name in ('launch_nuz.py', 'save_worker.py') or p.relative_to(ROOT / 'kit').parts[0] == 'connector']
    kit_names = [p.relative_to(ROOT / 'kit').as_posix() for p in kit]
    embedded = [(f'pokemon_nuz/kit/{n}', p.read_bytes(), 0o644) for n, p in zip(kit_names, kit)]
    embedded.append(('pokemon_nuz/kit/MANIFEST', '\n'.join(kit_names).encode() + b'\n', 0o644))
    # C267: our PopTracker build (Atlas layout) + its GPL source of changes (patch and build steps)
    views = ROOT / 'native' / 'poptracker_views'
    if not (views / 'bin' / 'poptracker_nuz.exe').is_file():   # kept out of git (.gitignore)
        raise SystemExit('native/poptracker_views/bin/poptracker_nuz.exe is missing: build it (native/poptracker_views/README.md) '
                         'or take it from the apworld of a release (pokemon_nuz/poptracker_nuz/poptracker_nuz.exe)')
    for n, p in (('poptracker_nuz.exe', views / 'bin' / 'poptracker_nuz.exe'), ('patch_poptracker.py', views / 'patch_poptracker.py'),
                 ('README.md', views / 'README.md')):
        embedded.append((f'pokemon_nuz/poptracker_nuz/{n}', p.read_bytes(), 0o644))
    for lang in ('en', 'fr'):
        src = ROOT / f'tracker_{lang}'
        write_zip(pack / f'pokemon-nuz-{lang}.zip', [(p.relative_to(src).as_posix(), p.read_bytes(), 0o644) for p in files_under(src)])
        # C258: play.py starts PopTracker with this pack, auto-connected
        embedded.append((f'pokemon_nuz/tracker/pokemon-nuz-{lang}.zip', (pack / f'pokemon-nuz-{lang}.zip').read_bytes(), 0o644))
    write_zip(pack / 'pokemon_nuz.apworld', [(p.relative_to(ROOT / 'apworld').as_posix(), p.read_bytes(), 0o644) for p in files_under(ROOT / 'apworld')] + embedded)
    listing = [p for p in files_under(pack)]
    (pack / 'SHA256SUMS').write_text(''.join(f'{sha(p.read_bytes())}  {p.relative_to(pack).as_posix()}\n' for p in listing), encoding='utf-8', newline='\n')
    out = dist / f'Nuz_Beta1_{label}.zip'
    write_zip(out, [('Nuz/' + p.relative_to(pack).as_posix(), p.read_bytes(), 0o755 if p.name == 'nuz.sh' else 0o644) for p in files_under(pack)])
    # Testers' zip: only what a player needs with the one-button launcher (apworld, which carries the trackers, + readme).
    testers = dist / f'Nuz_Testeurs_Testers_{label}.zip'
    write_zip(testers, [(f'Nuz_{label}/' + n, (pack / n).read_bytes(), 0o644) for n in ('pokemon_nuz.apworld',)]
              + [(f'Nuz_{label}/LISEZ-MOI_README.txt', (ROOT / 'kit_testers' / 'LISEZ-MOI_README.txt').read_bytes(), 0o644)])
    print('pack :', pack); print('zip  :', out, sha(out.read_bytes())); print('testers:', testers, sha(testers.read_bytes()))
    return pack

def contents(p):
    """file -> sha, descending into the three inner zips."""
    out = {}
    for f in files_under(p):
        rel = f.relative_to(p).as_posix()
        if rel == 'SHA256SUMS': continue
        if f.suffix in ('.apworld', '.zip'):
            with zipfile.ZipFile(f) as z:
                for n in z.namelist():
                    if not n.endswith('/'): out[f'{rel}!{n}'] = sha(z.read(n))
        else: out[rel] = sha(f.read_bytes())
    return out

def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('--label', default='DEV'); a.add_argument('--dist', type=Path, default=ROOT / 'dist')
    a.add_argument('--check-c250', type=Path); args = a.parse_args()
    pack = build(args.dist, args.label)
    if args.check_c250:
        old, new = contents(args.check_c250), contents(pack)
        changed = sorted(k for k in old.keys() & new.keys() if old[k] != new[k])
        added, removed = sorted(new.keys() - old.keys()), sorted(old.keys() - new.keys())
        for t, l in (('MODIFIE', changed), ('AJOUTE', added), ('RETIRE', removed)):
            for k in l: print(t, k)
        print(f'{len(new)} fichiers ; {len(changed)} modifies, {len(added)} ajoutes, {len(removed)} retires vs C250')
        sys.exit(1 if (changed or added or removed) and args.label == 'C250' else 0)

if __name__ == '__main__': main()
