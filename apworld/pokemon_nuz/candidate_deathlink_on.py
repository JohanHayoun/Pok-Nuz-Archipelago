"""ON counterpart to OFF's guarded DeathLink path. No durable remote ACK.
Session-local latch avoids resending after a definitely refused native clear.
No claim of exactly-once delivery across loss of websocket/connector/process.
"""
import time,logging
from .candidate_receipt_gate import session,stream_of
from .candidate_strict_transport import strict_request
from .candidate_tracker_heartbeat import ROM_CHECKSUM,ROM_MODE,ROM_POOL,RUNTIME,HEAP
BUS='System Bus'

def same_identity(a,b):
    return (a is not None and b is not None and
            all(a[i] is b[i] for i in range(4)) and a[4:9]==b[4:9] and a[10]==b[10])

async def handle(client,ctx,bh,data,guards,enabled):
    if not enabled:return
    s=session(ctx)
    if s is None or s[8]!=1 or type(s[10]) is not int or s[10]!=1:return
    stream=stream_of(s)
    if stream is None:return
    def stable():return same_identity(s,session(ctx)) and stream_of(s) is stream
    def open_socket():return stable() and s[1].open and not s[1].closed
    if not open_socket():return
    if 'DeathLink' not in ctx.tags:
        # Establish the baseline BEFORE awaiting tag registration; a remote
        # event arriving during registration must remain pending.
        client.previous_death_link=ctx.last_death_link
        client.ignore_next_death_link=False
        await ctx.update_death_link(True)
        if not open_socket():return
    v=client.game_version
    g1,g2=guards['SAVE BLOCK 1'],guards['SAVE BLOCK 2']
    sb2=int.from_bytes(g2[1],'little');key=sb2+0xf2a
    sent=data.ram_addresses['gArchipelagoDeathLinkSent'][v]
    recv=data.ram_addresses['gArchipelagoDeathLinkReceived'][v]
    auth=data.rom_addresses['gArchipelagoInfo'][v]
    base=((auth,s[7],'ROM'),ROM_CHECKSUM,ROM_MODE,ROM_POOL,RUNTIME,HEAP,g1,g2)
    values=await strict_request(bh,s[2],base,[(sent,1,BUS),(key,4,BUS)],write=False)
    if not open_socket() or values is None or values[0] not in (b'\0',b'\1') or values[1]==bytes(4):return
    exact=(*base,(key,values[1],BUS))
    if client.previous_death_link!=ctx.last_death_link:
        old,event=client.previous_death_link,ctx.last_death_link
        # Like OFF: do not replay automatically after ambiguous native write.
        client.previous_death_link=event
        client.ignore_next_death_link=False
        if not await strict_request(bh,s[2],exact,[(recv,b'\1',BUS)],write=True):
            client.previous_death_link=old
            return
    if not open_socket():return
    from Utils import user_path
    from .candidate_durable_deathlink import on
    await on(client,ctx,bh,user_path('nuz-receipt-profile-v1'),open_socket,int.from_bytes(values[0],'little'))
