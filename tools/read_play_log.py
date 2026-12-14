"""Read a tester's Nuz play log with map names.

  py -3 tools/read_play_log.py <session folder | events.txt | *_info.txt> [--bugs]

Testers' logs are in <Archipelago>/nuz_logs/<date>_<rom>/ (events.txt, launcher.txt, ap_*.txt, bugs/).
Lines say 'map G.N'; this prints them as 'ROUTE1 (3.19)'. Map ids come from tools/map_ids.json (fixed for
LeafGreen Rev 1: the map table is not randomized). A bug snapshot's *_state.State loads in BizHawk 2.11.1 on the
same seed's ROM (File > Load State); *_save.SaveRAM is the save as it was on disk.
"""
import json, re, sys
from pathlib import Path

IDS = json.loads((Path(__file__).with_name('map_ids.json')).read_text(encoding='utf-8'))


def named(line):
    return re.sub(r'map (\d+\.\d+)', lambda m: f'{IDS.get(m.group(1), "?")} ({m.group(1)})', line)


def main():
    if len(sys.argv) < 2: sys.exit(__doc__)
    p = Path(sys.argv[1])
    files = [p / 'events.txt'] if p.is_dir() else [p]
    if p.is_dir() and '--bugs' in sys.argv: files += sorted((p / 'bugs').glob('*_info.txt'))
    for f in files:
        print(f'== {f}')
        for line in f.read_text(encoding='utf-8', errors='replace').splitlines():
            print(named(line))
    if p.is_dir():
        bugs = sorted({b.name.rsplit('_', 1)[0] for b in (p / 'bugs').glob('*_info.txt')})
        print(f'== {len(bugs)} bug snapshot(s): ' + ', '.join(bugs) if bugs else '== no bug snapshot')


if __name__ == '__main__':
    main()
