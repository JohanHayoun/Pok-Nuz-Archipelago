"""C274 regression (user rules after the 2026-12-15 beta):
1. The Exp. Share is never shuffled: every player starts with it, in every item mode; Oak's aide on Route 15
   no longer gives it.
2. Gift Pokemon ("Cadeaux, fossiles et autres rencontres") are randomized by default (Match Base Stats), presets included.

  py -3 tests/test_beta_rules_c274.py <pack dir> <Archipelago dir>
"""
import ast, json, re, shutil, subprocess, sys, tempfile, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APW = ROOT / 'apworld' / 'pokemon_nuz'


def check(name, ok, detail=''):
    print(json.dumps({'check': name, 'ok': bool(ok), 'detail': str(detail)[:300]}, ensure_ascii=False))


def class_default(src, cls):
    for node in ast.parse(src).body:
        if isinstance(node, ast.ClassDef) and node.name == cls:
            for st in node.body:
                if isinstance(st, ast.Assign) and st.targets[0].id == 'default':
                    return ast.literal_eval(st.value)


opts = (APW / 'options.py').read_text(encoding='utf-8')
check('gift Pokemon randomized by default', class_default(opts, 'RandomizeMiscPokemon') not in (None, 0),
      class_default(opts, 'RandomizeMiscPokemon'))
check('reusable TMs and tutors on by default (C275)', 'class ReusableTmsTutors(DefaultOnToggle)' in opts)
play = (APW / 'play.py').read_text(encoding='utf-8')
# presets hold only the launcher's main-form options; gifts are an advanced option, so presets get its default
check('launcher presets leave gift Pokemon to the (randomized) default', 'misc_pokemon' not in play)

pack, ap = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
shutil.copy2(pack / 'pokemon_nuz.apworld', ap / 'custom_worlds' / 'pokemon_nuz.apworld')
work = Path(tempfile.mkdtemp(prefix='nuz_c274_'))
try:
    for mode in ('objets_de_progression_uniquement', 'complet', 'pokemon_uniquement'):
        subprocess.run([sys.executable, str(ROOT / 'tools' / 'gen_sweep.py'), str(ap), str(ROOT / 'tests' / 'fixtures' / 'sweep_template.yaml'),
                        str(work / mode), '700', '1', '1', 'skip_intro=false', 'game_mode=nuzlocke_connected',
                        f'nuzlocke_item_randomization={mode}'], capture_output=True, text=True)
        spoiler = ''
        for z in (work / mode).glob('*/out/*.zip'):
            with zipfile.ZipFile(z) as f:
                spoiler = f.read(next(n for n in f.namelist() if n.endswith('Spoiler.txt'))).decode('utf-8-sig')
        start = next((l for l in spoiler.splitlines() if 'Pokedex: 1' in l), '')
        aide = next((l for l in spoiler.splitlines() if l.startswith('Route 15 Gate 2F - Oak')), '(locked native spot)')
        check(f'{mode}: starts with the Exp. Share, Oak\'s aide does not give it',
              spoiler and 'Exp. Share: 1' in start and 'Exp. Share' not in aide, start[-60:] + ' | ' + aide)
finally:
    shutil.rmtree(work, ignore_errors=True)
