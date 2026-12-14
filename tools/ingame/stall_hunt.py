"""Repeat run_play.py --flow hostjoin until the game stalls, then capture diagnostics before anything is killed.

  py -3 tools/ingame/stall_hunt.py [--runs N] [--stall S]

A stall = results/heartbeat.txt (written every 120 frames by nuz_test_wrapper.lua) unchanged for --stall seconds
(frames stopped), or results/scenario.log unchanged for --no-progress seconds (frames run, the scenario is stuck). On a stall it writes <work>/stall/: screenshots of every window of the test's
processes (PrintWindow, PNG), window titles, CPU times sampled twice, the processes' TCP sockets, and copies of the
newest client/server logs. The processes are left running for inspection; their PIDs are in stall/processes.txt.
"""
import argparse, ctypes, shutil, struct, subprocess, sys, time, zlib
from ctypes import wintypes
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENV = HERE.parents[2] / 'env'
AP = ENV / 'Archipelago-0.6.8'
NAMES = ('EmuHawk.exe', 'ArchipelagoBizHawkClient.exe', 'ArchipelagoServer.exe', 'ArchipelagoLauncher.exe')


def procs():
    out = subprocess.run(['powershell', '-NoProfile', '-Command',
                          'Get-Process EmuHawk,ArchipelagoBizHawkClient,ArchipelagoServer,ArchipelagoLauncher -ErrorAction SilentlyContinue'
                          ' | ForEach-Object { "{0}`t{1}`t{2}`t{3}`t{4}" -f $_.Id,$_.ProcessName,$_.CPU,$_.Responding,$_.MainWindowTitle }'],
                         capture_output=True, text=True).stdout
    return [l.split('\t') for l in out.splitlines() if l.strip()]


def png(path, w, h, bgr_rows):
    rows = []
    for r in bgr_rows:
        px = bytearray(r[:w * 3]); px[0::3], px[2::3] = r[2:w * 3:3], r[0:w * 3:3]
        rows.append(b'\0' + bytes(px))
    def chunk(t, d): return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    Path(path).write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0))
                           + chunk(b'IDAT', zlib.compress(b''.join(rows), 6)) + chunk(b'IEND', b''))


def shoot_windows(pids, outdir):
    user32, gdi32 = ctypes.windll.user32, ctypes.windll.gdi32
    found = []
    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(hwnd, _):
        pid = wintypes.DWORD(); user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value in pids and user32.IsWindowVisible(hwnd):
            n = user32.GetWindowTextLengthW(hwnd); buf = ctypes.create_unicode_buffer(n + 1); user32.GetWindowTextW(hwnd, buf, n + 1)
            found.append((hwnd, pid.value, buf.value))
        return True
    user32.EnumWindows(cb, 0)
    lines = []
    for i, (hwnd, pid, title) in enumerate(found):
        rect = wintypes.RECT(); user32.GetWindowRect(hwnd, ctypes.byref(rect))
        w, h = rect.right - rect.left, rect.bottom - rect.top
        lines.append(f'{pid}\t{hwnd}\t{w}x{h}\t{title}')
        if w <= 0 or h <= 0 or w * h > 4000 * 3000: continue
        src = user32.GetWindowDC(hwnd); mem = gdi32.CreateCompatibleDC(src)
        bmp = gdi32.CreateCompatibleBitmap(src, w, h); gdi32.SelectObject(mem, bmp)
        user32.PrintWindow(hwnd, mem, 2)
        header = struct.pack('<IiiHHIIiiII', 40, w, -h, 1, 24, 0, 0, 0, 0, 0, 0)
        stride = (w * 3 + 3) & ~3; buf = ctypes.create_string_buffer(stride * h)
        gdi32.GetDIBits(mem, bmp, 0, h, buf, ctypes.c_char_p(header), 0)
        gdi32.DeleteObject(bmp); gdi32.DeleteDC(mem); user32.ReleaseDC(hwnd, src)
        png(outdir / f'win{i:02d}_{pid}.png', w, h, [buf.raw[y * stride:(y + 1) * stride] for y in range(h)])
    (outdir / 'windows.txt').write_text('\n'.join(lines) + '\n', encoding='utf-8')


def _grab(hwnd):
    """PrintWindow capture of one window: (x, y, w, h, bgr bytes, stride) or None."""
    user32, gdi32 = ctypes.windll.user32, ctypes.windll.gdi32
    rect = wintypes.RECT(); user32.GetWindowRect(hwnd, ctypes.byref(rect))
    w, h = rect.right - rect.left, rect.bottom - rect.top
    if w <= 0 or h <= 0 or w * h > 4000 * 3000: return None
    src = user32.GetWindowDC(hwnd); mem = gdi32.CreateCompatibleDC(src)
    bmp = gdi32.CreateCompatibleBitmap(src, w, h); gdi32.SelectObject(mem, bmp)
    user32.PrintWindow(hwnd, mem, 2)
    header = struct.pack('<IiiHHIIiiII', 40, w, -h, 1, 24, 0, 0, 0, 0, 0, 0)
    stride = (w * 3 + 3) & ~3; buf = ctypes.create_string_buffer(stride * h)
    gdi32.GetDIBits(mem, bmp, 0, h, buf, ctypes.c_char_p(header), 0)
    gdi32.DeleteObject(bmp); gdi32.DeleteDC(mem); user32.ReleaseDC(hwnd, src)
    return rect.left, rect.top, w, h, buf.raw, stride


def shoot_dock(title_start, out):
    """C265: picture of the all-in-one window: the dock and the windows it owns, each captured with PrintWindow and
    pasted at its place (other programs on the screen are never captured). Returns the owned windows' titles."""
    user32 = ctypes.windll.user32
    user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
    user32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
    wins = []
    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(hwnd, _):
        if user32.IsWindowVisible(hwnd):
            n = user32.GetWindowTextLengthW(hwnd); b = ctypes.create_unicode_buffer(n + 1); user32.GetWindowTextW(hwnd, b, n + 1)
            wins.append((hwnd, b.value, user32.GetWindowLongPtrW(hwnd, -8)))
        return True
    user32.EnumWindows(cb, 0)
    dock = next((h for h, t, _ in wins if t.startswith(title_start)), None)
    if not dock: return None
    owned = [(h, t) for h, t, o in wins if o == dock]
    base = _grab(dock)
    if not base: return None
    X, Y, W, H, data, stride = base
    canvas = [bytearray(data[y * stride:y * stride + W * 3]) for y in range(H)]
    for h, _ in reversed(owned):          # EnumWindows is top first: paste bottom first
        g = _grab(h)
        if not g: continue
        x, y, w, hh, d, st = g
        x0, x1 = max(x, X), min(x + w, X + W)
        if x1 <= x0: continue
        for row in range(max(y, Y), min(y + hh, Y + H)):
            r = d[(row - y) * st:(row - y) * st + w * 3]
            canvas[row - Y][(x0 - X) * 3:(x1 - X) * 3] = r[(x0 - x) * 3:(x1 - x) * 3]
    png(out, W, H, [bytes(r) for r in canvas])
    return [t for _, t in owned]

def diagnose(work):
    d = work / 'stall'; d.mkdir(exist_ok=True)
    p1 = procs(); time.sleep(10); p2 = procs()
    cpu1 = {r[0]: r[2] for r in p1}
    (d / 'processes.txt').write_text('pid\tname\tcpu_t0\tcpu_t10s\tresponding\ttitle\n' + ''.join(
        f'{r[0]}\t{r[1]}\t{cpu1.get(r[0], "?")}\t{r[2]}\t{r[3]}\t{r[4]}\n' for r in p2), encoding='utf-8')
    pids = {int(r[0]) for r in p2}
    shoot_windows(pids, d)
    net = subprocess.run(['netstat', '-ano', '-p', 'TCP'], capture_output=True, text=True).stdout.splitlines()
    (d / 'netstat.txt').write_text('\n'.join(l for l in net if l.split() and l.split()[-1].isdigit() and int(l.split()[-1]) in pids) + '\n')
    for pat in ('BizHawkClient_*', 'Server_*', 'PokemonNuzPlay_*'):
        for f in sorted((AP / 'logs').glob(pat), key=lambda p: p.stat().st_mtime)[-2:]:
            shutil.copy2(f, d / f.name)
    print(f'STALL captured in {d}; processes left running: {sorted(pids)}', flush=True)


def main():
    a = argparse.ArgumentParser(); a.add_argument('--runs', type=int, default=25); a.add_argument('--stall', type=int, default=75); a.add_argument('--no-progress', type=int, default=240)
    args = a.parse_args()
    for n in range(1, args.runs + 1):
        before = set(ENV.glob('ingame/play_hostjoin_*'))
        run = subprocess.Popen([sys.executable, str(HERE / 'run_play.py'), '--flow', 'hostjoin', '--timeout', '7200'],
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        work, last, since, slog, slog_since = None, None, time.time(), None, time.time()
        while run.poll() is None:
            time.sleep(3)
            if work is None:
                new = set(ENV.glob('ingame/play_hostjoin_*')) - before
                work = next(iter(new), None)
                continue
            hb = work / 'results' / 'heartbeat.txt'
            cur = hb.read_text(errors='replace') if hb.exists() else None
            sl = work / 'results' / 'scenario.log'
            size = sl.stat().st_size if sl.exists() else None
            if size != slog: slog, slog_since = size, time.time()
            if cur != last: last, since = cur, time.time()
            elif cur is not None and time.time() - since > args.stall:
                print(f'run {n}: STALL (frames stopped) at heartbeat {cur.strip()!r} ({work.name})', flush=True)
                diagnose(work); sys.exit(2)
            if cur is not None and time.time() - slog_since > args.no_progress:
                print(f'run {n}: STALL (frames run, scenario makes no progress) at heartbeat {cur.strip()!r} ({work.name})', flush=True)
                diagnose(work); sys.exit(2)
        out = run.stdout.read().strip().splitlines()
        print(f'run {n}: {out[-1] if out else "no output"}', flush=True)
    print(f'no stall in {args.runs} runs')


if __name__ == '__main__':
    main()
