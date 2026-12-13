"""Generation sweep: roll every player-facing option of the Nuz template at random,
generate a solo seed (with ROM output), and record pass/fail per run.

usage: py -3 tools/gen_sweep.py <Archipelago dir> <template.yaml> <work dir> <first seed> <count> [jobs] [option=value ...]
Writes <work dir>/sweep.jsonl (one line per run: seed, options rolled, exit code, error tail).
The rolled options are read back from the generated spoiler, so a failure is reproducible
with --seed and the same YAML (kept in <work dir>/<seed>/).
"""
import json, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ap, template, work = (Path(a).resolve() for a in sys.argv[1:4])
first, count = int(sys.argv[4]), int(sys.argv[5])
jobs = int(sys.argv[6]) if len(sys.argv) > 6 else 3
work.mkdir(parents=True, exist_ok=True)

# parse the template: option -> listed values (players pick among these)
src = template.read_text(encoding='utf-8')
pins = dict(ov.split('=', 1) for ov in sys.argv[7:])  # "option=value" pins an option


def concrete(seed):
    """One concrete YAML per seed: each option gets one listed value, chosen with Random(seed)."""
    import random
    rnd = random.Random(seed)
    out, chosen, cur, vals = [], {}, None, []

    def flush():
        if cur is not None and vals:
            v = pins.get(cur, rnd.choice(vals))
            chosen[cur] = v
            out.append(f"    '{v}': 1")
    for line in src.splitlines():
        m = re.match(r"^  (\w+):\s*$", line)
        mv = re.match(r"^    '?([^:']+)'?:\s*\d+\s*$", line)
        if mv and cur is not None:
            vals.append(mv.group(1)); continue
        flush(); vals = []
        cur = m.group(1) if m else None
        out.append(re.sub(r"^name: .*$", "name: Sweep", line))
    flush()
    return "\n".join(out) + "\n", chosen


def one(seed):
    d = work / str(seed)
    (d / 'players').mkdir(parents=True, exist_ok=True)
    text, chosen = concrete(seed)
    (d / 'players' / 'Sweep.yaml').write_text(text, encoding='utf-8')
    t = time.time()
    p = subprocess.run([str(ap / 'ArchipelagoGenerate.exe'), '--player_files_path', str(d / 'players'),
                        '--outputpath', str(d / 'out'), '--seed', str(seed), '--spoiler', '1'],
                       cwd=ap, capture_output=True, text=True, errors='replace', timeout=1800)
    out = p.stdout + p.stderr
    (d / 'generate.log').write_text(out, encoding='utf-8')
    rec = {'seed': seed, 'exit': p.returncode, 'seconds': round(time.time() - t), 'rolled': chosen}
    zips = list((d / 'out').glob('*.zip'))
    rec['output_zip'] = bool(zips)
    if zips:
        import zipfile
        z = zipfile.ZipFile(zips[0])
        names = z.namelist()
        rec['rom'] = any(n.endswith('.gba') for n in names)
        rec['patch'] = any(n.endswith('.apnuzleafgreen') or n.endswith('.apnuzfirered') for n in names)
        sp = [n for n in names if n.endswith('_Spoiler.txt')]
        if sp:
            text = z.read(sp[0]).decode('utf-8-sig', 'replace')
            opts = {}
            body = text[text.index('Game:'):].split('\n\n', 1)[0] if 'Game:' in text else ''
            for line in body.splitlines():
                if ':' in line:
                    k, v = line.split(':', 1)
                    opts[k.strip()] = v.strip()
            rec['options'] = opts
    if p.returncode != 0 or not rec.get('patch'):
        rec['error'] = [l for l in out.splitlines() if l.strip()][-12:]
        # deliberate scope guards in nuzlocke_config.validate_alpha_options: refusal by design
        guard = re.search(r"ValueError: (Nuz beta.*|Nuz candidate.*|Nuzlocke (joueur \d+|Connecté) :.*)", out)
        if guard:
            rec['guard'] = guard.group(1)
    rec['status'] = 'OK' if p.returncode == 0 and rec.get('patch') else ('GUARD' if rec.get('guard') else 'FAIL')
    return rec


with ThreadPoolExecutor(jobs) as ex, open(work / 'sweep.jsonl', 'a', encoding='utf-8') as f:
    for rec in ex.map(one, range(first, first + count)):
        f.write(json.dumps(rec, ensure_ascii=False) + '\n'); f.flush()
        print(rec['seed'], rec['status'], rec['seconds'], 's', rec.get('guard', ''), flush=True)
