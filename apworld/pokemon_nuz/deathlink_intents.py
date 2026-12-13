"""Experimental append-only DeathLink intention journal. No game/network calls.

This is a storage primitive, not an arbitration policy. A local websocket
return and a native clear do NOT prove remote delivery. Do not attach this
prototype to a production client before agreeing the recovery contract and
binding it to the real owner/SaveRAM/session. A prepared intent is safe to
classify as not attempted ONLY when the caller persists send_started before *every*
network attempt. Version 2 explicit decisions are durable; no automatic replay of ambiguous states.
"""
from contextlib import contextmanager
import hashlib, json, os, sqlite3, uuid
from pathlib import Path

class IntentError(RuntimeError): pass

STAGES = ('prepared','send_started','send_returned','clear_started','native_cleared','retry_authorized','abandon_authorized')
NORMAL = {'prepared':'send_started','send_started':'send_returned','send_returned':'clear_started','clear_started':'native_cleared','retry_authorized':'send_started','abandon_authorized':'clear_started'}
AMBIGUOUS = frozenset(('send_started','send_returned','clear_started','retry_authorized','abandon_authorized'))
DECISIONS = {'retry':'retry_authorized','abandon':'abandon_authorized'}
def allowed(previous, stage):
    return NORMAL.get(previous)==stage or previous in AMBIGUOUS and stage in DECISIONS.values()
HEX = frozenset('0123456789abcdef')

def hexstr(x,n): return isinstance(x,str) and len(x)==n and set(x)<=HEX

def canonical(x):
    return json.dumps(x,sort_keys=True,ensure_ascii=True,separators=(',',':'),allow_nan=False).encode('ascii')

def digest(b): return hashlib.sha256(b).hexdigest()

def checked_identity(identity):
    if (type(identity) is not dict or set(identity)!= {'team','slot','seed','auth','trainer'} or
        type(identity['team']) is not int or identity['team']<0 or
        type(identity['slot']) is not int or identity['slot']<=0 or
        not isinstance(identity['seed'],str) or not identity['seed'] or
        not hexstr(identity['auth'],32) or not hexstr(identity['trainer'],64)):
        raise IntentError('invalid bound identity')
    return canonical(identity)

def checked_event(event):
    # Timestamp stored as the exact JSON numeric representation produced by caller.
    if (type(event) is not dict or set(event)!= {'time','source','cause'} or
        type(event['time']) not in (int,float) or not 0<event['time']<1e12 or
        not isinstance(event['source'],str) or not event['source'] or
        not isinstance(event['cause'],str)):
        raise IntentError('invalid event')
    return canonical(event)

class Intents:
    def __init__(self,path,profile_id,identity):
        if not hexstr(profile_id,32):raise IntentError('invalid profile id')
        self.path=Path(path).absolute(); self.profile_id=profile_id; self.identity=checked_identity(identity)

    @classmethod
    def provision(cls,path,profile_id,identity):
        obj=cls(path,profile_id,identity)
        fd=os.open(obj.path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(fd)
        with obj.db() as c:
            c.execute('BEGIN IMMEDIATE')
            c.execute('CREATE TABLE binding(version INTEGER, profile TEXT, identity BLOB, digest TEXT)')
            c.execute('INSERT INTO binding VALUES(2,?,?,?)',(obj.profile_id,obj.identity,digest(obj.identity)))
            c.execute('CREATE TABLE events(seq INTEGER PRIMARY KEY, token TEXT NOT NULL, stage TEXT NOT NULL, payload BLOB NOT NULL, prev TEXT NOT NULL, digest TEXT NOT NULL)')
            c.commit()
        return obj

    @contextmanager
    def db(self):
        c=None
        try:
            c=sqlite3.connect(self.path.as_uri()+'?mode=rw',uri=True,timeout=2)
            c.execute('PRAGMA synchronous=FULL')
            if c.execute('PRAGMA journal_mode').fetchone()!=('delete',):raise IntentError('unsupported journal mode')
            yield c
        except (sqlite3.Error,OSError) as exc:raise IntentError('journal unavailable') from exc
        finally:
            if c is not None:c.close()

    def _checked(self,c):
        if c.execute('SELECT version,profile,identity,digest FROM binding').fetchall()!=[(2,self.profile_id,self.identity,digest(self.identity))]:
            raise IntentError('binding mismatch')
        rows=c.execute('SELECT seq,token,stage,payload,prev,digest FROM events ORDER BY seq').fetchall()
        head='0'*64;current=None;seen=set()
        for i,(seq,token,stage,blob,prev,h) in enumerate(rows,1):
            if seq!=i or not hexstr(token,32) or stage not in STAGES or prev!=head or not isinstance(blob,bytes):raise IntentError('invalid history')
            try:
                event=json.loads(blob); valid=checked_event(event)==blob
            except (ValueError,TypeError,IntentError) as exc:raise IntentError('invalid stored event') from exc
            if not valid or h!=digest(canonical([seq,token,stage,blob.hex(),prev,self.profile_id,self.identity.hex()])):raise IntentError('history checksum mismatch')
            if stage=='prepared':
                if current is not None or token in seen:raise IntentError('overlapping or repeated intention')
                seen.add(token)
            elif current is None or current[0]!=token or not allowed(current[1],stage) or current[2]!=blob:raise IntentError('illegal historical transition')
            current=None if stage=='native_cleared' else (token,stage,blob)
            head=h
        return rows,current,head

    def _append(self,c,rows,head,token,stage,blob):
        seq=len(rows)+1; h=digest(canonical([seq,token,stage,blob.hex(),head,self.profile_id,self.identity.hex()]))
        c.execute('INSERT INTO events VALUES(?,?,?,?,?,?)',(seq,token,stage,blob,head,h))

    def prepare(self,event):
        blob=checked_event(event);token=uuid.uuid4().hex
        with self.db() as c:
            c.execute('BEGIN IMMEDIATE');rows,current,head=self._checked(c)
            if current is not None:raise IntentError('unresolved intention')
            self._append(c,rows,head,token,'prepared',blob);c.commit()
        return token

    def advance(self,token,expected,next_stage,expected_head):
        if NORMAL.get(expected)!=next_stage or next_stage is None:raise IntentError('invalid transition')
        with self.db() as c:
            c.execute('BEGIN IMMEDIATE');rows,current,head=self._checked(c)
            if current is None or current[:2]!=(token,expected) or head!=expected_head:return False
            self._append(c,rows,head,token,next_stage,current[2]);c.commit();return True

    def authorize(self,token,expected_head,decision):
        if decision not in DECISIONS:raise IntentError('unknown explicit decision')
        with self.db() as c:
            c.execute('BEGIN IMMEDIATE');rows,current,head=self._checked(c)
            if current is None or current[0]!=token or current[1] not in AMBIGUOUS or head!=expected_head:return False
            self._append(c,rows,head,token,DECISIONS[decision],current[2]);c.commit();return True

    def inspect(self):
        with self.db() as c:
            c.execute('BEGIN');rows,current,head=self._checked(c)
        stage=current[1] if current else None
        scope={'prepared':'not_attempted_if_caller_contract_holds','send_started':'network_outcome_unknown','send_returned':'local_return_only','clear_started':'native_clear_outcome_unknown','retry_authorized':'explicit_retry_not_yet_attempted','abandon_authorized':'explicit_abandon_not_yet_attempted',None:'no_active_intention'}[stage]
        return dict(active=None if current is None else dict(token=current[0],stage=stage,event=json.loads(current[2])),
                    classification=scope,remote_delivery_confirmed=False,history=[dict(seq=r[0],token=r[1],stage=r[2],event=json.loads(r[3]),digest=r[5]) for r in rows],head=head)
