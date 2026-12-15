"""Build the files of a GitHub release (beta) into dist/release/<label>/.

    py -3 tools/make_release.py --version 0.2.0-beta --build C270 [--notes "what changed"] [--publish]

Release names (user's choice): tag v<version>, title "Pokémon Nuz' <version>"; fixes bump the last number
(0.2.1-beta), new features the middle one (0.3.0-beta), 1.0.0 when stable. --build = our internal change number.
The release is one file, pokemon_nuz.apworld (user's choice); RELEASE_NOTES.md (the release description) holds
the install steps in English and French, a link to the full readme and the apworld's SHA-256.
The apworld carries everything: tracker packs, launcher kit, and our PopTracker build with its GPL source of changes.
--publish creates the GitHub release with GitHub CLI (gh), on the repo of `origin`.
"""
import argparse, hashlib, shutil, subprocess, sys, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = 'https://github.com/JohanHayoun/Pok-Nuz-Archipelago'


def main():
    a = argparse.ArgumentParser()
    a.add_argument('--version', required=True, help='e.g. 0.2.0-beta (tag v0.2.0-beta)')
    a.add_argument('--build', required=True, help='internal change number, e.g. C270')
    a.add_argument('--publish', action='store_true', help='create the GitHub release (needs gh, signed in)')
    a.add_argument('--notes', default='', help='a few lines on what changed (from DEVELOPMENT.md status)')
    args = a.parse_args()
    label = args.version
    subprocess.run([sys.executable, str(ROOT / 'tools' / 'build_pack.py'), '--label', label], check=True)
    dist = ROOT / 'dist'
    out = dist / 'release' / label
    shutil.rmtree(out, ignore_errors=True); out.mkdir(parents=True)
    apworld = out / 'pokemon_nuz.apworld'
    shutil.copy2(dist / 'Nuz' / 'pokemon_nuz.apworld', apworld)
    with zipfile.ZipFile(apworld) as z:   # the release must carry our PopTracker and its source of changes
        names = set(z.namelist())
    need = {f'pokemon_nuz/poptracker_nuz/{n}' for n in ('poptracker_nuz.exe', 'patch_poptracker.py', 'README.md')}
    if need - names:
        raise SystemExit(f'apworld lacks {sorted(need - names)}')
    sha = hashlib.sha256(apworld.read_bytes()).hexdigest()
    title = f"Pokémon Nuz' {label}"
    notes = out / 'RELEASE_NOTES.md'
    notes.write_text(f"""{args.notes.strip() or 'See DEVELOPMENT.md for the full list of changes.'}

## Install (English)
You need Windows, [Archipelago](https://github.com/ArchipelagoMW/Archipelago/releases) 0.6.8, [BizHawk](https://github.com/TASEmulators/BizHawk/releases) 2.11.1 and **your own Pokémon LeafGreen ROM (USA/Europe, Rev 1)**. No ROM is provided.
1. Download **`pokemon_nuz.apworld`** below and double-click it (or Archipelago Launcher > "Install APWorld").
2. Open the Archipelago Launcher and click the **Pokemon Nuz'** card.
3. The first time, give your BizHawk folder and your ROM; PopTracker is offered too. Then play solo, host, join or resume a game.

Found a bug? Press **F12** (or hold L + R + Select) when it happens, then send the session folder from `nuz_logs` in your Archipelago folder.
Full guide (every button, bug reports): [LISEZ-MOI_README.txt]({REPO}/blob/v{label}/kit_testers/LISEZ-MOI_README.txt).

## Installation (français)
Il vous faut Windows, Archipelago 0.6.8, BizHawk 2.11.1 et **votre ROM Pokémon Version Vert Feuille (USA/Europe, Rev 1)**. Aucune ROM n'est fournie.
1. Téléchargez **`pokemon_nuz.apworld`** ci-dessous et double-cliquez dessus (ou Archipelago Launcher > « Install APWorld »).
2. Ouvrez l'Archipelago Launcher et cliquez sur la carte **Pokemon Nuz'**.
3. La première fois, indiquez votre dossier BizHawk et votre ROM ; PopTracker est proposé aussi. Ensuite : jouer en solo, héberger, rejoindre ou reprendre une partie.

Un bug ? Appuyez sur **F12** (ou maintenez L + R + Select) au moment où il arrive, puis envoyez le dossier de la session dans `nuz_logs` (dossier d'Archipelago).
Guide complet (chaque bouton, signaler un bug) : [LISEZ-MOI_README.txt]({REPO}/blob/v{label}/kit_testers/LISEZ-MOI_README.txt).

---
Beta, internal build {args.build}. The apworld includes PopTracker 0.36.0 with our small change for the all-in-one window (GPL-3.0; the patch and build steps are inside it, under `pokemon_nuz/poptracker_nuz/`).
SHA-256 of `pokemon_nuz.apworld`: `{sha}`
""", encoding='utf-8', newline='\n')
    if args.publish:
        subprocess.run(['gh', 'release', 'create', f'v{label}', str(apworld), '--title', title, '--notes-file', str(notes),
                        '--prerelease', '--target', 'main'], cwd=ROOT, check=True)
    for p in sorted(out.iterdir()):
        print(f'{p.stat().st_size:>10}  {p}')


if __name__ == '__main__':
    main()
