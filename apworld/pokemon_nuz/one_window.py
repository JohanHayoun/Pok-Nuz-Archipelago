"""C265: "All in one window" (Windows): BizHawk, PopTracker, the Archipelago client and BizHawk's Lua console
gathered in one window, after Nuz' Studio (P1W4Y/Nuz-Studio, Linux prototype by Piway).

How: each program keeps its OWN top-level window. It is made borderless, owned by the dock window (so it stays
above it and minimizes with it) and kept exactly over its pane. Nuz' Studio re-parented windows as children; on
Windows BizHawk then never becomes the active form and ignores the keyboard unless "background input" is on.
An owned top-level window is activated by a click like any window, so BizHawk reads the keyboard normally.

The drawer (client + Lua) is closed by moving those windows off-screen: they keep running (hiding a client
window could pause it and drop its link with the game, as Nuz' Studio saw on Linux).
Detach, or closing the dock, gives every window back with its own style, owner and place.
Nothing here starts or stops a program: play.py does that; the dock only finds their windows.

C267, Atlas layout (Nuz' Studio's "Atlas" profile): with our PopTracker build (native/poptracker_views), PopTracker
opens one window per pack layout ("PopTracker view: <key>"), all showing the same tracker. The dock puts them in two
columns around the game, each pane with its title; the main PopTracker window goes to the drawer.
C268: under the right column, the item history ("who sent what to whom"), read from the Archipelago client's own
log file (its FileLog lines are the server's messages as text), like Archipelago's text client.
"""
import ctypes
import os
import re
from ctypes import wintypes

TEXTS = {
    'title': ("Pokémon Nuz' — tout en un", "Pokémon Nuz' — all in one"),
    'game': ('Jeu', 'Game'),
    'tracker': ('Tracker', 'Tracker'),
    'client': ('Client Archipelago', 'Archipelago client'),
    'lua': ('Console Lua', 'Lua console'),
    'drawer_open': ('▲ Client et Lua', '▲ Client and Lua'),
    'drawer_close': ('▼ Client et Lua', '▼ Client and Lua'),
    'swap': ('⇄ Tracker à gauche / à droite', '⇄ Tracker left / right'),
    'detach': ('Détacher les fenêtres', 'Detach windows'),
    'attach': ('Tout rattacher', 'Attach again'),
    'waiting': ('en attente…', 'waiting…'),
    'closed': ('fermé', 'closed'),
    'detached': ('détaché', 'detached'),
    'ok': ('✓', '✓'),
    'drawer_open_atlas': ('▲ Client, Lua et tracker complet', '▲ Client, Lua and full tracker'),
    'drawer_close_atlas': ('▼ Client, Lua et tracker complet', '▼ Client, Lua and full tracker'),
    'swap_atlas': ('⇄ Échanger les colonnes', '⇄ Swap the columns'),
    'layout_classic': ('Disposition : classique', 'Layout: classic'),
    'layout_atlas': ('Disposition : Atlas', 'Layout: Atlas'),
    'panels': ('Panneaux', 'Panels'),
    'view:map_layout_vertical': ('Carte · suit le joueur', 'Map · follows you'),
    'view:overworld': ('Kanto', 'Kanto'),
    'view:fly_unlock_grid': ('Vol', 'Fly'),
    'view:main_item_layout_vertical': ('Équipe, objectif et objets', 'Team, objective and items'),
    'view:item_grid': ('Objets', 'Items'),
    'view:event_grid': ('Événements', 'Events'),
    'history': ('Historique des objets', 'Item history'),
    'history_mine': ('Seulement les miens', 'Only mine'),
    'history_wait': ('En attente du client Archipelago…', 'Waiting for the Archipelago client…'),
    'hint': ('Cliquez dans le jeu pour jouer. Fermer cette fenêtre rend les fenêtres séparées, la partie continue.',
             'Click in the game to play. Closing this window gives the separate windows back; the game goes on.'),
}

ROLES = ('game', 'tracker', 'client', 'lua')
# Atlas: pack layout keys shown as panels, by column (C267). The full tracker window goes to the drawer.
ATLAS = {'left': ('map_layout_vertical', 'overworld', 'fly_unlock_grid'), 'right': ('main_item_layout_vertical',)}
ATLAS_LEFT_SHARES = (0.5, 0.36, 0.14)   # heights of the left column's panels


ATLAS_RIGHT_SHARES = (0.70, 0.30)   # team/items panel, item history (C268)


def atlas_views():
    return ATLAS['left'] + ATLAS['right']


# ------------------------------------------------------------------------------------- item history (C268)
LOG_LINE = re.compile(r'^\[(\w+) at \d{4}-\d\d-\d\d (\d\d:\d\d):\d\d,\d+\]: ?(.*)$')
MSG_SENT = re.compile(r'^(?P<a>.+?) sent (?P<item>.+) to (?P<b>.+?) \((?P<loc>.+)\)$')
# Server lines that only fill the history: its help text, trackers and text clients joining or leaving
MSG_NOISE = re.compile(r"^Now that you are connected|^.+ \(Team #\d+\) (tracking|viewing) .+ has (joined|left)|"
                       r"^.+ has (joined|left) .*'(Tracker|TextOnly)'")
MSG_FOUND = re.compile(r'^(?P<a>.+?) found their (?P<item>.+) \((?P<loc>.+)\)$')


def find_client_log(logs_dir, pid):
    """The Archipelago client's log file: Archipelago names the process on the first line."""
    from pathlib import Path
    if not pid or not logs_dir:
        return None
    try:
        files = sorted(Path(logs_dir).glob('*Client_*.txt'), key=lambda f: f.stat().st_mtime, reverse=True)[:8]
    except OSError:
        return None
    for f in files:
        try:
            with open(f, 'rb') as fh:
                first = fh.readline(400).decode('utf-8', 'replace')
        except OSError:
            continue
        if re.search(rf'\bprocess {int(pid)}\b', first):
            return f
    return None


class LogTail:
    """Reads the new FileLog messages of a client log file: [(time 'HH:MM', text)]."""

    def __init__(self, path):
        self.path, self.pos, self.last_is_msg = path, 0, False

    def read(self):
        try:
            with open(self.path, 'rb') as fh:
                fh.seek(self.pos)
                data = fh.read()
        except OSError:
            return []
        end = data.rfind(b'\n')
        if end < 0:
            return []
        self.pos += end + 1
        out = []
        for line in data[:end].decode('utf-8', 'replace').lstrip('\ufeff').splitlines():
            m = LOG_LINE.match(line)
            if m:
                self.last_is_msg = m.group(1) == 'FileLog'
                if self.last_is_msg:
                    out.append([m.group(2), m.group(3)])
            elif self.last_is_msg and line.strip() and out:
                out[-1][1] += '\n' + line
        return [tuple(o) for o in out if not MSG_NOISE.match(o[1])]


def message_parts(text, me):
    """(parts, involves_me): parts = [(text, tag)] for the history's colors."""
    who = lambda n: (n, 'me' if n == me else 'player')
    m = MSG_SENT.match(text)
    if m:
        return [who(m['a']), (' → ', 'sys'), (m['item'], 'item'), (' → ', 'sys'), who(m['b']),
                (f"  ({m['loc']})", 'loc')], me in (m['a'], m['b'])
    m = MSG_FOUND.match(text)
    if m:
        return [who(m['a']), (' : ', 'sys'), (m['item'], 'item'), (f"  ({m['loc']})", 'loc')], m['a'] == me
    if text.startswith('[Hint]'):
        return [(text, 'hint')], bool(me) and me in text
    return [(text, 'sys')], False
TRACKER_MIN = 460   # the pack's item column (zone objective) is 420 wide

if os.name == 'nt':
    user32 = ctypes.WinDLL('user32', use_last_error=True)
    kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
    LONG_PTR = ctypes.c_ssize_t
    user32.GetWindowLongPtrW.restype = LONG_PTR
    user32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.SetWindowLongPtrW.restype = LONG_PTR
    user32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, LONG_PTR]
    user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint]
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.IsWindow.argtypes = user32.IsWindowVisible.argtypes = user32.IsZoomed.argtypes = user32.IsIconic.argtypes = [wintypes.HWND]
    user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.GetParent.argtypes = [wintypes.HWND]
    user32.GetParent.restype = wintypes.HWND
    ENUM_PROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

GWL_STYLE, GWL_EXSTYLE, GWLP_HWNDPARENT = -16, -20, -8
WS_CHILD, WS_POPUP = 0x40000000, 0x80000000
WS_CAPTION, WS_THICKFRAME, WS_SYSMENU, WS_MINIMIZEBOX, WS_MAXIMIZEBOX = 0xC00000, 0x40000, 0x80000, 0x20000, 0x10000
WS_EX_APPWINDOW, WS_EX_WINDOWEDGE, WS_EX_CLIENTEDGE, WS_EX_DLGMODALFRAME = 0x40000, 0x100, 0x200, 0x1
FRAME = WS_CAPTION | WS_THICKFRAME | WS_SYSMENU | WS_MINIMIZEBOX | WS_MAXIMIZEBOX
EX_FRAME = WS_EX_APPWINDOW | WS_EX_WINDOWEDGE | WS_EX_CLIENTEDGE | WS_EX_DLGMODALFRAME
SWP_NOSIZE, SWP_NOMOVE, SWP_NOZORDER, SWP_NOACTIVATE, SWP_FRAMECHANGED, SWP_SHOWWINDOW = 1, 2, 4, 0x10, 0x20, 0x40
SW_RESTORE, SW_SHOWNOACTIVATE = 9, 4
SM_XVIRTUALSCREEN = 76


def window_title(hwnd) -> str:
    buf = ctypes.create_unicode_buffer(512)
    user32.GetWindowTextW(hwnd, buf, 512)
    return buf.value


def window_pid(hwnd) -> int:
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return pid.value


def window_rect(hwnd):
    r = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    return r.left, r.top, r.right - r.left, r.bottom - r.top


def top_windows():
    """Visible top-level windows, in z-order: [(hwnd, pid, title, owner)]."""
    found = []

    def cb(h, _):
        if user32.IsWindowVisible(h):
            found.append((h, window_pid(h), window_title(h), user32.GetWindowLongPtrW(h, GWLP_HWNDPARENT)))
        return True
    user32.EnumWindows(ENUM_PROC(cb), 0)
    return found


def find_window(pid, title_re=None, owned=False):
    """The window of process pid whose title matches title_re (owned: also windows that have an owner)."""
    if not pid:
        return None
    for h, p, title, owner in top_windows():
        if p == pid and title and (owned or not owner) and (title_re is None or re.search(title_re, title)):
            return h
    return None


# What each role's window looks like: (title regex, may have an owner)
FINDERS = {
    'game': (r' - BizHawk$|^BizHawk', False),
    'tracker': (r'^PopTracker(?! view: )', False),
    'client': (None, False),
    'lua': (r'^Lua Console', True),
}


class Guest:
    """A window of another program docked over a pane; remembers how to give it back."""

    def __init__(self, hwnd):
        self.hwnd = hwnd
        self.style = user32.GetWindowLongPtrW(hwnd, GWL_STYLE)
        self.exstyle = user32.GetWindowLongPtrW(hwnd, GWL_EXSTYLE)
        self.owner = user32.GetWindowLongPtrW(hwnd, GWLP_HWNDPARENT)
        self.zoomed = bool(user32.IsZoomed(hwnd))
        if self.zoomed or user32.IsIconic(hwnd):
            user32.ShowWindow(hwnd, SW_RESTORE)
        self.rect = window_rect(hwnd)
        self.attached = False
        self.last = None

    def alive(self):
        return bool(user32.IsWindow(self.hwnd))

    def attach(self, owner_hwnd):
        if not self.alive():
            return False
        user32.SetWindowLongPtrW(self.hwnd, GWL_STYLE, (self.style & ~(FRAME | WS_CHILD)) | WS_POPUP)
        user32.SetWindowLongPtrW(self.hwnd, GWL_EXSTYLE, self.exstyle & ~EX_FRAME)
        user32.SetWindowLongPtrW(self.hwnd, GWLP_HWNDPARENT, owner_hwnd)
        user32.SetWindowPos(self.hwnd, None, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE | SWP_FRAMECHANGED)
        self.attached, self.last = True, None
        return True

    def place(self, x, y, w, h, force=False):
        if not self.attached or not self.alive() or w < 2 or h < 2:
            return
        if force or self.last != (x, y, w, h) or window_rect(self.hwnd) != (x, y, w, h):
            # HWND_TOP (0) puts it above its owner: owned windows always stay above the dock window
            user32.SetWindowPos(self.hwnd, 0, x, y, w, h, SWP_NOACTIVATE | SWP_SHOWWINDOW)
            self.last = (x, y, w, h)

    def park(self):
        """Out of sight but still running (drawer closed)."""
        if not self.attached or not self.alive():
            return
        x = user32.GetSystemMetrics(SM_XVIRTUALSCREEN) - 4000
        if window_rect(self.hwnd)[0] == x:
            return
        user32.SetWindowPos(self.hwnd, 0, x, 0, 0, 0, SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE)
        self.last = None

    def detach(self):
        if not self.attached:
            return
        self.attached = False
        if not self.alive():
            return
        user32.SetWindowLongPtrW(self.hwnd, GWLP_HWNDPARENT, self.owner)
        user32.SetWindowLongPtrW(self.hwnd, GWL_EXSTYLE, self.exstyle)
        user32.SetWindowLongPtrW(self.hwnd, GWL_STYLE, self.style)
        x, y, w, h = self.rect
        user32.SetWindowPos(self.hwnd, 0, x, y, w, h, SWP_NOZORDER | SWP_NOACTIVATE | SWP_FRAMECHANGED | SWP_SHOWWINDOW)
        if self.zoomed:
            user32.ShowWindow(self.hwnd, 3)   # SW_MAXIMIZE


class Dock:
    """The all-in-one window. pids: callable returning {role: pid or None} (the game's pid comes late).

    layout: 'classic' (game + one tracker) or 'atlas' (C267: game between columns of tracker panels, needs our
    PopTracker build started with NUZ_VIEWS=atlas_views()). settings: dict saved by the caller between games
    (geometry, sashes, drawer, side); on_settings(dict) is called with the new values when the player changes the
    layout or closes the dock."""

    def __init__(self, master, pids, lang='en', settings=None, on_settings=None, log=print, find_timeout=120,
                 layout='classic', history=None):
        import tkinter as tk
        from tkinter import ttk
        self.tk, self.ttk = tk, ttk
        self.pids, self.log, self.on_settings = pids, log, on_settings
        self.fr = lang == 'fr'
        self.atlas = layout == 'atlas'
        # history (C268, Atlas): {'logs': Archipelago's logs folder, 'me': this player's slot name}
        self.history = dict(history) if (history and self.atlas) else None
        self.messages, self.tail = [], None
        self.settings = dict(settings or {})
        self.roles = ROLES + (tuple('view:' + k for k in atlas_views()) if self.atlas else ())
        self.guests = {}
        self.state = {r: 'waiting' for r in self.roles}
        self.detached = False
        self.closed = False
        self.ticks_left = int(find_timeout * 2)
        self.top = top = tk.Toplevel(master)
        top.title(self.L('title'))
        top.geometry(self.settings.get('geometry', '1600x920+30+20' if self.atlas else '1440x900+40+30'))
        top.minsize(900 if self.atlas else 800, 500)
        top.configure(background='#0f172a')
        top.protocol('WM_DELETE_WINDOW', self.close)
        style = ttk.Style(top)
        style.configure('Dock.TFrame', background='#0f172a')
        style.configure('Pane.TFrame', background='#000000')
        style.configure('Head.TFrame', background='#1e293b')
        style.configure('Dock.TLabel', background='#0f172a', foreground='#e2e8f0', font=('Segoe UI', 10))
        style.configure('DockTitle.TLabel', background='#0f172a', foreground='#f8fafc', font=('Segoe UI', 12, 'bold'))
        style.configure('Hint.TLabel', background='#0f172a', foreground='#94a3b8', font=('Segoe UI', 9))
        style.configure('Pane.TLabel', background='#000000', foreground='#64748b', font=('Segoe UI', 11))
        style.configure('Head.TLabel', background='#1e293b', foreground='#cbd5e1', font=('Segoe UI', 9, 'bold'))

        bar = ttk.Frame(top, style='Dock.TFrame', padding=(10, 6))
        bar.pack(fill='x')
        ttk.Label(bar, text="Pokémon Nuz'", style='DockTitle.TLabel').pack(side='left')
        self.status = tk.StringVar()
        ttk.Label(bar, textvariable=self.status, style='Dock.TLabel').pack(side='left', padx=16)
        self.detach_btn = ttk.Button(bar, text=self.L('detach'), command=self.toggle_detach)
        self.detach_btn.pack(side='right')
        ttk.Button(bar, text=self.L('swap_atlas' if self.atlas else 'swap'), command=self.swap).pack(side='right', padx=6)
        self.drawer_btn = ttk.Button(bar, command=self.toggle_drawer)
        self.drawer_btn.pack(side='right')
        ttk.Label(top, text=self.L('hint'), style='Hint.TLabel', padding=(10, 0, 10, 4)).pack(fill='x')

        self.vpane = tk.PanedWindow(top, orient='vertical', sashwidth=6, background='#1e293b', bd=0)
        self.vpane.pack(fill='both', expand=True, padx=4, pady=(0, 4))
        self.hpane = tk.PanedWindow(self.vpane, orient='horizontal', sashwidth=6, background='#1e293b', bd=0)
        self.drawer = tk.PanedWindow(self.vpane, orient='horizontal', sashwidth=6, background='#1e293b', bd=0)
        self.columns = {}
        if self.atlas:
            for side in ('left', 'right'):
                self.columns[side] = tk.PanedWindow(self.hpane, orient='vertical', sashwidth=6, background='#1e293b', bd=0)
        self.boxes, self.panes = {}, {}
        for r in self.roles:
            self._pane(r)
        if self.history:
            self._history_box()
        self.vpane.add(self.hpane, stretch='always')
        self.drawer_open = bool(self.settings.get('drawer', False))
        self.tracker_left = bool(self.settings.get('tracker_left', False))
        self._fill_hpane()
        drawer_roles = ('client', 'lua', 'tracker') if self.atlas else ('client', 'lua')
        for r in drawer_roles:
            self.drawer.add(self.boxes[r], stretch='always', minsize=150)
        if self.drawer_open:
            self.vpane.add(self.drawer, height=self.settings.get('drawer_h', 260), minsize=120)
        self._drawer_label()
        top.bind('<Configure>', lambda e: self.follow())
        for p in self.panes.values():
            p.bind('<Configure>', lambda e: self.follow())
        for w in (self.vpane, self.hpane, self.drawer, *self.columns.values()):
            w.bind('<ButtonRelease-1>', lambda e: (self.follow(), self.save()), add='+')
        top.bind('<Map>', lambda e: self.follow(force=True))
        self.update_status()
        top.after(300, self.tick)

    # ----------------------------------------------------------------------------- layout
    def L(self, key):
        return TEXTS[key][0 if self.fr else 1]

    def in_drawer(self, role):
        return role in ('client', 'lua') or (self.atlas and role == 'tracker')

    def _pane(self, role):
        """boxes[role]: what the paned windows hold; panes[role]: the area the program's window covers."""
        if self.in_drawer(role):
            parent = self.drawer
        elif role.startswith('view:'):
            parent = self.columns['left' if role[5:] in ATLAS['left'] else 'right']
        else:
            parent = self.hpane
        box = self.ttk.Frame(parent, style='Pane.TFrame')
        if role.startswith('view:') or (self.atlas and role == 'tracker'):
            head = self.ttk.Frame(box, style='Head.TFrame', padding=(8, 2))
            head.pack(fill='x')
            self.ttk.Label(head, text=self.L(role) if role in TEXTS else role[5:], style='Head.TLabel').pack(side='left')
            body = self.ttk.Frame(box, style='Pane.TFrame')
            body.pack(fill='both', expand=True)
        else:
            body = box
        lab = self.ttk.Label(body, style='Pane.TLabel', anchor='center')
        lab.place(relx=0.5, rely=0.5, anchor='center')
        body.label = lab
        self.boxes[role], self.panes[role] = box, body

    def _width(self, share, minimum):
        m = re.match(r'(\d+)x', self.settings.get('geometry', ''))
        return max(minimum, int(int(m.group(1)) * share)) if m else minimum

    def _fill_hpane(self):
        for p in self.hpane.panes():
            self.hpane.forget(p)
        if self.atlas:
            sides = ('right', 'left') if self.tracker_left else ('left', 'right')
            left_w = self.settings.get('atlas_left_w') or self._width(0.24, 300)
            right_w = self.settings.get('atlas_right_w') or self._width(0.28, TRACKER_MIN)
            widths = {'left': left_w, 'right': right_w}
            mins = {'left': 220, 'right': TRACKER_MIN}
            self.hpane.add(self.columns[sides[0]], stretch='never', minsize=mins[sides[0]], width=widths[sides[0]])
            self.hpane.add(self.boxes['game'], stretch='always', minsize=320)
            self.hpane.add(self.columns[sides[1]], stretch='never', minsize=mins[sides[1]], width=widths[sides[1]])
            if not self.columns['left'].panes():
                h = int(re.match(r'\d+x(\d+)', self.settings.get('geometry', '1600x920')).group(1)) - 90
                hs = self.settings.get('atlas_left_h') or [int(h * f) for f in ATLAS_LEFT_SHARES]
                for k, ph in zip(ATLAS['left'], hs):
                    self.columns['left'].add(self.boxes['view:' + k], stretch='always', minsize=60, height=ph)
                rh = self.settings.get('atlas_right_h') or [int(h * f) for f in ATLAS_RIGHT_SHARES]
                for k in ATLAS['right']:
                    self.columns['right'].add(self.boxes['view:' + k], stretch='always', minsize=120, height=rh[0])
                if self.history:
                    self.columns['right'].add(self.history_box, stretch='never', minsize=80, height=rh[1])
            return
        # The tracker keeps its width (PopTracker does not shrink its layouts: too narrow = cropped); the game
        # takes the rest when the window grows. Tall and narrow, the pack shows its vertical layout (C266).
        tracker_w = self.settings.get('tracker_w') or self._width(0.34, TRACKER_MIN)
        order = ('tracker', 'game') if self.tracker_left else ('game', 'tracker')
        for r in order:
            if r == 'game':
                self.hpane.add(self.boxes[r], stretch='always', minsize=320)
            else:
                self.hpane.add(self.boxes[r], stretch='never', minsize=TRACKER_MIN, width=tracker_w)

    def swap(self):
        self.tracker_left = not self.tracker_left
        self._fill_hpane()
        self.top.after(50, lambda: (self.follow(force=True), self.save()))

    def _drawer_label(self):
        key = ('drawer_close' if self.drawer_open else 'drawer_open') + ('_atlas' if self.atlas else '')
        self.drawer_btn.configure(text=self.L(key))

    def toggle_drawer(self):
        self.drawer_open = not self.drawer_open
        if self.drawer_open:
            self.vpane.add(self.drawer, height=self.settings.get('drawer_h', 260), minsize=120)
        else:
            self.settings['drawer_h'] = self.drawer.winfo_height()
            self.vpane.forget(self.drawer)
        self._drawer_label()
        self.top.after(50, lambda: (self.follow(force=True), self.save()))

    def save(self):
        if self.closed:
            return
        try:
            self.settings['geometry'] = self.top.geometry()
            self.settings['drawer'] = self.drawer_open
            self.settings['tracker_left'] = self.tracker_left
            if self.atlas:
                for side in ('left', 'right'):
                    if self.columns[side].winfo_width() > 1:
                        self.settings[f'atlas_{side}_w'] = self.columns[side].winfo_width()
                hs = [self.boxes['view:' + k].winfo_height() for k in ATLAS['left']]
                if all(h > 1 for h in hs):
                    self.settings['atlas_left_h'] = hs
                if self.history:
                    rh = [self.boxes['view:' + ATLAS['right'][0]].winfo_height(), self.history_box.winfo_height()]
                    if all(h > 1 for h in rh):
                        self.settings['atlas_right_h'] = rh
                self.settings['history_mine'] = bool(self.history_mine.get()) if self.history else False
            elif self.boxes['tracker'].winfo_width() > 1:
                self.settings['tracker_w'] = self.boxes['tracker'].winfo_width()
            if self.drawer_open and self.drawer.winfo_height() > 1:
                self.settings['drawer_h'] = self.drawer.winfo_height()
        except self.tk.TclError:
            return
        if self.on_settings:
            self.on_settings(dict(self.settings))

    # ----------------------------------------------------------------------------- windows
    def follow(self, force=False):
        if self.closed or self.detached:
            return
        for role, g in self.guests.items():
            if self.in_drawer(role) and not self.drawer_open:
                g.park()
                continue
            p = self.panes[role]
            if not p.winfo_ismapped():
                continue
            g.place(p.winfo_rootx(), p.winfo_rooty(), p.winfo_width(), p.winfo_height(), force)

    def finder(self, role):
        if role.startswith('view:'):
            return r'^PopTracker view: ' + re.escape(role[5:]) + r'$', False, 'tracker'
        title_re, owned = FINDERS[role]
        return title_re, owned, 'game' if role == 'lua' else role

    def tick(self):
        if self.closed:
            return
        pids = self.pids() or {}
        for role in self.roles:
            g = self.guests.get(role)
            if g and not g.alive():
                del self.guests[role]
                self.state[role] = 'closed'
                self.log(f'one window: {role} closed')
            elif not g and self.state[role] == 'waiting' and self.ticks_left > 0:
                title_re, owned, pid_role = self.finder(role)
                h = find_window(pids.get(pid_role), title_re, owned)
                if h:
                    g = Guest(h)
                    self.guests[role] = g
                    if not self.detached:
                        g.attach(self.frame_hwnd())
                    self.state[role] = 'ok'
                    self.log(f'one window: {role} attached ({window_title(h)!r})')
        if self.history:
            self.read_history(pids.get('client'))
        self.ticks_left -= 1
        self.update_status()
        self.follow()
        self.top.after(500, self.tick)

    # ----------------------------------------------------------------------------- item history (C268)
    def _history_box(self):
        tk, ttk = self.tk, self.ttk
        box = self.history_box = ttk.Frame(self.columns['right'], style='Pane.TFrame')
        head = ttk.Frame(box, style='Head.TFrame', padding=(8, 2))
        head.pack(fill='x')
        ttk.Label(head, text=self.L('history'), style='Head.TLabel').pack(side='left')
        self.history_mine = tk.BooleanVar(value=bool(self.settings.get('history_mine', False)))
        tk.Checkbutton(head, text=self.L('history_mine'), variable=self.history_mine, command=self.render_history,
                       bg='#1e293b', fg='#cbd5e1', selectcolor='#0f172a', activebackground='#1e293b',
                       activeforeground='#f8fafc', bd=0, highlightthickness=0, font=('Segoe UI', 9)).pack(side='right')
        body = ttk.Frame(box, style='Pane.TFrame')
        body.pack(fill='both', expand=True)
        bar = ttk.Scrollbar(body, orient='vertical')
        bar.pack(side='right', fill='y')
        t = self.history_text = tk.Text(body, bg='#000000', fg='#94a3b8', bd=0, highlightthickness=0, wrap='word',
                                        font=('Segoe UI', 9), padx=6, pady=4, yscrollcommand=bar.set, cursor='arrow')
        bar.configure(command=t.yview)
        t.pack(fill='both', expand=True)
        for tag, color in (('time', '#475569'), ('me', '#facc15'), ('player', '#60a5fa'), ('item', '#c084fc'),
                           ('loc', '#4ade80'), ('hint', '#fb923c'), ('sys', '#94a3b8')):
            t.tag_configure(tag, foreground=color)
        t.insert('end', self.L('history_wait'), 'sys')
        t.configure(state='disabled')

    def read_history(self, client_pid):
        if not self.tail:
            path = find_client_log(self.history.get('logs'), client_pid)
            if not path:
                return
            self.tail = LogTail(path)
            self.log(f'one window: item history from {path.name}')
        new = self.tail.read()
        if not new:
            return
        self.messages = (self.messages + new)[-1500:]
        self.render_history(new if len(self.messages) > len(new) else None)

    def render_history(self, new=None):
        """new: only these messages are added; None: everything is drawn again (filter changed)."""
        t = self.history_text
        at_end = t.yview()[1] > 0.98
        t.configure(state='normal')
        if new is None:
            t.delete('1.0', 'end')
        mine = self.history_mine.get()
        shown = 0
        for when, text in (new if new is not None else self.messages):
            parts, involves_me = message_parts(text, self.history.get('me'))
            if mine and not involves_me:
                continue
            if t.index('end-1c') != '1.0':
                t.insert('end', '\n')
            if when:
                t.insert('end', when + '  ', 'time')
            for chunk, tag in parts:
                t.insert('end', chunk, tag)
            shown += 1
        t.configure(state='disabled')
        if at_end or new is None:
            t.see('end')

    def history_lines(self):
        """The history as shown (tests)."""
        return self.history_text.get('1.0', 'end-1c').splitlines() if self.history else []

    def frame_hwnd(self):
        return int(self.top.wm_frame(), 16)

    def update_status(self):
        parts = []
        views = [r for r in self.roles if r.startswith('view:')]
        for role in self.roles:
            st = 'detached' if self.detached and self.state[role] == 'ok' else self.state[role]
            p = self.panes[role]
            p.label.configure(text='' if st == 'ok' else (self.L(st) if role.startswith('view:') else f'{self.L(role)} · {self.L(st)}'))
            if role.startswith('view:') or (st == 'waiting' and self.ticks_left <= 0):
                continue
            parts.append(f'{self.L(role)} {self.L(st)}')
        if views:
            ok = sum(self.state[r] == 'ok' for r in views)
            parts.insert(2, f"{self.L('panels')} {ok}/{len(views)}" + (' ✓' if ok == len(views) else ''))
        self.status.set('   ·   '.join(parts))

    def toggle_detach(self):
        if self.detached:
            self.detached = False
            for g in self.guests.values():
                g.attach(self.frame_hwnd())
            self.follow(force=True)
        else:
            self.detached = True
            for g in self.guests.values():
                g.detach()
        self.detach_btn.configure(text=self.L('attach' if self.detached else 'detach'))
        self.update_status()

    def close(self):
        """Give every window back (the game goes on) and close the dock."""
        if self.closed:
            return
        self.save()
        self.closed = True
        for g in self.guests.values():
            g.detach()
        try:
            self.top.destroy()
        except self.tk.TclError:
            pass
