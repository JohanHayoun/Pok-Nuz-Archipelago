"""Pokémon Nuz' one-button play launcher (Archipelago Launcher component).

Runs inside Archipelago's own Python (no separate install). Flows:
  Solo  : options form or YAML -> generate -> local hidden server -> patch -> Nuz launcher + client
  Host  : several YAML -> generate -> archipelago.gg upload page or server on this PC
  Join  : patch file + address -> patch -> Nuz launcher + client
  YAML  : options form -> save a YAML to send to the host

Command line (also used by the automated tests), after the component name:
  --solo <yaml>  |  --host <yaml dir> [--local-server PORT]  |  --join <patch> --connect <addr>
  [--bizhawk <dir>] [--lang fr|en] [--no-client] [--wait]
The Nuz launcher kit (launch_nuz.py, save_worker.py, connector/) is embedded in this apworld under
kit/ and extracted to <Archipelago user dir>/nuz_kit/<hash>/ before use.
"""
import hashlib, json, locale, os, pkgutil, runpy, shutil, socket, subprocess, sys, threading, time, zipfile
from pathlib import Path

GAME = "Pokemon Nuz'"
PATCH_SUFFIX = '.apnuzleafgreen'
NO_WINDOW = 0x08000000 if os.name == 'nt' else 0

# ----------------------------------------------------------------------------------- texts
T = {
    'title': ("Pokémon Nuz' — Jouer", "Pokémon Nuz' — Play"),
    'solo': ('Jouer en solo', 'Play solo'),
    'solo_d': ('Crée une partie pour vous seul et lance le jeu.', 'Creates a game just for you and starts it.'),
    'host': ('Héberger une partie', 'Host a game'),
    'host_d': ('Rassemblez les YAML de tous les joueurs et créez la partie.', "Collect every player's YAML and create the game."),
    'join': ('Rejoindre une partie', 'Join a game'),
    'join_d': ("Il suffit de l'adresse envoyée par l'hôte et de votre nom de joueur.", 'All you need is the address from the host and your player name.'),
    'yaml': ('Créer mon YAML', 'Make my YAML'),
    'yaml_d': ("Choisissez vos options et enregistrez le fichier à envoyer à l'hôte.", 'Choose your options and save the file to send to the host.'),
    'settings': ('Dossier BizHawk…', 'BizHawk folder…'),
    'lang': ('English', 'Français'),
    'name': ('Nom du joueur', 'Player name'),
    'start': ('Lancer', 'Start'),
    'save': ('Enregistrer…', 'Save…'),
    'use_yaml': ('Utiliser un fichier YAML…', 'Use a YAML file…'),
    'cancel': ('Annuler', 'Cancel'),
    'pick_bizhawk': ('Choisissez le dossier de BizHawk (celui qui contient EmuHawk.exe)', 'Choose the BizHawk folder (the one with EmuHawk.exe)'),
    'no_emuhawk': ("EmuHawk.exe est introuvable dans ce dossier.", 'EmuHawk.exe is not in this folder.'),
    'first_bizhawk': ("BizHawk va s'ouvrir une fois pour créer ses réglages.\nFermez-le ensuite, le jeu se lancera.",
                      'BizHawk will open once to create its settings.\nClose it afterwards and the game will start.'),
    'generating': ('Génération de la partie…', 'Generating the game…'),
    'gen_failed': ('La génération a échoué :', 'Generation failed:'),
    'patching': ('Création de la ROM…', 'Building the ROM…'),
    'patch_failed': ('La création de la ROM a échoué :', 'Building the ROM failed:'),
    'server': ('Démarrage du serveur…', 'Starting the server…'),
    'starting': ('Lancement de BizHawk…', 'Starting BizHawk…'),
    'playing': ('Bonne partie ! Fermez BizHawk pour terminer.', 'Have fun! Close BizHawk when you are done.'),
    'launch_failed': ('Le lancement a échoué :', 'Launch failed:'),
    'done': ('Partie terminée. Votre sauvegarde est conservée.', 'Session over. Your save is kept.'),
    'pick_yamls': ('Choisissez les YAML de tous les joueurs (le vôtre compris)', "Choose every player's YAML (yours included)"),
    'host_how': ('Comment héberger ?', 'How do you want to host?'),
    'host_web': ('Sur archipelago.gg (recommandé, rien à configurer)', 'On archipelago.gg (recommended, nothing to set up)'),
    'host_local': ('Sur ce PC (port à ouvrir sur la box, ou Tailscale/ZeroTier)', 'On this PC (open a port on your router, or use Tailscale/ZeroTier)'),
    'host_web_steps': ("1. La page archipelago.gg/uploads va s'ouvrir, ainsi que le dossier de la partie.\n"
                       "2. Envoyez le fichier {zip} sur la page.\n"
                       "3. Cliquez « Create New Room » et copiez l'adresse (archipelago.gg:XXXXX).\n"
                       "4. Envoyez cette adresse aux joueurs : chacun clique « Rejoindre une partie » avec son nom.\n"
                       "5. Pour jouer vous-même : « Rejoindre une partie » avec votre fichier.",
                       "1. The archipelago.gg/uploads page and the game folder will open.\n"
                       "2. Upload the file {zip} on that page.\n"
                       "3. Click \"Create New Room\" and copy the address (archipelago.gg:XXXXX).\n"
                       "4. Send that address to the players: each clicks \"Join a game\" with their name.\n"
                       "5. To play yourself: \"Join a game\" with your file."),
    'host_local_steps': ("Le serveur tourne dans la fenêtre « Archipelago Server » (ne la fermez pas).\n"
                         "Adresse pour les joueurs : {addr}\n"
                         "Chaque joueur clique « Rejoindre une partie » avec cette adresse et son nom.\n"
                         "Le port {port} doit être ouvert sur votre box, ou utilisez l'adresse Tailscale/ZeroTier.\n"
                         "Pour jouer vous-même : « Rejoindre une partie », adresse localhost:{port}.",
                         "The server runs in the \"Archipelago Server\" window (keep it open).\n"
                         "Address for the players: {addr}\n"
                         "Each player clicks \"Join a game\" with this address and their name.\n"
                         "Port {port} must be open on your router, or use your Tailscale/ZeroTier address.\n"
                         "To play yourself: \"Join a game\", address localhost:{port}."),
    'slot': ('Votre nom de joueur dans la partie (celui de votre YAML)', 'Your player name in the game (the one in your YAML)'),
    'downloading': ('Téléchargement de votre partie depuis le serveur…', 'Downloading your game from the server…'),
    'download_failed': ("Impossible de récupérer votre partie depuis le serveur.\nChoisir un fichier .apnuzleafgreen à la place ?",
                        "Could not get your game from the server.\nChoose an .apnuzleafgreen file instead?"),
    'pick_patch': ('Choisissez votre fichier .apnuzleafgreen', 'Choose your .apnuzleafgreen file'),
    'address': ('Adresse du serveur (ex. archipelago.gg:38281)', 'Server address (e.g. archipelago.gg:38281)'),
    'password': ('Mot de passe (facultatif)', 'Password (optional)'),
    'yaml_saved': ('YAML enregistré :', 'YAML saved:'),
    'busy': ('Une partie est déjà en cours dans cette fenêtre.', 'A game is already running from this window.'),
    'rom_note': ("Si Archipelago demande la ROM, choisissez votre Pokémon Version Vert Feuille (USA/Europe, Rev 1).",
                 'If Archipelago asks for the ROM, choose your Pokémon LeafGreen (USA/Europe, Rev 1).'),
}

# Options shown in the form: (yaml key, label fr, label en, [(value, fr, en)...], default value)
OPTIONS = [
    ('game_mode', 'Mode de jeu', 'Game mode',
     [('nuzlocke_connected', 'Connecté (Pokémon reçus par zone)', 'Connected (Pokémon received per zone)'),
      ('nuzlocke', 'Standard (captures classiques)', 'Standard (normal captures)')], 'nuzlocke_connected'),
    ('nuzlocke_check_mode', 'Validation des zones', 'Zone checks',
     [('zone_challenge', 'Challenge (battre les dresseurs)', 'Challenge (beat the trainers)'),
      ('enter_zone', 'Exploration (traverser la zone)', 'Exploration (cross the zone)')], 'zone_challenge'),
    ('nuzlocke_item_randomization', 'Objets mélangés', 'Shuffled items',
     [('objets_de_progression_uniquement', 'Objets de progression', 'Progression items'),
      ('pokemon_uniquement', 'Pokémon uniquement', 'Pokémon only'),
      ('complet', 'Tous les objets', 'All items')], 'objets_de_progression_uniquement'),
    ('nuzlocke_team_turnover', 'Team Turn-Over', 'Team Turn-Over',
     [('false', 'Non', 'No'), ('true', 'Oui', 'Yes')], 'false'),
    ('nuzlocke_level_cap', 'Level Cap', 'Level cap',
     [('true', 'Oui', 'Yes'), ('false', 'Non', 'No')], 'true'),
    ('nuzlocke_shiny_clause', 'Shiny Clause', 'Shiny clause',
     [('true', 'Oui', 'Yes'), ('false', 'Non', 'No')], 'true'),
    ('nuzlocke_allow_duplicates', 'Doublons autorisés', 'Duplicates allowed',
     [('true', 'Oui', 'Yes'), ('false', 'Non', 'No')], 'true'),
    ('nuzlocke_set_mode', 'Mode Set', 'Set mode',
     [('true', 'Oui', 'Yes'), ('false', 'Non', 'No')], 'true'),
    ('nuzlocke_no_battle_items', 'Pas d’objets en combat', 'No items in battle',
     [('true', 'Oui', 'Yes'), ('false', 'Non', 'No')], 'true'),
    ('wild_pokemon', 'Pokémon sauvages', 'Wild Pokémon',
     [('match_base_stats', 'Aléatoires (stats proches)', 'Random (similar stats)'),
      ('vanilla', 'Originaux', 'Original'),
      ('completely_random', 'Complètement aléatoires', 'Completely random')], 'match_base_stats'),
    ('starters', 'Starters', 'Starters',
     [('vanilla', 'Originaux', 'Original'), ('completely_random_except_legendaries', 'Aléatoires', 'Random')], 'vanilla'),
]


# ----------------------------------------------------------------------------------- helpers
def ap_dir() -> Path:
    import Utils
    return Path(Utils.local_path('.'))


def user_dir(*parts) -> Path:
    import Utils
    p = Path(Utils.user_path(*parts)); return p


def ap_exe(name: str) -> str:
    exe = ap_dir() / (name + ('.exe' if os.name == 'nt' else ''))
    if exe.exists():
        return str(exe)
    raise FileNotFoundError(f'{exe} not found')


def config_path() -> Path:
    return user_dir('nuz_play.json')


def load_config() -> dict:
    try:
        return json.loads(config_path().read_text(encoding='utf-8'))
    except (OSError, ValueError):
        lang = 'fr' if (locale.getlocale()[0] or '').lower().startswith('fr') else 'en'
        return {'lang': lang, 'name': 'Joueur' if lang == 'fr' else 'Player'}


def save_config(cfg: dict) -> None:
    config_path().write_text(json.dumps(cfg, indent=1), encoding='utf-8')


def make_yaml(name: str, values: dict) -> str:
    safe = ''.join(c for c in name if c.isalnum() or c in ' _-').strip()[:16] or 'Player'
    lines = [f'name: {safe}', f'game: "{GAME}"', f'"{GAME}":']
    lines += [f'  {k}: {v}' for k, v in values.items()]
    return '\n'.join(lines) + '\n'


def free_port() -> int:
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0)); return s.getsockname()[1]


def extract_kit() -> Path:
    """Copy the embedded launcher kit to the user dir (once per kit version)."""
    manifest = pkgutil.get_data(__package__, 'kit/MANIFEST').decode('utf-8').split()
    digest = hashlib.sha256(''.join(manifest).encode() + b''.join(pkgutil.get_data(__package__, 'kit/' + n) for n in manifest)).hexdigest()[:16]
    dest = user_dir('nuz_kit', digest)
    if not (dest / 'launch_nuz.py').exists():
        tmp = dest.with_name(dest.name + '.tmp'); shutil.rmtree(tmp, ignore_errors=True)
        for n in manifest:
            t = tmp / n; t.parent.mkdir(parents=True, exist_ok=True)
            t.write_bytes(pkgutil.get_data(__package__, 'kit/' + n))
        shutil.rmtree(dest, ignore_errors=True); tmp.rename(dest)
    test_wrapper = os.environ.get('NUZ_PLAY_TEST_WRAPPER')
    if test_wrapper:  # automated tests only: chain a scenario wrapper in front of the real connector
        test_dir = user_dir('nuz_kit', digest + '-test'); shutil.rmtree(test_dir, ignore_errors=True)
        shutil.copytree(dest, test_dir)
        conn = test_dir / 'connector'
        (conn / 'connector_nuz.lua').rename(conn / 'connector_nuz_real.lua')
        shutil.copy2(test_wrapper, conn / 'connector_nuz.lua')
        return test_dir
    return dest


def generate(players: Path, out: Path, log) -> tuple:
    out.mkdir(parents=True, exist_ok=True)
    r = subprocess.run([ap_exe('ArchipelagoGenerate'), '--player_files_path', str(players), '--outputpath', str(out)],
                       cwd=ap_dir(), capture_output=True, text=True, creationflags=NO_WINDOW)
    zips = sorted(out.glob('AP_*.zip'))
    if r.returncode or not zips:
        raise RuntimeError((r.stdout + r.stderr)[-3000:])
    with zipfile.ZipFile(zips[-1]) as z:
        z.extractall(out)
    log(f'seed: {zips[-1].name}')
    return zips[-1], sorted(out.glob('*' + PATCH_SUFFIX)), next(out.glob('*.archipelago'))


def fetch_patch(address: str, slot: str, password: str = '', log=print) -> Path:
    """Download this slot's patch from the AP server (world.py puts it in slot_data as 'nuz_patch') and
    rebuild the .apnuzleafgreen with the static base patches shipped in this apworld. Cached per seed+slot,
    so the same ROM (and the same Nuz save profile) is used on every reconnect."""
    import base64, io, uuid
    from websockets.sync.client import connect
    addr = address.strip()
    urls = [addr] if '://' in addr else [f'wss://{addr}', f'ws://{addr}']
    errors = []
    for url in urls:
        try:
            with connect(url, max_size=None, open_timeout=10, close_timeout=2) as ws:
                seed = next(p for p in json.loads(ws.recv(timeout=20)) if p.get('cmd') == 'RoomInfo')['seed_name']
                dest = user_dir('nuz_play', 'seeds', f'{seed}_{slot}{PATCH_SUFFIX}')
                if dest.exists():
                    log(f'patch already downloaded: {dest.name}'); return dest
                ws.send(json.dumps([{'cmd': 'Connect', 'game': GAME, 'name': slot, 'password': password or None,
                                     'uuid': uuid.uuid4().hex, 'items_handling': 0, 'tags': ['Tracker', 'NuzPatchDownload'],
                                     'version': {'major': 0, 'minor': 6, 'build': 8, 'class': 'Version'}, 'slot_data': True}]))
                deadline = time.time() + 60
                while time.time() < deadline:
                    for pkt in json.loads(ws.recv(timeout=60)):
                        if pkt.get('cmd') == 'ConnectionRefused':
                            raise RuntimeError('server refused: ' + ', '.join(pkt.get('errors', [])))
                        if pkt.get('cmd') == 'Connected':
                            blob = (pkt.get('slot_data') or {}).get('nuz_patch')
                            if not blob:
                                raise RuntimeError('this game was generated without patch download (older Nuz version)')
                            out = io.BytesIO()
                            with zipfile.ZipFile(io.BytesIO(base64.b64decode(blob))) as src, zipfile.ZipFile(out, 'w', zipfile.ZIP_STORED) as dst:
                                for info in src.infolist():
                                    dst.writestr(info.filename, src.read(info.filename))
                                for name, data_file in (('base_patch_rev0.bsdiff4', 'base_patch_leafgreen.bsdiff4'),
                                                        ('base_patch_rev1.bsdiff4', 'base_patch_leafgreen_rev1.bsdiff4')):
                                    dst.writestr(name, pkgutil.get_data(__package__, 'data/' + data_file))
                            dest.parent.mkdir(parents=True, exist_ok=True)
                            tmp = dest.with_suffix('.tmp'); tmp.write_bytes(out.getvalue()); tmp.replace(dest)
                            log(f'patch downloaded: {dest.name}')
                            return dest
                raise RuntimeError('no answer from the server')
        except RuntimeError:
            raise
        except Exception as e:  # wrong scheme (wss on a plain server), unreachable, timeout
            errors.append(f'{url}: {type(e).__name__}: {e}')
    raise RuntimeError('could not reach the server\n' + '\n'.join(errors))


def patch_rom(patch: Path) -> Path:
    import Patch
    _, rom = Patch.create_rom_file(str(patch))
    return Path(rom)


def bizhawk_ready(biz: Path, ask) -> bool:
    if not (biz / 'EmuHawk.exe').exists():
        return False
    if not (biz / 'config.ini').exists():
        ask('first_bizhawk')
        subprocess.run([str(biz / 'EmuHawk.exe')], cwd=biz)
    return (biz / 'config.ini').exists()


class Session:
    """One play session: Nuz launcher (BizHawk + save bridge) + AP client (+ local server)."""

    def __init__(self, log):
        self.log, self.server, self.client, self.thread, self.result = log, None, None, None, None

    def start_server(self, multidata: Path, port: int, visible=False):
        cmd = [ap_exe('ArchipelagoServer'), '--port', str(port), str(multidata)]
        self.server = subprocess.Popen(cmd, cwd=ap_dir(), creationflags=0 if visible else NO_WINDOW,
                                       stdin=None if visible else subprocess.DEVNULL,
                                       stdout=None if visible else subprocess.DEVNULL, stderr=None if visible else subprocess.DEVNULL)

    def play(self, rom: Path, biz: Path, address: str, password: str = '', client=True):
        kit = extract_kit()
        profiles = user_dir('nuz_profiles'); profiles.mkdir(exist_ok=True)
        args = [str(kit / 'launch_nuz.py'), str(rom), '--bizhawk', str(biz), '--config-source', str(biz / 'config.ini'),
                '--profiles', str(profiles)]

        def run():
            import io, contextlib
            buf = io.StringIO()
            old_argv, old_path = sys.argv, list(sys.path)
            sys.argv = args; sys.path.insert(0, str(kit))
            sys.modules.pop('save_worker', None)
            code = 0
            try:
                with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                    runpy.run_path(str(kit / 'launch_nuz.py'), run_name='__main__')
            except SystemExit as e:
                code = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
                if not isinstance(e.code, int) and e.code: buf.write(str(e.code))
            except Exception as e:  # launcher refusal (ValueError/OSError) or bug
                code = 2; buf.write(f'{type(e).__name__}: {e}')
            finally:
                sys.argv, sys.path[:] = old_argv, old_path
            self.result = (code, buf.getvalue())

        self.thread = threading.Thread(target=run, daemon=True); self.thread.start()
        if client:
            cmd = [ap_exe('ArchipelagoBizHawkClient'), '--connect', address]
            if password: cmd += ['--password', password]
            self.client = subprocess.Popen(cmd, cwd=ap_dir())

    def running(self):
        return self.thread is not None and self.thread.is_alive()

    def stop(self, keep_client=False):
        if self.client and not keep_client and self.client.poll() is None: self.client.terminate()
        if self.server and self.server.poll() is None: self.server.terminate()


def resolve_bizhawk(cfg: dict, explicit=None):
    if explicit: return Path(explicit)
    if cfg.get('bizhawk'): return Path(cfg['bizhawk'])
    # Read host.yaml as text: touching settings.bizhawkclient_options.emuhawk_path opens a file picker
    # when it is unset.
    try:
        import re
        text = user_dir('host.yaml').read_text(encoding='utf-8')
        m = re.search(r'^\s*emuhawk_path:\s*"?([^"\n]+)"?', text, re.M)
        if m and m.group(1).strip() not in ('None', '') and Path(m.group(1).strip()).exists():
            return Path(m.group(1).strip()).parent
    except OSError:
        pass
    return None


# ----------------------------------------------------------------------------------- command line
def run_cli(argv) -> int:
    import argparse
    a = argparse.ArgumentParser(prog="Pokémon Nuz'")
    g = a.add_mutually_exclusive_group(required=True)
    g.add_argument('--solo'); g.add_argument('--host'); g.add_argument('--join', help='patch file, or omit with --slot')
    g.add_argument('--slot', help='join by slot name: the patch is downloaded from the server')
    a.add_argument('--connect', default=''); a.add_argument('--password', default='')
    a.add_argument('--local-server', type=int, default=0); a.add_argument('--bizhawk')
    a.add_argument('--no-client', action='store_true'); a.add_argument('--lang', default='en')
    a.add_argument('--work'); a.add_argument('--wait', action='store_true', help='keep a local server alive after BizHawk exits')
    args = a.parse_args(argv)
    cfg = load_config()
    log = lambda m: print('[nuz-play]', m, flush=True)
    work = Path(args.work) if args.work else user_dir('nuz_play', time.strftime('%Y%m%d_%H%M%S'))
    work.mkdir(parents=True, exist_ok=True)
    biz = resolve_bizhawk(cfg, args.bizhawk) if not args.host else None
    s = Session(log)
    if args.solo or args.host:
        players = work / 'players'; players.mkdir(exist_ok=True)
        sources = [Path(args.solo)] if args.solo else sorted(Path(args.host).glob('*.y*ml'))
        for y in sources: shutil.copy2(y, players / y.name)
        z, patches, multidata = generate(players, work / 'out', log)
        log(f'patches: {[p.name for p in patches]}')
        if args.host:
            if args.local_server:
                s.start_server(multidata, args.local_server); log(f'server on port {args.local_server}')
                if args.wait:
                    s.server.wait()
            print('ZIP', z); return 0
        port = args.local_server or free_port()
        s.start_server(multidata, port); log(f'local server on port {port}')
        address, patch = f'localhost:{port}', patches[0]
    elif args.slot:
        address = args.connect; patch = fetch_patch(address, args.slot, args.password, log)
    else:
        address, patch = args.connect, Path(args.join)
    rom = patch_rom(patch); log(f'rom: {rom}')
    if biz is None or not (biz / 'EmuHawk.exe').exists():
        log('BizHawk folder unknown (use --bizhawk)'); s.stop(); return 2
    s.play(rom, biz, address, args.password, client=not args.no_client)
    while s.running(): time.sleep(0.5)
    code, out = s.result
    log('launcher exit %s\n%s' % (code, out.strip()[-2000:]))
    s.stop()
    return 0 if code == 0 else 3


# ----------------------------------------------------------------------------------- GUI
def _capture_window(widget, path: str) -> None:
    """Test only (NUZ_PLAY_GUI_SELFTEST): save a Tk window to a 24-bit BMP with the Windows GDI."""
    import ctypes, struct
    from ctypes import wintypes
    widget.update()
    hwnd = ctypes.windll.user32.GetParent(widget.winfo_id()) or widget.winfo_id()
    rect = wintypes.RECT(); ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rect))
    w, h = rect.right - rect.left, rect.bottom - rect.top
    user32, gdi32 = ctypes.windll.user32, ctypes.windll.gdi32
    src = user32.GetWindowDC(hwnd); mem = gdi32.CreateCompatibleDC(src)
    bmp = gdi32.CreateCompatibleBitmap(src, w, h); gdi32.SelectObject(mem, bmp)
    user32.PrintWindow(hwnd, mem, 2)
    header = struct.pack('<IiiHHIIiiII', 40, w, -h, 1, 24, 0, 0, 0, 0, 0, 0)
    stride = (w * 3 + 3) & ~3
    buf = ctypes.create_string_buffer(stride * h)
    gdi32.GetDIBits(mem, bmp, 0, h, buf, ctypes.c_char_p(header), 0)
    with open(path, 'wb') as f:
        f.write(b'BM' + struct.pack('<IHHI', 14 + 40 + len(buf.raw), 0, 0, 54) + header + buf.raw)
    gdi32.DeleteObject(bmp); gdi32.DeleteDC(mem); user32.ReleaseDC(hwnd, src)


def run_gui(patch_file=None) -> int:
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox, simpledialog

    cfg = load_config()
    root = tk.Tk()
    L = lambda key: T[key][0 if cfg.get('lang', 'en') == 'fr' else 1]
    state = {'session': None}
    status = tk.StringVar()

    def log(msg):
        status.set(msg); root.update()

    def info(key, **fmt):
        messagebox.showinfo(L('title'), L(key).format(**fmt), parent=root)

    def error(key, detail=''):
        messagebox.showerror(L('title'), L(key) + ('\n\n' + detail if detail else ''), parent=root)

    def wait_bg(fn):
        """Run fn in a thread while keeping the window responsive; re-raise its exception."""
        box = {}
        th = threading.Thread(target=lambda: box.update(r=_try(fn)), daemon=True); th.start()
        while th.is_alive(): root.update(); time.sleep(0.05)
        ok, val = box['r']
        if not ok: raise val
        return val

    def _try(fn):
        try: return True, fn()
        except Exception as e: return False, e

    def choose(title, labels):
        """Small dialog with one button per choice; returns the index, or None if closed."""
        w = tk.Toplevel(root); w.title(L('title')); w.transient(root); w.grab_set()
        f = ttk.Frame(w, padding=14); f.pack(fill='both', expand=True)
        ttk.Label(f, text=title, font=('Segoe UI', 11, 'bold')).pack(anchor='w', pady=(0, 8))
        picked = {}
        for i, text in enumerate(labels):
            ttk.Button(f, text=text, command=lambda i=i: (picked.update(i=i), w.destroy())).pack(fill='x', pady=3)
        root.wait_window(w)
        return picked.get('i')

    def need_bizhawk():
        biz = resolve_bizhawk(cfg)
        while biz is None or not (biz / 'EmuHawk.exe').exists():
            if biz is not None: error('no_emuhawk')
            d = filedialog.askdirectory(title=L('pick_bizhawk'), parent=root)
            if not d: return None
            biz = Path(d)
        cfg['bizhawk'] = str(biz); save_config(cfg)
        if not bizhawk_ready(biz, lambda key: info(key)): return None
        return biz

    def busy():
        s = state['session']
        if s and s.running(): error('busy'); return True
        return False

    def launch(patch: Path, address: str, password='', session=None):
        biz = need_bizhawk()
        if biz is None: return
        s = session or Session(log)
        log(L('patching'))
        try:
            rom = patch_rom(patch)        # may show Archipelago's own ROM picker: main thread
        except Exception as e:
            s.stop(); error('patch_failed', str(e)); log(''); return
        log(L('starting'))
        s.play(rom, biz, address, password)
        state['session'] = s
        log(L('playing'))

        def watch():
            if s.running(): root.after(1000, watch); return
            code, out = s.result
            s.stop(keep_client=s.server is None)
            if code: error('launch_failed', out.strip()[-1500:]); log('')
            else: log(L('done'))
        root.after(1000, watch)

    def options_form(title, on_ok, ok_label):
        w = tk.Toplevel(root); w.title(title); w.transient(root); w.grab_set()
        f = ttk.Frame(w, padding=12); f.pack(fill='both', expand=True)
        ttk.Label(f, text=L('name')).grid(row=0, column=0, sticky='w', pady=3)
        name = tk.StringVar(value=cfg.get('name', 'Player')); ttk.Entry(f, textvariable=name, width=24).grid(row=0, column=1, sticky='we')
        chosen = {}
        saved = cfg.get('options', {})
        for i, (key, fr, en, choices, default) in enumerate(OPTIONS, start=1):
            ttk.Label(f, text=fr if cfg['lang'] == 'fr' else en).grid(row=i, column=0, sticky='w', pady=3, padx=(0, 10))
            labels = [c[1] if cfg['lang'] == 'fr' else c[2] for c in choices]
            current = saved.get(key, default)
            var = tk.StringVar(value=labels[[c[0] for c in choices].index(current)] if current in [c[0] for c in choices] else labels[0])
            ttk.Combobox(f, textvariable=var, values=labels, state='readonly', width=36).grid(row=i, column=1, sticky='we')
            chosen[key] = (var, choices, labels)

        def ok():
            values = {k: c[l.index(v.get())][0] for k, (v, c, l) in chosen.items()}
            cfg['name'] = name.get(); cfg['options'] = values; save_config(cfg)
            w.destroy(); on_ok(make_yaml(name.get(), values), None)

        def use_file():
            p = filedialog.askopenfilename(parent=w, filetypes=[('YAML', '*.yaml *.yml')])
            if p: w.destroy(); on_ok(None, Path(p))
        b = ttk.Frame(f); b.grid(row=len(OPTIONS) + 1, column=0, columnspan=2, pady=(10, 0), sticky='e')
        ttk.Button(b, text=L('use_yaml'), command=use_file).pack(side='left', padx=4)
        ttk.Button(b, text=L('cancel'), command=w.destroy).pack(side='left', padx=4)
        ttk.Button(b, text=ok_label, command=ok).pack(side='left', padx=4)

    def do_solo():
        if busy(): return

        def go(text, path):
            work = user_dir('nuz_play', time.strftime('solo_%Y%m%d_%H%M%S'))
            players = work / 'players'; players.mkdir(parents=True)
            if path: shutil.copy2(path, players / path.name)
            else: (players / 'player.yaml').write_text(text, encoding='utf-8')
            log(L('generating'))
            try:
                _, patches, multidata = wait_bg(lambda: generate(players, work / 'out', log))
            except Exception as e:
                error('gen_failed', str(e)); log(''); return
            s = Session(log); port = free_port()
            log(L('server')); s.start_server(multidata, port)
            launch(patches[0], f'localhost:{port}', session=s)
        options_form(L('solo'), go, L('start'))

    def do_yaml():
        def go(text, path):
            if path: return
            out = filedialog.asksaveasfilename(parent=root, defaultextension='.yaml', initialfile=f"{cfg.get('name', 'Player')}.yaml",
                                               filetypes=[('YAML', '*.yaml')])
            if out:
                Path(out).write_text(text, encoding='utf-8'); info('yaml_saved'); log(out)
        options_form(L('yaml'), go, L('save'))

    def do_host():
        files = filedialog.askopenfilenames(parent=root, title=L('pick_yamls'), filetypes=[('YAML', '*.yaml *.yml')])
        if not files: return
        work = user_dir('nuz_play', time.strftime('host_%Y%m%d_%H%M%S'))
        players = work / 'players'; players.mkdir(parents=True)
        for f in files: shutil.copy2(f, players / Path(f).name)
        log(L('generating'))
        try:
            z, patches, multidata = wait_bg(lambda: generate(players, work / 'out', log))
        except Exception as e:
            error('gen_failed', str(e)); log(''); return
        web = choose(L('host_how'), [L('host_web'), L('host_local')]) == 0
        if web:
            if os.name == 'nt': os.startfile(str(work / 'out'))
            import webbrowser
            webbrowser.open('https://archipelago.gg/uploads')
            info('host_web_steps', zip=z.name)
        else:
            port = 38281
            s = Session(log); s.start_server(multidata, port, visible=True)
            try:
                ip = socket.gethostbyname(socket.gethostname())
            except OSError:
                ip = '<IP>'
            info('host_local_steps', addr=f'{ip}:{port}', port=port)

    def do_join(patch_file=None):
        if busy(): return
        addr = simpledialog.askstring(L('join'), L('address'), initialvalue=cfg.get('address', 'archipelago.gg:'), parent=root)
        if not addr: return
        slot = None
        if not patch_file:
            slot = simpledialog.askstring(L('join'), L('slot'), initialvalue=cfg.get('name', ''), parent=root)
            if not slot: return
        pw = simpledialog.askstring(L('join'), L('password'), parent=root) or ''
        cfg['address'] = addr; save_config(cfg)
        if slot:
            log(L('downloading'))
            try:
                patch_file = wait_bg(lambda: fetch_patch(addr, slot.strip(), pw, log))
            except Exception as e:
                if not messagebox.askyesno(L('title'), L('download_failed') + '\n\n' + str(e)[-800:], parent=root): log(''); return
                patch_file = filedialog.askopenfilename(parent=root, title=L('pick_patch'), filetypes=[("Pokémon Nuz'", '*' + PATCH_SUFFIX)])
                if not patch_file: log(''); return
        launch(Path(patch_file), addr.strip(), pw)

    def set_bizhawk():
        d = filedialog.askdirectory(title=L('pick_bizhawk'), parent=root)
        if d:
            if (Path(d) / 'EmuHawk.exe').exists(): cfg['bizhawk'] = d; save_config(cfg); log(d)
            else: error('no_emuhawk')

    def toggle_lang():
        cfg['lang'] = 'en' if cfg.get('lang') == 'fr' else 'fr'; save_config(cfg); build()

    def build():
        for c in root.winfo_children(): c.destroy()
        root.title(L('title'))
        f = ttk.Frame(root, padding=16); f.pack(fill='both', expand=True)
        ttk.Label(f, text="Pokémon Nuz'", font=('Segoe UI', 18, 'bold')).pack(anchor='w')
        for key, cmd in (('solo', do_solo), ('host', do_host), ('join', do_join), ('yaml', do_yaml)):
            row = ttk.Frame(f); row.pack(fill='x', pady=4)
            ttk.Button(row, text=L(key), width=22, command=cmd).pack(side='left')
            ttk.Label(row, text=L(key + '_d'), wraplength=360).pack(side='left', padx=10)
        ttk.Label(f, text=L('rom_note'), wraplength=520, foreground='#555').pack(anchor='w', pady=(10, 0))
        bottom = ttk.Frame(f); bottom.pack(fill='x', pady=(10, 0))
        ttk.Button(bottom, text=L('settings'), command=set_bizhawk).pack(side='left')
        ttk.Button(bottom, text=L('lang'), command=toggle_lang).pack(side='right')
        ttk.Label(f, textvariable=status, wraplength=520).pack(anchor='w', pady=(8, 0))

    def on_close():
        s = state['session']
        if s and s.running() and not messagebox.askyesno(L('title'), L('busy') + '\n\nOK ?', parent=root): return
        root.destroy()
    root.protocol('WM_DELETE_WINDOW', on_close)
    build()
    if patch_file: root.after(200, lambda: do_join(patch_file))
    selftest = os.environ.get('NUZ_PLAY_GUI_SELFTEST')
    if selftest:
        def shoot():
            for lang in ('fr', 'en'):
                cfg['lang'] = lang; build(); root.update(); time.sleep(0.3)
                _capture_window(root, os.path.join(selftest, f'main_{lang}.bmp'))
                options_form(L('solo'), lambda *a: None, L('start'))
                form = root.winfo_children()[-1]; form.update(); time.sleep(0.3)
                _capture_window(form, os.path.join(selftest, f'solo_{lang}.bmp')); form.destroy()
            root.destroy()
        root.after(500, shoot)
    root.mainloop()
    s = state['session']
    if s:
        while s.running(): time.sleep(0.5)
        s.stop()
    return 0


def main(*args) -> None:
    import Utils
    Utils.init_logging('PokemonNuzPlay', exception_logger='Client')
    argv = [a for a in args if a]
    patch = argv[0] if argv and argv[0].endswith(PATCH_SUFFIX) else None   # opened with a patch file
    sys.exit(run_gui(patch) if patch or not argv else run_cli(argv))
