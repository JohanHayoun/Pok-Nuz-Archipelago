"""C265: the all-in-one window (apworld one_window.py) with stand-in programs (Windows only).

Three small Tk processes play BizHawk (+ its owned Lua Console), PopTracker and the Archipelago client. The dock must
find them by process id and title, make them borderless, own them, keep them over their panes when the dock moves
or changes, park the drawer windows off-screen while it is closed, swap sides, and give every window back exactly as
it was (style, owner, place) on Detach and on close. No click and no key is sent: nothing here takes the focus.
Usage: py -3 tests/test_one_window.py
"""
import importlib.util
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('one_window', ROOT / 'apworld' / 'pokemon_nuz' / 'one_window.py')
ow = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ow)

FAKE = r'''
import sys, tkinter as tk
r = tk.Tk(); r.title(sys.argv[1]); r.geometry(sys.argv[2])
tk.Label(r, text=sys.argv[1], bg=sys.argv[3]).pack(fill='both', expand=True)
if len(sys.argv) > 4 and sys.argv[4]:
    l = tk.Toplevel(r); l.title(sys.argv[4]); l.geometry('300x200+700+500'); l.transient(r)
for i, t in enumerate(sys.argv[5:]):   # PopTracker views (our build): unowned windows of the same process
    v = tk.Toplevel(r); v.title(t); v.geometry(f'320x240+{100 + 30 * i}+{100 + 30 * i}')
r.mainloop()
'''

results = []


sys.stdout.reconfigure(errors="backslashreplace")


def check(name, ok, detail=''):
    results.append(ok)
    print(('PASS ' if ok else 'FAIL ') + name + (f'  ({detail})' if detail and not ok else ''))


def near(a, b, tol=3):
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def main():
    if sys.platform != 'win32':
        print('SKIP (Windows only)'); print('TOTAL 0 / 0'); return 0
    import tkinter as tk
    procs = {
        'game': subprocess.Popen([sys.executable, '-c', FAKE, 'AP 123 P1 Ash [Gameboy Advance] - BizHawk', '640x480+60+60', '#4a8', 'Lua Console']),
        'tracker': subprocess.Popen([sys.executable, '-c', FAKE, "PopTracker - Pokemon Nuz'-Map Tracker", '500x600+760+60', '#48a']),
        'client': subprocess.Popen([sys.executable, '-c', FAKE, 'Archipelago BizHawk Client', '700x400+60+600', '#a84']),
    }
    try:
        deadline = time.time() + 60   # a busy PC (full test run) can take a while to start three Tk programs
        while time.time() < deadline and not (all(ow.find_window(p.pid) for p in procs.values())
                                              and ow.find_window(procs['game'].pid, r'^Lua Console', owned=True)):
            time.sleep(0.2)
        time.sleep(0.5)
        game0 = ow.find_window(procs['game'].pid, r' - BizHawk$')
        style0 = ow.user32.GetWindowLongPtrW(game0, ow.GWL_STYLE); rect0 = ow.window_rect(game0)
        lua0 = ow.find_window(procs['game'].pid, r'^Lua Console', owned=True)
        lua_owner0 = ow.user32.GetWindowLongPtrW(lua0, ow.GWLP_HWNDPARENT)
        check('stand-in windows found (game, Lua owned by game, tracker, client)', bool(game0 and lua0 and lua_owner0))

        saved = {}
        root = tk.Tk(); root.withdraw()
        pids = {r: p.pid for r, p in procs.items()}
        logs = []
        d = ow.Dock(root, lambda: pids, lang='fr', settings={'geometry': '1200x760+40+40'},
                    on_settings=saved.update, log=logs.append)

        def pump(sec):
            end = time.time() + sec
            while time.time() < end:
                root.update(); time.sleep(0.02)
        pump(3)
        frame = d.frame_hwnd()
        attached = {r: d.guests.get(r) for r in ow.ROLES}
        check('all four windows attached', all(attached.values()), str(d.state))
        check('owned by the dock window', all(ow.user32.GetWindowLongPtrW(g.hwnd, ow.GWLP_HWNDPARENT) == frame for g in attached.values() if g))
        st = ow.user32.GetWindowLongPtrW(game0, ow.GWL_STYLE)
        check('borderless (no title bar, no resize frame)', not st & ow.WS_CAPTION and not st & ow.WS_THICKFRAME)

        def pane_rect(r):
            p = d.panes[r]
            return (p.winfo_rootx(), p.winfo_rooty(), p.winfo_width(), p.winfo_height())
        ok = all(near(ow.window_rect(attached[r].hwnd), pane_rect(r)) for r in ('game', 'tracker'))
        check('game and tracker sit exactly over their panes', ok,
              f"{ow.window_rect(attached['game'].hwnd)} vs {pane_rect('game')}")
        left = ow.user32.GetSystemMetrics(ow.SM_XVIRTUALSCREEN)
        check('drawer closed: client and Lua parked off-screen, still running',
              all(ow.window_rect(attached[r].hwnd)[0] < left - 1000 for r in ('client', 'lua'))
              and procs['client'].poll() is None)

        d.toggle_drawer(); pump(1)
        check('drawer open: client and Lua over their panes',
              all(near(ow.window_rect(attached[r].hwnd), pane_rect(r)) for r in ('client', 'lua')))

        d.top.geometry('1000x700+120+80'); pump(1)
        check('dock moved and resized: windows follow',
              all(near(ow.window_rect(attached[r].hwnd), pane_rect(r)) for r in ('game', 'tracker', 'client')))

        # BizHawk resizes its own window when a ROM loads: the dock puts it back
        ow.user32.SetWindowPos(game0, 0, 10, 10, 300, 200, ow.SWP_NOZORDER | ow.SWP_NOACTIVATE); pump(1)
        check('a window that moves itself is put back', near(ow.window_rect(game0), pane_rect('game')))

        tw = d.panes['tracker'].winfo_width()
        d.top.geometry('1300x760+120+80'); pump(1)
        check('a wider window grows the game, the tracker keeps its width (no crop)',
              abs(d.panes['tracker'].winfo_width() - tw) <= 2 and d.panes['tracker'].winfo_width() >= ow.TRACKER_MIN,
              f"{tw} -> {d.panes['tracker'].winfo_width()}")
        d.swap(); pump(1)
        check('swap: tracker on the left of the game', ow.window_rect(attached['tracker'].hwnd)[0] < ow.window_rect(game0)[0])

        d.toggle_detach(); pump(1)
        check('detach: game back with its own style, owner and place',
              ow.user32.GetWindowLongPtrW(game0, ow.GWL_STYLE) == style0 and ow.window_rect(game0) == rect0
              and ow.user32.GetWindowLongPtrW(game0, ow.GWLP_HWNDPARENT) == 0)
        check('detach: Lua console owned by the game again',
              ow.user32.GetWindowLongPtrW(lua0, ow.GWLP_HWNDPARENT) == lua_owner0)
        d.toggle_detach(); pump(1)
        check('attach again', ow.user32.GetWindowLongPtrW(game0, ow.GWLP_HWNDPARENT) == frame
              and near(ow.window_rect(game0), pane_rect('game')))

        procs['tracker'].kill(); procs['tracker'].wait(); pump(1.5)
        check('a closed program is shown as closed', d.state['tracker'] == 'closed' and 'Tracker fermé' in d.status.get(),
              d.status.get())

        d.close(); pump(0.5)
        check('close: windows given back, game goes on',
              ow.user32.GetWindowLongPtrW(game0, ow.GWL_STYLE) == style0 and ow.window_rect(game0) == rect0
              and procs['game'].poll() is None)
        check('layout remembered (size, drawer, tracker side)',
              saved.get('geometry', '').startswith('1300x760') and saved.get('tracker_w', 0) >= ow.TRACKER_MIN and saved.get('drawer') is True and saved.get('tracker_left') is True,
              str(saved))
        check('log lines for the play log', any('game attached' in l for l in logs) and any('tracker closed' in l for l in logs))
        root.destroy()
    finally:
        for p in procs.values():
            if p.poll() is None: p.kill()
    atlas()
    print(f'TOTAL {sum(results)} / {len(results)}')
    return 0 if all(results) else 1


def atlas():
    """C267: Atlas layout: PopTracker views in two columns around the game, the full tracker in the drawer."""
    import tkinter as tk
    views = ['PopTracker view: ' + k for k in ow.atlas_views()]
    procs = {
        'game': subprocess.Popen([sys.executable, '-c', FAKE, 'AP 1 P1 Ash [Gameboy Advance] - BizHawk', '640x480+60+60', '#4a8', 'Lua Console']),
        'tracker': subprocess.Popen([sys.executable, '-c', FAKE, "PopTracker - Pokemon Nuz'-Map Tracker", '500x600+760+60', '#48a', ''] + views),
        'client': subprocess.Popen([sys.executable, '-c', FAKE, 'Archipelago BizHawk Client', '700x400+60+600', '#a84']),
    }
    try:
        deadline = time.time() + 60
        while time.time() < deadline and not all(ow.find_window(procs['tracker'].pid, '^' + v + '$') for v in views):
            time.sleep(0.2)
        time.sleep(0.5)
        saved = {}
        root = tk.Tk(); root.withdraw()
        pids = {r: p.pid for r, p in procs.items()}
        # C268: the client's log file, as Archipelago writes it (an older client's log must be ignored)
        import tempfile
        from pathlib import Path
        logs = Path(tempfile.mkdtemp(prefix='nuz_hist_'))
        (logs / 'BizHawkClient_old.txt').write_text('\ufeff[root at 2026-12-15 01:00:00,000]: Archipelago (0.6.8) logging initialized on Windows process 1 running\n'
                                                     '[FileLog at 2026-12-15 01:00:01,000]: Old found their Old Item (Old Place)\n', encoding='utf-8')
        clog = logs / 'BizHawkClient_new.txt'
        clog.write_text(f'\ufeff[root at 2026-12-15 02:00:00,000]: Archipelago (0.6.8) logging initialized on Windows process {procs["client"].pid} running Python\n'
                        '[Client at 2026-12-15 02:00:01,000]: Connected\n'
                        "[FileLog at 2026-12-15 02:00:02,000]: Ash (Team #1) playing Pokemon Nuz' has joined. Client(0.6.8), ['AP'].\n"
                        '[FileLog at 2026-12-15 02:00:02,000]: Now that you are connected, you can use !help to list commands.\n'
                        "[FileLog at 2026-12-15 02:00:03,000]: Ash (Team #1) tracking Pokemon Nuz' has joined. Client(0.5.1), ['PopTracker', 'NoText', 'Tracker'].\n"
                        '[FileLog at 2026-12-15 02:01:04,707]: Ash found their HM02 Fly (Nuzlocke : Route 1)\n', encoding='utf-8')
        d = ow.Dock(root, lambda: pids, lang='fr', settings={'geometry': '1500x860+20+20'}, on_settings=saved.update,
                    log=lambda m: None, layout='atlas', history={'logs': logs, 'me': 'Ash'})

        def pump(sec):
            end = time.time() + sec
            while time.time() < end:
                root.update(); time.sleep(0.02)
        pump(3)

        def rect(r):
            p = d.panes[r]
            return (p.winfo_rootx(), p.winfo_rooty(), p.winfo_width(), p.winfo_height())
        vroles = ['view:' + k for k in ow.atlas_views()]
        check('atlas: the four panels and the game attached', all(r in d.guests for r in vroles + ['game', 'tracker']), str(d.state))
        check('atlas: each panel sits over its pane (below its title)',
              all(near(ow.window_rect(d.guests[r].hwnd), rect(r)) for r in vroles))
        lx = [ow.window_rect(d.guests['view:' + k].hwnd) for k in ow.ATLAS['left']]
        gx = ow.window_rect(d.guests['game'].hwnd)[0]
        rx = ow.window_rect(d.guests['view:' + ow.ATLAS['right'][0]].hwnd)[0]
        check('atlas: map, Kanto, fly stacked on the left, team/items on the right of the game',
              lx[0][1] < lx[1][1] < lx[2][1] and all(x[0] < gx for x in lx) and rx > gx)
        left = ow.user32.GetSystemMetrics(ow.SM_XVIRTUALSCREEN)
        check('atlas: full tracker window in the closed drawer (off-screen, running)',
              ow.window_rect(d.guests['tracker'].hwnd)[0] < left - 1000 and procs['tracker'].poll() is None)
        check('atlas: status shows the panels', 'Panneaux 4/4' in d.status.get(), d.status.get())
        def texts(w):
            out = [str(w.cget('text'))] if 'text' in w.keys() else []
            for c in w.winfo_children(): out += texts(c)
            return out
        check('dock: no hint line under the toolbar (C269, user request)', not any(x.startswith('Cliquez') for x in texts(d.top)))
        lines = d.history_lines()
        check('history: reads only this client\'s log, server messages only',
              len(lines) == 2 and 'Ash found' not in lines[1] and 'HM02 Fly' in lines[1] and not any(w in l for l in lines for w in ('Old', 'Connected', 'Now that', 'tracking')), str(lines))
        with open(clog, 'a', encoding='utf-8') as fh:
            fh.write('[FileLog at 2026-12-15 02:02:10,000]: Misty sent Bike Voucher to Ash (Cerulean Gym)\n'
                     '[FileLog at 2026-12-15 02:02:11,000]: Brock sent Mushroom to Luigi (World 1-1)\n'
                     '[FileLog at 2026-12-15 02:02:12,000]: Ash sent Moon Stone to Bro')   # line not finished yet
        pump(1.5)
        lines = d.history_lines()
        check('history: new lines appear (an unfinished line waits)',
              len(lines) == 4 and 'Misty → Bike Voucher → Ash' in lines[2] and 'Moon Stone' not in '\n'.join(lines), str(lines))
        t = d.history_text
        check('history: colors (other player, item, me)', 'player' in t.tag_names('4.8') and 'item' in t.tag_names('3.17')
              and 'me' in t.tag_names('3.' + str(lines[2].index('→ Ash') + 3)), str(lines[2]))
        with open(clog, 'a', encoding='utf-8') as fh:
            fh.write('ck (Mt. Moon)\n')
        pump(1.5)
        d.history_mine.set(True); d.render_history(); pump(0.3)
        mine = d.history_lines()
        check('history: "only mine" keeps my items', len(mine) == 3 and not any('Brock →' in l for l in mine)
              and any('Moon Stone → Brock' in l for l in mine), str(mine))
        hb, tv = d.history_box, d.boxes['view:' + ow.ATLAS['right'][0]]
        check('history: under the team panel, same column', abs(hb.winfo_rootx() - tv.winfo_rootx()) < 3
              and hb.winfo_rooty() > tv.winfo_rooty() + tv.winfo_height() - 3 and hb.winfo_height() >= 80)
        d.swap(); pump(1)
        check('atlas: swap puts the team column on the left',
              ow.window_rect(d.guests['view:' + ow.ATLAS['right'][0]].hwnd)[0] < ow.window_rect(d.guests['game'].hwnd)[0])
        d.toggle_drawer(); pump(1)
        check('atlas: drawer open shows the full tracker', near(ow.window_rect(d.guests['tracker'].hwnd), rect('tracker')))
        d.close(); pump(0.5)
        check('atlas: layout remembered (column widths, left heights)',
              saved.get('atlas_left_w', 0) > 0 and saved.get('atlas_right_w', 0) >= ow.TRACKER_MIN and len(saved.get('atlas_left_h', [])) == 3
              and len(saved.get('atlas_right_h', [])) == 2 and saved.get('history_mine') is True,
              str(saved))
        root.destroy()
    finally:
        for p in procs.values():
            if p.poll() is None: p.kill()


if __name__ == '__main__':
    sys.exit(main())
