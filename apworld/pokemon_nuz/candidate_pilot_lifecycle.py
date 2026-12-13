"""Opt-in attachment to AP 0.6.8's singleton FRLG watcher.
No path discovery, no proof manufactured from configured paths. An external
association provider must explicitly request attachment after ROM validation.
Once selected, never silently fall back to legacy writes in this process.
"""
import asyncio
import logging
import sqlite3
from . import candidate_pilot_activation as activation
from .candidate_waiting import QueueError
from .candidate_receipt_owner import OwnerUnavailable

log = logging.getLogger('Client')

class Lifecycle:
    def __init__(self, client):
        self.client = client
        self.lock = asyncio.Lock()
        self.state = 'unused'
        self.ctx = self.cm = self.monitor = None
        self.reason = None

    def request(self, ctx, rom, save, verified, *, create=False):
        # Called on the watcher event loop, never from another thread.
        if self.lock.locked() or self.state not in ('unused', 'retired'):
            raise QueueError('pilot lifecycle busy')
        if (ctx.client_handler is not self.client or ctx.exit_event.is_set()
                or not ctx.rom_hash or not callable(verified)
                or self.client.game_version != 'leafgreen_rev1'):
            raise QueueError('validated local context required')
        if self.state == 'retired' and (ctx is not self.ctx or ctx.rom_hash != self.rom_hash):
            raise QueueError('different ROM/context requires a fresh client process')
        loop = asyncio.get_running_loop()
        # Only the previous fully retired coordinator may be replaced.
        old = getattr(self.client, '_nuz_shell_coordinator', None)
        if old is not None:
            if self.state != 'retired' or old.lease():
                raise QueueError('unmanaged or active coordinator')
            del self.client._nuz_shell_coordinator
        self.ctx, self.rom_hash, self.verified = ctx, ctx.rom_hash, verified
        self.rom, self.save, self.create = rom, save, create
        self.state, self.reason, self.lost = 'requested', None, False
        self.monitor = loop.create_task(self._monitor(ctx))

    def valid(self):
        if self.state not in ('requested', 'active') or self.lost:
            return False
        ctx = self.ctx
        try:
            ok = (not ctx.exit_event.is_set() and ctx.client_handler is self.client
                  and ctx.rom_hash == self.rom_hash and bool(self.verified()))
        except Exception:
            ok = False
        if not ok:
            self.lost = True
        return ok

    async def _retire(self, reason):
        # Caller holds lock. Mark invalid before releasing the journal lease.
        if self.state in ('unused', 'retired'):
            return
        self.state, self.reason = 'retired', reason
        cm, self.cm = self.cm, None
        task, self.monitor = self.monitor, None
        if task is not None and task is not asyncio.current_task():
            task.cancel()
        if cm is not None:
            await cm.__aexit__(None, None, None)
        log.info('Nuz pilot retired (%s); explicit fresh association required', reason)

    async def retire(self, reason='explicit stop'):
        async with self.lock:
            await self._retire(reason)

    async def _monitor(self, ctx):
        # AP has no handler-detach callback. Observe exit and handler/hash
        # changes even while its watcher is disconnected or running another game.
        while self.state in ('requested', 'active') and self.ctx is ctx:
            if not self.valid():
                await self.retire('local association or handler lost')
                return
            try:
                await asyncio.wait_for(ctx.exit_event.wait(), .125)
            except asyncio.TimeoutError:
                pass

    async def run(self, ctx, bh, auth_addr, body):
        async with self.lock:
            if self.state == 'unused':
                return await body(ctx)
            if self.state == 'retired':
                return
            if ctx is not self.ctx or not self.valid():
                await self._retire('local association or context lost')
                return
            if self.state == 'requested':
                # AP authentication may take several watcher ticks. Do not
                # create/open a journal or invoke legacy handlers in the meantime.
                if activation.observer.session(ctx) is None:
                    return
                cm = activation.activate(self.client, ctx, bh, auth_addr,
                                         self.rom, self.save, self.valid, create=self.create)
                try:
                    await cm.__aenter__()
                except (QueueError, OwnerUnavailable, OSError, sqlite3.Error) as exc:
                    await self._retire('activation refused')
                    log.warning('Nuz pilot activation refused: %s', exc)
                    return
                except BaseException:
                    await self._retire('activation interrupted')
                    raise
                self.cm, self.state = cm, 'active'
            if not self.valid():
                await self._retire('association lost at activation')
                return
            try:
                return await body(ctx)
            except BaseException:
                await self._retire('watcher interrupted')
                raise
            finally:
                if self.state == 'active' and not self.valid():
                    await self._retire('association lost during watcher')


def lifecycle(client):
    obj = getattr(client, '_nuz_lifecycle', None)
    if obj is None:
        obj = client._nuz_lifecycle = Lifecycle(client)
    return obj
