"""C273 regression (beta feedback): in the Atlas layout the right column is 460 px wide by default.
1. The "Level cap + Party by seniority" row must fit in it: PopTracker makes a window at least as wide as its
   layout, so a wider row cropped the 6th Pokemon. PopTracker sizes a group as max(header text + 22, content) + 8;
   header text is estimated at 6 px a character (old FR row: 506 px, the width PopTracker forced on the window).
2. The Atlas view windows (our PopTracker patch) show the hovered item's name as a tooltip.

  py -3 tests/test_atlas_fit_c273.py
"""
import glob
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COLUMN = 460 - 20          # dock column minus window borders and PopTracker's outer margins
CHAR = 6


def rows(node):
    if isinstance(node, dict):
        c = node.get('content')
        if node.get('type') == 'array' and node.get('orientation') == 'horizontal' and isinstance(c, list) \
                and 'nz_current_cap' in json.dumps(c) and 'nz_turnover_' in json.dumps(c):
            yield node
        for v in node.values(): yield from rows(v)
    elif isinstance(node, list):
        for v in node: yield from rows(v)


def content_width(node):
    if node.get('type') == 'itemgrid':
        return max(len(r) for r in node['rows']) * node['item_width']
    if node.get('type') == 'array':
        widths = [content_width(x) for x in node['content']]
        return sum(widths) + 4 * (len(widths) - 1) if node.get('orientation') == 'horizontal' else max(widths)
    if node.get('type') == 'group':
        return max(len(node['header']) * CHAR + 22, content_width(node['content'])) + 8
    raise ValueError(node.get('type'))


def check(name, ok, detail=''):
    print(json.dumps({'check': name, 'ok': bool(ok), 'detail': detail}, ensure_ascii=False))
    return ok


def main():
    worst, count = 0, 0
    for f in sorted(glob.glob(str(ROOT / 'tracker_*' / 'layouts' / '**' / '*.json'), recursive=True)):
        for row in rows(json.load(open(f, encoding='utf-8'))):
            count += 1
            w = content_width(row) + 24
            if w > worst: worst, where = w, f
    check('cap + team row fits the Atlas column', count >= 40 and worst <= COLUMN, f'{count} rows, widest {worst} px ({where})')
    patch = (ROOT / 'native' / 'poptracker_views' / 'patch_poptracker.py').read_text(encoding='utf-8')
    check('Atlas views show the hovered item as a tooltip', 'onItemTooltip' in patch and 'showTooltip(text)' in patch
          and '#include "uilib/tooltip.h"' in patch)


if __name__ == '__main__':
    main()
