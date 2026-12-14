"""Recommended settings (play.py PRESETS) of the one-button launcher.

usage: py -3 tests/test_presets.py <pack dir> <Archipelago dir>
Loads play.py from the packed apworld, checks every preset sets every form option to a valid choice, then
generates one multiworld with one player per preset (written by play.write_players, as the Host window does)
plus a received YAML, and checks the spoiler shows each player with that preset's options.
"""
import importlib.util, shutil, subprocess, sys, tempfile, zipfile
from pathlib import Path

pack, ap = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
work = Path(tempfile.mkdtemp(prefix='nuz_presets_'))
with zipfile.ZipFile(pack / 'pokemon_nuz.apworld') as z:
    (work / 'play.py').write_bytes(z.read('pokemon_nuz/play.py'))
spec = importlib.util.spec_from_file_location('nuz_play', work / 'play.py'); play = importlib.util.module_from_spec(spec); spec.loader.exec_module(play)
shutil.copy2(pack / 'pokemon_nuz.apworld', ap / 'custom_worlds' / 'pokemon_nuz.apworld')

ok = total = 0
def check(name, cond, detail=''):
    global ok, total
    total += 1; ok += bool(cond)
    print('PASS' if cond else 'FAIL', 'preset', name, '' if cond else detail)

forms = {o[0]: [c[0] for c in o[3]] for o in play.OPTIONS}
for key, *_, values in play.PRESETS:
    bad = {k: v for k, v in values.items() if v not in forms.get(k, [])}
    check(f'{key} valid', set(values) == set(forms) and not bad, f'missing {set(forms) - set(values)} bad {bad}')
check('first is recommended', play.PRESETS[0][0] == 'recommended' and play.matching_preset(play.preset_values('recommended'))[0] == 'recommended')

received = work / 'received.yaml'
received.write_text(play.make_yaml('Received', dict(play.PRESETS[0][5], nuzlocke_level_cap='false')), encoding='utf-8')
# C262: options from the Advanced window are written to the YAML with the main ones.
advanced = dict(play.PRESETS[0][5], game_text_speed='fast', min_catch_rate='50')
check('advanced options counted in the settings label', play.describe(advanced, False).endswith('+ 2 advanced'), play.describe(advanced, False))
rows = [(p[0][:16], p[5], None) for p in play.PRESETS] + [('Received', None, received), ('Advanced', advanced, None)]
play.write_players(work / 'players', rows)
r = subprocess.run([str(ap / 'ArchipelagoGenerate.exe'), '--player_files_path', str(work / 'players'), '--outputpath', str(work / 'out')],
                   cwd=ap, capture_output=True, text=True)
zips = list((work / 'out').glob('AP_*.zip'))
check('multiworld generates', r.returncode == 0 and zips, (r.stdout + r.stderr)[-1500:])
if zips:
    with zipfile.ZipFile(zips[0]) as z:
        text = z.read(next(n for n in z.namelist() if n.endswith('Spoiler.txt'))).decode('utf-8-sig').replace('\r\n', '\n')
    blocks = {}
    for part in text.split('\nPlayer ')[1:]:
        head, _, body = part.partition('\n'); blocks[head.split(': ', 1)[-1].strip()] = body.split('\n\n')[0]
    yes = lambda v: 'Yes' if v == 'true' else 'No'
    title = lambda v: v.replace('_', ' ').title()
    for key, *_, values in play.PRESETS:
        b = blocks.get(key[:16], '')
        want = {'Team Turn-Over': yes(values['nuzlocke_team_turnover']), 'Autoriser les doublons': yes(values['nuzlocke_allow_duplicates']),
                'Pokémon sauvages': title(values['wild_pokemon']), 'Pokémon de départ': title(values['starters']),
                'Pokémon des dresseurs': title(values['trainers'])}
        got = {k: next((l.split(':', 1)[1].strip() for l in b.split('\n') if l.startswith(k + ':')), None) for k in want}
        check(f'{key} in spoiler', got == want, f'{got} != {want}')
    check('received YAML player in spoiler', 'Received' in blocks)
    b = blocks.get('Advanced', '')
    import re
    flat = re.sub(r':\s+', ': ', b)
    check('advanced options reach the game', 'Vitesse du texte: Fast' in flat and 'Taux de capture minimal: 50' in flat,
          [l for l in flat.split('\n') if 'Vitesse' in l or 'capture minimal' in l])
# C264: a multiworld whose other games are too small for a Nuz' player's non-local Pokémon fails with a clear message.
mixed = work / 'mixed'; mixed.mkdir()
(mixed / 'nuz.yaml').write_text(play.make_yaml('Ash', play.PRESETS[0][5]), encoding='utf-8')
(mixed / 'other.yaml').write_text('name: Other\ngame: ChecksFinder\nChecksFinder: {}\n', encoding='utf-8')
r = subprocess.run([str(ap / 'ArchipelagoGenerate.exe'), '--player_files_path', str(mixed), '--outputpath', str(work / 'mixed_out')],
                   cwd=ap, capture_output=True, text=True, input='\n')
msg = play.explain_generation_error(r.stdout + r.stderr, False) or ''
check('too-small other games: clear message', r.returncode != 0 and 'Ash' in msg and '43' in msg and 'Add a player' in msg,
      msg or (r.stdout + r.stderr)[-600:])
check('other generation errors keep the raw text', play.explain_generation_error('Traceback: something else', True) is None)
print('TOTAL', ok, '/', total)
shutil.rmtree(work, ignore_errors=True)
sys.exit(0 if ok == total else 1)
