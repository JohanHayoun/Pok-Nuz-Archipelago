"""Read-only ABI v1 heartbeat. The server and ROM auth must match the AP session."""
import base64
import binascii
import struct
import time
from .turnover_tracker_live import packet, bounce, BUS
from .turnover_save_profile import ALPHA11

ABI = 1
PERIOD = 1.0
ROM_MODE = (0xf17e00, struct.pack('<IIII', 1, 1, 2, 0x0201be00), 'ROM')
ROM_POOL = (0x102e000, b'NZP2M\x004\x00', 'ROM')
ROM_CHECKSUM = (0x1b8, struct.pack('<I', 1314521089), 'ROM')
RUNTIME = (0x0201be80, b'UTZN', BUS)
HEAP = (0x03000a38, struct.pack('<II', 0x02000000, 0x1be00), BUS)
IDLE = (0x0201be00, bytes(4), BUS)
# Verified native save-loaded state, independent of overworld/menu state.
LOADED = (0x030052f0, b'\x01\x00', BUS)
# C260: a new game that was never continued from a save keeps this status at 0 (no save loaded at boot),
# even after saving, so the team panel stayed on "Waiting for game data" until the player saved, quit
# and continued. Both states are accepted; the value read is then a guard of the sample, so it cannot
# change mid-read. Other statuses (corrupt save, no flash...) are still refused.
SAVE_STATUS = (LOADED[0], 2, BUS)
ACCEPTED_STATUS = (b'\x01\x00', b'\x00\x00')

async def publish(client, ctx, guards, bizhawk, auth_address, *, clock=time.monotonic):
    """Only called by the official watcher, after it established ROM identity.
    No save, mailbox, item, or server persistent-data writes. A failed link
    expires in the tracker rather than reusing a stale sample.
    """
    options = ctx.slot_data
    if (client.game_version != 'leafgreen_rev1' or not isinstance(options, dict)
            or options.get('nuzlocke_team_turnover') != 1
            or options.get('nuzlocke_turnover_tracker_abi') != ABI):
        return
    identity = (ctx.server_seed_name, ctx.team, ctx.slot, ctx.auth)
    seed, team, slot, auth = identity
    if (not isinstance(seed, str) or not seed or type(team) is not int or team < 0
            or type(slot) is not int or slot < 1 or not isinstance(auth, str)):
        return
    try:
        raw = base64.b64decode(auth, validate=True)
    except (ValueError, binascii.Error):
        return
    if len(raw) != 16:
        return
    if ctx.server is None or ctx.server.socket.closed:
        return
    server, socket, emulator = ctx.server, ctx.server.socket, ctx.bizhawk_ctx
    def same_session():
        return (ctx.server is server and server.socket is socket and not socket.closed
                and ctx.bizhawk_ctx is emulator and ctx.slot_data is options
                and (ctx.server_seed_name, ctx.team, ctx.slot, ctx.auth) == identity)
    t = clock()
    prev = getattr(client, '_nuz_tracker_last', None)
    if prev is not None and prev[0] == identity and 0 <= t - prev[1] < PERIOD:
        return
    client._nuz_tracker_last = (identity, t)
    async def guarded(req, required):
        if not same_session():
            return None
        data = await bizhawk.guarded_read(emulator, req, required)
        return data if same_session() else None
    async def unguarded(*args):
        raise AssertionError('unguarded tracker read')
    rom_and_runtime = [ROM_MODE, ROM_POOL, ROM_CHECKSUM, (auth_address, raw, 'ROM'), RUNTIME, HEAP]
    status = await guarded([SAVE_STATUS], rom_and_runtime)
    if not status or status[0] not in ACCEPTED_STATUS:
        return
    result = await packet(unguarded, guarded, enabled=1, ready=True,
                          identity_guards=rom_and_runtime + [(LOADED[0], status[0], BUS)],
                          idle_guard=IDLE, profile=ALPHA11)
    if not same_session():
        return
    await ctx.send_msgs([bounce(team, slot, seed, result)])
