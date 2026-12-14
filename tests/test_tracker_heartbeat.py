"""C260: the Turn-Over team panel ("Party by seniority") in a new game.

  py -3 tests/test_tracker_heartbeat.py <apworld source dir>
candidate_tracker_heartbeat.publish with a fake emulator and server: the team packet is sent when the
game's save status (0x030052f0) is 1 (save continued) or 0 (new game, never continued: it stayed on
"Waiting for game data" before C260), with the same content; never for another status, a wrong ROM or
a status that changes during the sample.
"""
import asyncio, base64, importlib.util, struct, sys, types
from pathlib import Path

src = Path(sys.argv[1]).resolve()
pkg = types.ModuleType('pn'); pkg.__path__ = [str(src)]; sys.modules['pn'] = pkg
def load(n):
    spec = importlib.util.spec_from_file_location('pn.' + n, src / (n + '.py'))
    m = importlib.util.module_from_spec(spec); sys.modules['pn.' + n] = m; spec.loader.exec_module(m); return m
hb = load('candidate_tracker_heartbeat')
# Record whether the team was actually read (decoding a real encrypted party is tested elsewhere):
live = sys.modules['pn.turnover_tracker_live']
live.tracker_packet = lambda enabled, s1, s2: {'status': 'sampled' if s1 is not None and s1 == s2 else 'unavailable'}

ok = total = 0
def check(name, cond, detail=''):
    global ok, total
    total += 1; ok += bool(cond)
    print('PASS' if cond else 'FAIL', 'heartbeat', name, '' if cond else detail, flush=True)

AUTH_ADDR, AUTH = 0x40e944, bytes(range(16))
def memory(status, rom_ok=True):
    mem = {}
    def put(addr, data, dom):
        for i, b in enumerate(data): mem[(dom, addr + i)] = b
    for addr, data, dom in (hb.ROM_MODE, hb.ROM_POOL, hb.ROM_CHECKSUM, hb.RUNTIME, hb.HEAP, hb.IDLE):
        put(addr, data, dom)
    if not rom_ok: put(hb.ROM_POOL[0], b'XXXX', 'ROM')
    put(AUTH_ADDR, AUTH, 'ROM')
    off = 0x20   # a valid relocation offset for the ALPHA11 profile
    put(0x03004f58, struct.pack('<III', 0x0202554c + off, 0x0202459c + off, 0x020293b8 + off), hb.BUS)
    put(0x030052f0, status, hb.BUS)
    put(0x0202403d, b'\x02', hb.BUS)                       # party count
    for i in range(600): mem[(hb.BUS, 0x02024298 + i)] = (i * 7) & 0xff
    return mem

class Emu:
    def __init__(self, mem, flip=None): self.mem, self.flip, self.reads = mem, flip, 0
    async def guarded_read(self, ctx, req, guards):
        for addr, data, dom in guards:
            if bytes(self.mem.get((dom, addr + i), 0) for i in range(len(data))) != data: return None
        self.reads += 1
        out = [bytes(self.mem.get((dom, addr + i), 0) for i in range(n)) for addr, n, dom in req]
        if self.flip and self.reads == self.flip[0]:           # the status changes after this read
            for i, b in enumerate(self.flip[1]): self.mem[(hb.BUS, 0x030052f0 + i)] = b
        return out

class Socket: closed = False
class Server: socket = Socket()
class Ctx:
    def __init__(self):
        self.slot_data = {'nuzlocke_team_turnover': 1, 'nuzlocke_turnover_tracker_abi': 1}
        self.server_seed_name, self.team, self.slot = 'S123', 0, 1
        self.auth = base64.b64encode(AUTH).decode(); self.server = Server(); self.bizhawk_ctx = object(); self.sent = []
    async def send_msgs(self, msgs): self.sent += msgs
class Client: game_version = 'leafgreen_rev1'

def run(status, rom_ok=True, flip=None):
    ctx, emu = Ctx(), Emu(memory(status, rom_ok), flip)
    asyncio.run(hb.publish(Client(), ctx, {}, emu, AUTH_ADDR))
    return ctx.sent

loaded, new_game = run(b'\x01\x00'), run(b'\x00\x00')
sampled = lambda sent: len(sent) == 1 and sent[0]['data']['type'] == 'NuzlockeTurnoverV1' and sent[0]['data']['packet']['status'] == 'sampled'
check('save continued (status 1): team read and sent', sampled(loaded), loaded)
check('new game (status 0): team read and sent (C260)', sampled(new_game), new_game)
for st in (b'\x02\x00', b'\xff\x00', b'\x04\x00'):
    check(f'other status {st.hex()}: team not read', not any(sampled([m]) for m in run(st)))
check('wrong ROM: team not read', not any(sampled([m]) for m in run(b'\x00\x00', rom_ok=False)))
changed = run(b'\x00\x00', flip=(2, b'\x01\x00'))   # after the status and pointer reads, before the team
check('status changed during the sample: no team in the packet', not changed or not sampled(changed), changed)
print(f'TOTAL {ok}/{total}')
sys.exit(0 if ok == total else 1)
