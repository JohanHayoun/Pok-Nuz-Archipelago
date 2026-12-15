"""C272 regression: with Team Turn-Over on, a Pokemon sent by another player must be
published to the game. Before the fix the receipt journal refused the publisher's
payload (notice flag rule changed in C252 but not in the journal), so delivery stopped
with "journal-unavailable" and every later item was stuck.

  py -3 tests/test_receipt_journal_c272.py <apworld source dir>
Also checks the tracker keeps the level cap shown during battles (second C272 report).
Prints JSON, exit 0 if all pass. Drives candidate_receipt_gate.handle with a fake
BizHawk connection and a throwaway journal profile.
"""
import asyncio, base64, importlib.util, json, struct, sys, tempfile, types
from pathlib import Path
src = Path(sys.argv[1])
pkg = types.ModuleType('pn'); pkg.__path__ = [str(src)]; sys.modules['pn'] = pkg
def load(n):
    spec = importlib.util.spec_from_file_location('pn.' + n, src / (n + '.py'))
    m = importlib.util.module_from_spec(spec); sys.modules['pn.' + n] = m; spec.loader.exec_module(m); return m
ids = load('nuzlocke_ids'); jr = load('turnover_publication_journal'); prof = load('turnover_save_profile')
gate = load('candidate_receipt_gate'); mb = load('turnover_mailbox_publish')
SLOT = 1
NS = types.SimpleNamespace

class Fake:
    """Answers guarded reads like the connector on an overworld frame with saved index idx."""
    def __init__(self, idx):
        self.idx, self.writes = idx, []
    async def guarded_read(self, ctx, req, guards):
        out = []
        for addr, size, dom in req:
            if addr == gate.POINTERS: out.append(struct.pack('<III', prof.SB1, prof.SB2, prof.PC))
            elif addr == prof.SB1 + mb.INDEX_OFFSET: out.append(struct.pack('<H', self.idx))
            elif addr == mb.MAIL: out.append(bytes(6))
            elif dom == 'ROM': out.append(b'\xff' * size)
            else: out.append(bytes(size))
        return out
    async def guarded_write(self, ctx, req, guards):
        self.writes.append(req); return True

def context(items):
    stream = NS(is_closing=lambda: False)
    return NS(server=NS(socket=NS(closed=False)), team=0, slot=SLOT, server_seed_name='S1',
              auth=base64.b64encode(bytes(range(16))).decode(), slot_data={'nuzlocke_team_turnover': 1, 'nuzlocke_turnover_tracker_abi': 1},
              items_received=[NS(item=c, flags=f, player=p) for c, f, p in items],
              bizhawk_ctx=NS(streams=(object(), stream), connection_status=NS(name='CONNECTED')))

def run(items, idx):
    root = Path(tempfile.mkdtemp(prefix='nuz_c272_')) / 'profile'
    client = NS(game_version='leafgreen_rev1')
    guards = {'IN OVERWORLD': gate.OVER, 'SAVE BLOCK 1': (gate.POINTERS, struct.pack('<I', prof.SB1), 'System Bus'),
              'SAVE BLOCK 2': (gate.POINTERS + 4, struct.pack('<I', prof.SB2), 'System Bus')}
    fake = Fake(idx)
    result = asyncio.run(gate.handle(client, context(items), guards, fake, 0x08000000, root))
    return result, fake, jr.PublicationJournal(root / 'publication.sqlite')

results = []
def test(name, fn):
    try: fn(); results.append({'test': name, 'ok': True})
    except Exception as e: results.append({'test': name, 'ok': False, 'error': repr(e)})

POKEMON = ids.ITEM_NAME_TO_ID['Pokémon: Clefairy (Route 4)']
def other_players_pokemon():
    # Secret Key from player 2 (filler-class flags 0), then Clefairy from player 3 (useful, flags 2).
    result, fake, journal = run([(300, 1, 2), (POKEMON, 2, 3)], 1)
    assert result == 'published', result
    mail = dict((a, v) for a, v, _ in fake.writes[0])
    assert mail[mb.MAIL] == struct.pack('<HH', POKEMON, 2) and mail[mb.MAIL + 5] == b'\x01' and mail[mb.MAIL + 4] == b'\x01', mail
    assert journal.load() is None   # reservation cleared after the definite write
def ordinary_items():
    for item in [(300, 1, 2), (5, 0, 2), (5, 0, SLOT), (5, 0, 0), (POKEMON, 2, 0)]:   # player 0 = server /send or start inventory
        result, fake, journal = run([item], 0)
        assert result == 'published', (item, result)
        assert journal.load() is None
def old_rule_record_still_reads():
    # A reservation written by a client before this fix (notice 0 for another player's Pokemon).
    prefix = ((POKEMON, 2, 3),)
    rec = jr.UncertainPublication((0, SLOT, 'S1', bytes(16)), prefix, 0, struct.pack('<HHBB', POKEMON, 1, 1, 0))
    assert jr.decode(jr.encode(rec)) == rec
def cap_kept_in_battle():
    # The client sends the level cap only outside battle: the tracker must not blank it after 5 s.
    for pack in ('tracker_en', 'tracker_fr'):
        lua = (src.parents[1] / pack / 'scripts' / 'nz_cap_panel.lua').read_text(encoding='utf-8')
        handler = [l for l in lua.splitlines() if "'nz cap expiry'" in l]
        assert len(handler) == 1 and 'os.time' not in handler[0] and 'not current()' in handler[0], (pack, handler)
def recovery_uses_new_rule():
    assert jr.recovery_payload(((POKEMON, 2, 3),), 0, SLOT)[5] == 1
for name, fn in [('Pokemon from another player is published (C272)', other_players_pokemon),
                 ('ordinary items still published', ordinary_items),
                 ('older journal records still accepted', old_rule_record_still_reads),
                 ('recovery payload uses the notice rule', recovery_uses_new_rule),
                 ('level cap stays shown during battles (C272)', cap_kept_in_battle)]:
    test(name, fn)
print(json.dumps(results, indent=1))
sys.exit(0 if all(r['ok'] for r in results) else 1)
