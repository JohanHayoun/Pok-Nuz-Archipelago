"""Scoped frame stabilization for an exclusive, sequential official connector.
Not a filesystem lock or evidence of active SaveRAM ownership. No nested use.
On ambiguous control response or cancellation during acquisition, close only
this connection: the official Lua connector releases its lock on timeout.
"""
from contextlib import asynccontextmanager
from .candidate_waiting import QueueError

@asynccontextmanager
async def stable_frame(bh,conn,valid):
    stream=conn.streams
    if stream is None or not valid():raise QueueError('frame lock unavailable')
    def drop():
        if conn.streams is stream:bh.disconnect(conn)
    try:
        # The checked transport validates the lease on both sides of LOCK.
        result=await bh.send_requests(conn,[{'type':'LOCK'}])
        if result!=[{'type':'LOCKED'}] or conn.streams is not stream or not valid():
            raise QueueError('ambiguous frame lock')
    except BaseException:
        drop();raise
    try:
        yield
    finally:
        if conn.streams is not stream:
            # Never unlock a replacement connection.
            raise QueueError('frame connection changed')
        try:
            # Cleanup must not be gated by a lost lease. The official unlock
            # is delegated to the underlying transport, and writes no RAM.
            await bh.unlock(conn)
            if conn.streams is not stream:raise QueueError('frame connection changed during unlock')
        except BaseException:
            drop();raise
