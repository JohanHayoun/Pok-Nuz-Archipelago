"""Experimental DeathLink transport adapter, not installed in client.
Caller owns session and must persist send_started before calling. Direct send
on captured socket avoids CommonContext's silent closed-socket no-op and
retargeting a replacement endpoint. A return is strictly local, never ACK.
"""
import json
from .deathlink_intents import checked_event

class TransportRefused(RuntimeError): pass
class TransportUncertain(RuntimeError): pass

class PinnedTransport:
    def __init__(self, session, same, encode=None):
        self.session=session;self.same=same;self.bound=session()
        if self.bound is None:raise TransportRefused('no session')
        self.socket=self.bound[1]
        self.encode=encode or (lambda x:json.dumps(x,ensure_ascii=True,separators=(',',':'),allow_nan=False))
        if not self.ready():raise TransportRefused('invalid session')
    def ready(self):
        try:
            now=self.session()
            return now is not None and now[1] is self.socket and self.same(self.bound,now) and self.socket.open and not self.socket.closed
        except (AttributeError,TypeError,IndexError):return False
    async def send(self,event):
        checked_event(event)
        wire=self.encode([{'cmd':'Bounce','tags':['DeathLink'],'data':event}])
        # No await or mutable endpoint lookup between this check and send.
        if not self.ready():raise TransportRefused('session closed or changed before send')
        try:await self.socket.send(wire)
        except Exception as exc:raise TransportUncertain('send raised, delivery unknown') from exc
        if not self.ready():raise TransportUncertain('session changed after send, delivery unknown')
        # This is deliberately not a receipt or a promise of remote delivery.
        return 'local_return_only'
