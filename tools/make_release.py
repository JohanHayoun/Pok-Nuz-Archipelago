"""Build the files of a GitHub release (private beta) into dist/release/<label>/.

    py -3 tools/make_release.py --label C270 [--notes "what changed"]

Files: Nuz_Testeurs_Testers_<label>.zip (apworld + FR/EN readme: what testers download),
pokemon_nuz.apworld (for players who know Archipelago), SHA256SUMS.txt and RELEASE_NOTES.md.
The apworld carries everything: tracker packs, launcher kit, and our PopTracker build with its GPL source of changes.
Upload them with the release page on GitHub (or `gh release create <label> dist/release/<label>/* --notes-file ...`).
"""
import argparse, hashlib, shutil, subprocess, sys, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    a = argparse.ArgumentParser()
    a.add_argument('--label', required=True)
    a.add_argument('--notes', default='', help='a few lines on what changed (from DEVELOPMENT.md status)')
    args = a.parse_args()
    subprocess.run([sys.executable, str(ROOT / 'tools' / 'build_pack.py'), '--label', args.label], check=True)
    dist = ROOT / 'dist'
    out = dist / 'release' / args.label
    shutil.rmtree(out, ignore_errors=True); out.mkdir(parents=True)
    testers = dist / f'Nuz_Testeurs_Testers_{args.label}.zip'
    shutil.copy2(testers, out / testers.name)
    shutil.copy2(dist / 'Nuz' / 'pokemon_nuz.apworld', out / 'pokemon_nuz.apworld')
    with zipfile.ZipFile(out / 'pokemon_nuz.apworld') as z:   # the release must carry our PopTracker and its source of changes
        names = set(z.namelist())
    need = {f'pokemon_nuz/poptracker_nuz/{n}' for n in ('poptracker_nuz.exe', 'patch_poptracker.py', 'README.md')}
    if need - names:
        raise SystemExit(f'apworld lacks {sorted(need - names)}')
    files = sorted(p for p in out.iterdir())
    sums = ''.join(f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n' for p in files)
    (out / 'SHA256SUMS.txt').write_text(sums, encoding='utf-8', newline='\n')
    (out / 'RELEASE_NOTES.md').write_text(f"""# Pokémon Nuz' {args.label} (private beta)

{args.notes.strip() or 'See DEVELOPMENT.md for the full list of changes.'}

**Download `{testers.name}`**, unzip it and read `LISEZ-MOI_README.txt` (French and English).
`pokemon_nuz.apworld` alone is the same world for players who know Archipelago.

Needs Windows, Archipelago 0.6.8, BizHawk 2.11.1 and your own Pokémon LeafGreen ROM (USA/Europe, Rev 1); no ROM is provided.
The apworld includes PopTracker 0.36.0 with our small change for the all-in-one window (GPL-3.0; the patch and build
steps are inside it, under `pokemon_nuz/poptracker_nuz/`).

SHA-256:
```
{sums}```
""", encoding='utf-8', newline='\n')
    for p in sorted(out.iterdir()):
        print(f'{p.stat().st_size:>10}  {p}')


if __name__ == '__main__':
    main()
