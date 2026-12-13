"""Experimental bridge: a persisted record is not an authorization. The only
accepted capability is the currently held, verified connector frame witness.
No network calls, no native clear, no automatic recovery after a new frame.
"""
from .bound_intents import IntentError, canonical, digest, checked_identity

class BoundIntent:
    def __init__(self,journal,witness):
        self.journal=journal;self.witness=witness
    @staticmethod
    def profile_id(w):
        # Distinguish the primary path, complete ROM and AP/native identity.
        # This is a namespace discriminator, not a secret or an owner lease.
        return digest(canonical([w.identity,w.record['rom_path'],w.record['save_path'],w.record['rom_sha'],w.record['mode']]))[:32]
    def identity_matches(self):
        return self.journal.profile_id==self.profile_id(self.witness) and self.journal.identity==checked_identity(self.witness.identity)
    async def prepare(self,event):
        if not self.identity_matches() or not await self.witness.check():raise IntentError('live witness/profile refused')
        token=self.journal.prepare(event,self.witness.record)
        # A concurrent expiry leaves the prepared record intact. Return no
        # capability for a send until the exact binding is revalidated.
        if not await self.matches(token):raise IntentError('witness expired after preparation; retain record')
        return token
    async def matches(self,token):
        if not self.identity_matches():return False
        a=self.journal.inspect()['active']
        if a is None or a['token']!=token or a['witness']!=self.witness.record:return False
        if not await self.witness.check():return False
        # Do not let an external journal state change during the await be
        # confused with the record checked before it.
        return self.journal.inspect()['active']==a
