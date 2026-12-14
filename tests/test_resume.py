"""C261: "Resume a game" history and archipelago.gg room links in the one-button launcher (play.py).

  py -3 tests/test_resume.py <apworld source dir>
No network, no Archipelago: room pages, room status and the server are fakes. The real flows (local server
restarted on the same game, room woken on a new port) are tested by tools/ingame/run_play.py --flow resume|room.
"""
import importlib.util, json, sys, tempfile, time, types
from pathlib import Path

src = Path(sys.argv[1]).resolve()
pkg = types.ModuleType('pn'); pkg.__path__ = [str(src)]; sys.modules['pn'] = pkg
spec = importlib.util.spec_from_file_location('pn.play', src / 'play.py')
play = importlib.util.module_from_spec(spec); sys.modules['pn.play'] = play; spec.loader.exec_module(play)

ok = total = 0
def check(name, cond, detail=''):
    global ok, total
    total += 1; ok += bool(cond)
    print('PASS' if cond else 'FAIL', 'resume', name, '' if cond else detail, flush=True)

RID = 'AbCdEfGhIjKlMnOpQrStUv'   # 22 characters, like archipelago.gg room ids
# --- room links
check('room link https', play.room_link(f'https://archipelago.gg/room/{RID}') == ('https://archipelago.gg', RID))
check('room link without scheme, trailing slash', play.room_link(f' archipelago.gg/room/{RID}/ ') == ('https://archipelago.gg', RID))
check('room link with port (test site)', play.room_link(f'http://127.0.0.1:8123/room/{RID}') == ('http://127.0.0.1:8123', RID))
check('an address is not a room link', play.room_link('archipelago.gg:38281') is None)
check('a short id is not a room link', play.room_link('https://archipelago.gg/room/abc') is None)

# --- waking a room
def site(ports):
    """Fake archipelago.gg: room_status returns the next port of the list each time."""
    calls = []
    def get(url):
        calls.append(url)
        if '/api/room_status/' in url:
            return json.dumps({'last_port': ports.pop(0) if len(ports) > 1 else ports[0]}).encode()
        return b'<html>room</html>'
    return calls, get
calls, get = site([38281])
addr = play.room_address(('https://archipelago.gg', RID), log=lambda m: None, get=get)
check('room page opened (wake) then status read', calls == [f'https://archipelago.gg/room/{RID}', f'https://archipelago.gg/api/room_status/{RID}'], calls)
check('room address = host:last_port', addr == 'archipelago.gg:38281', addr)
for bad in (-1, 0, None):
    try: play.room_address(('https://archipelago.gg', RID), log=lambda m: None, get=site([bad])[1]); r = False
    except play.Unreachable: r = True
    check(f'no usable port ({bad}): unreachable', r)

play.time.sleep = lambda s: None          # retries without waiting
def fake_fetch(fail_times, seen):
    def fetch(addr, slot, pw, log, expect_seed=None):
        seen.append((addr, slot, expect_seed))
        if len(seen) <= fail_times: raise play.Unreachable('could not reach the server')
        return Path(f'{expect_seed or "S"}_{slot}.apnuzleafgreen')
    return fetch
# The room wakes up: no port at first, then the old port (server not up yet), then the new one.
seen = []; calls, get = site([0, 40000, 40001])
addr, patch = play.connect_game(f'https://archipelago.gg/room/{RID}', 'Ash', '', lambda m: None, expect_seed='SEED',
                                fetch=fake_fetch(1, seen), get=get)
check('room link: retried until the server answered', addr == 'archipelago.gg:40001' and len(seen) == 2, (addr, seen))
check('room link: seed passed to the server check', all(x[2] == 'SEED' for x in seen))
check('room link: woken once at the start', sum('/room/' in c and '/api/' not in c for c in calls) == 1, calls)
try:
    play.connect_game(f'https://archipelago.gg/room/{RID}', 'Ash', '', lambda m: None, fetch=fake_fetch(99, []),
                      get=site([0])[1], timeout=-1); r = False
except play.Unreachable: r = True
check('room link: gives up after the timeout', r)
seen = []
addr, patch = play.connect_game(' localhost:38281 ', 'Ash', 'pw', lambda m: None, fetch=fake_fetch(0, seen), get=None)
check('plain address: one try, no web request', addr == 'localhost:38281' and seen == [('localhost:38281', 'Ash', None)], seen)
try: play.connect_game('localhost:38281', 'Ash', '', lambda m: None, fetch=fake_fetch(1, [])); r = False
except play.Unreachable: r = True
check('plain address unreachable: error at once (no wake possible)', r)

# --- history
with tempfile.TemporaryDirectory() as d:
    d = Path(d); gj = d / 'games.json'
    patch = d / 'AP_1_P1_Ash.apnuzleafgreen'; patch.write_bytes(b'x'); md = d / 'AP_1.archipelago'; md.write_bytes(b'x')
    solo = play.record_game({'kind': 'solo', 'slot': 'Ash', 'patch': patch, 'multidata': md, 'port': 50001}, gj)
    jp = d / 'SEED_Misty.apnuzleafgreen'; jp.write_bytes(b'x')
    join = play.record_game(play.join_entry(f'https://archipelago.gg/room/{RID}', 'archipelago.gg:40001', jp, 'Misty', ''), gj)
    games = play.load_games(gj)
    check('history: newest first', [g['kind'] for g in games] == ['join', 'solo'], games)
    check('history: room link and seed kept for a join', games[0].get('room', '').endswith(RID) and games[0].get('seed') == 'SEED', games[0])
    check('history: no password stored', 'pw' not in json.dumps(games) and games[0].get('password') is None)
    again = play.record_game(dict(solo, port=50002), gj)
    games = play.load_games(gj)
    check('history: same game updated, not added', len(games) == 2 and games[0]['id'] == solo['id'] and games[0]['port'] == 50002, games)
    host = play.record_game({'kind': 'host', 'multidata': md, 'port': 38281, 'players': ['Ash', 'Misty']}, gj)
    check('history: host game (server only) listed', play.load_games(gj)[0]['kind'] == 'host')
    patch.unlink()
    check('history: game whose files are gone is hidden', [g['kind'] for g in play.load_games(gj)] == ['host', 'join'])
    for i in range(40):
        p = d / f'P{i}.apnuzleafgreen'; p.write_bytes(b'x')
        play.record_game({'kind': 'join', 'slot': 'A', 'patch': p, 'address': f'h:{i}'}, gj)
    check('history: capped', len(play.load_games(gj)) == play.MAX_GAMES)
    # resume of a joined game: a downloaded patch is checked against the server's seed; a given patch file is reused
    seen = []
    play.resume_join(join, 'archipelago.gg:40001', '', lambda m: None, fetch=fake_fetch(0, seen))
    check('resume join: server seed checked', seen and seen[0][2] == 'SEED', seen)
    given = play.record_game(play.join_entry('localhost:1', 'localhost:1', jp, 'Misty', 'secret'), gj)
    check('history: password not stored, only that one is needed', given.get('password') is True and 'secret' not in gj.read_text())
    given.pop('seed', None)
    addr, p = play.resume_join(given, 'localhost:1', '', lambda m: None)
    check('resume join with a patch file: same file, no download', p == jp and addr == 'localhost:1', (addr, p))

# --- C263 upload to archipelago.gg: a refused upload comes back as the upload page with the site's message
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
class Refuse(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_POST(self):
        self.rfile.read(int(self.headers['Content-Length']))
        self.send_response(200); self.end_headers()
        self.wfile.write(b'<html><div class="flash">Uploaded data contained no multidata. Please try again.</div></html>')
site = ThreadingHTTPServer(('127.0.0.1', 0), Refuse); threading.Thread(target=site.serve_forever, daemon=True).start()
with tempfile.TemporaryDirectory() as d:
    z = Path(d) / 'AP_1.zip'; z.write_bytes(b'PK\x05\x06' + bytes(18))
    try: play.upload_game(z, lambda m: None, base=f'http://127.0.0.1:{site.server_address[1]}'); r = ''
    except RuntimeError as e: r = str(e)
check('refused upload: the site message is shown', 'upload refused' in r and 'no multidata' in r, r)
site.shutdown()

# --- port check
import socket
with socket.socket() as busy:
    busy.bind(('0.0.0.0', 0)); busy.listen()
    check('port in use detected', not play.port_free(busy.getsockname()[1]))
check('free port detected', play.port_free(play.free_port()))
print(f'TOTAL {ok}/{total}')
sys.exit(0 if ok == total else 1)
