"""Experimental same-frame outbound dispatcher (not installed in client).
The caller holds the real cooperative profile lease and has already arbitrated
incoming DeathLink. No recovery of a previously persisted intent in another
scope, even if its flag looks identical. A websocket return is not remote ACK.
"""
import time
from .bound_intents import IntentError
from .bind_intention import BoundIntent
from .pinned_transport import PinnedTransport
from .native_binding import SENT, RECV, BUS, stable_file, read_bound_save, bizsave
from .candidate_receipt_gate import session, same
from .candidate_strict_transport import strict_request


def step(db,token,expected,target):
    s=db.inspect(); a=s['active']
    if a is None or a['token']!=token or a['stage']!=expected or not db.advance(token,expected,target,s['head']):
        raise IntentError('journal changed; no further action')


def disk_matches(w):
    t=w.transport
    return (t.active and t.live() and stable_file(t.identity.rom,len(w.rom))==w.rom
            and read_bound_save(t.identity.save,bizsave.MODE,w.profile)==w.save and t.live())


async def clear_bound(w):
    """Guarded write + independent readback; response loss stays ambiguous."""
    t=w.transport
    if not await w.check():return False
    if not await strict_request(t,t.s[2],w.guards,[(SENT,b'\0',BUS)],write=True):return False
    # Replace exactly the two-byte native DeathLink guard for readback. All
    # other original guards (including trainer, generation, key) still apply.
    candidates=[g for g in w.guards if g[0]==RECV and g[2]==BUS]
    if candidates!=[(RECV,b'\0\1',BUS)]:raise IntentError('unexpected flag guard')
    after=tuple((RECV,b'\0\0',BUS) if g==candidates[0] else g for g in w.guards)
    if not disk_matches(w):return False
    return (await strict_request(t,t.s[2],after,[(RECV,2,BUS)],write=False)==[b'\0\0'] and disk_matches(w))


class Dispatcher:
    def __init__(self,journal,witness,client,ctx):
        self.db=journal;self.w=witness;self.client=client;self.ctx=ctx
        self.bound=BoundIntent(journal,witness)

    def no_incoming(self):
        return self.client.previous_death_link==self.ctx.last_death_link

    async def run(self,event,prepared_token=None):
        # Never resume a durable record automatically, even a prepared one:
        # this invocation cannot assume a new frame represents the same death.
        if prepared_token is None and self.db.inspect()['active'] is not None:return 'manual_resolution_required'
        if not self.no_incoming():return 'incoming_pending'
        t=self.w.transport
        net=PinnedTransport(lambda:session(self.ctx),same)
        if not same(t.s,net.bound):return 'session_refused'
        token=await self.bound.prepare(event) if prepared_token is None else prepared_token
        if prepared_token is not None:
            a=self.db.inspect()['active']
            if a is None or a['stage']!='prepared' or a['event']!=event or not await self.bound.matches(token):return 'manual_resolution_required'
        if not self.no_incoming():return 'manual_resolution_required'
        # Persist before the possible network effect. Any later failure is
        # deliberately quarantined; no duplicate send based on local return.
        step(self.db,token,'prepared','send_started')
        start=time.monotonic()
        if not await self.bound.matches(token) or time.monotonic()-start>.75 or not self.no_incoming() or not net.ready():
            return 'manual_resolution_required'
        # Match existing client echo handling, without overwriting a remote
        # event that arrived during the awaited native preflight.
        self.ctx.last_death_link=event['time'];self.client.previous_death_link=event['time'];self.client.ignore_next_death_link=False
        await net.send(event)
        step(self.db,token,'send_started','send_returned')
        if not self.no_incoming() or not await self.bound.matches(token):return 'manual_resolution_required'
        if not self.no_incoming():return 'manual_resolution_required'
        step(self.db,token,'send_returned','clear_started')
        if not await clear_bound(self.w):return 'manual_resolution_required'
        step(self.db,token,'clear_started','native_cleared')
        return 'local_complete'
