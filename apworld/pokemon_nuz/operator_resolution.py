"""Experimental explicit resolution, never an automatic historical replay.
A request identifies the old token/head, and explicitly describes the CURRENT
flag at application. The operator must stop gameplay while applying it. A new
frame is not proof of the identity of an earlier death.
"""
from pathlib import Path
import json,os,stat
from .bound_intents import IntentError,canonical,hexstr
from .bind_intention import BoundIntent
from .dispatch_bound import Dispatcher,clear_bound,step
from .native_binding import RECV,BUS
ACTIONS={'close-history-if-clear':0,'send-current':1,'discard-current':1}
ACK='I understand that sending may duplicate a death and discarding may lose a death; this applies to the current flag, not proof of the historical event.'
SUFFIX='.nuz-deathlink-v3.resolve.json'

def request_path(save):
    p=Path(save);return p.with_name(p.name+SUFFIX)

def validate(r):
    if (type(r) is not dict or set(r)!={'version','profile','token','head','action','ack','nonce'} or type(r['version']) is not int or r['version']!=1 or not hexstr(r['profile'],32) or not hexstr(r['token'],32) or not hexstr(r['head'],64) or not hexstr(r['nonce'],32) or type(r['action']) is not str or r['action'] not in ACTIONS or r['ack']!=ACK):raise IntentError('invalid explicit resolution request')
    return r

def read_request(save):
    p=request_path(save)
    if not os.path.lexists(p):return None
    if p.resolve(strict=True)!=p:raise IntentError('unsafe resolution request path')
    a=p.stat(follow_symlinks=False)
    if not stat.S_ISREG(a.st_mode) or a.st_nlink!=1 or getattr(a,'st_file_attributes',0)&0x400 or a.st_size>4096:raise IntentError('unsafe resolution request file')
    fd=os.open(p,os.O_RDONLY|getattr(os,'O_NOFOLLOW',0)|getattr(os,'O_BINARY',0))
    with os.fdopen(fd,'rb') as f:
        a=os.fstat(f.fileno());raw=f.read(4097);b=os.fstat(f.fileno())
    c=p.stat(follow_symlinks=False)
    def fingerprint(x):return (x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns,x.st_ctime_ns)
    if not stat.S_ISREG(a.st_mode) or a.st_nlink!=1 or getattr(a,'st_file_attributes',0)&0x400 or len(raw)>4096 or len(raw)!=a.st_size or fingerprint(a)!=fingerprint(b) or fingerprint(a)!=fingerprint(c):raise IntentError('unstable resolution request')
    r=validate(json.loads(raw))
    if raw!=canonical(r)+b'\n':raise IntentError('noncanonical resolution request')
    return r

def claim_request(save,r,w):
    p=request_path(save);receipt=p.with_name(p.name+'.attempt.'+r['nonce'])
    payload=canonical({'request':r,'observed_witness':w.record,'observed_flags':[v.hex() for a,v,d in w.guards if a==RECV and d==BUS]})+b'\n'
    try:fd=os.open(receipt,os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,'O_NOFOLLOW',0)|getattr(os,'O_BINARY',0),0o600)
    except FileExistsError:return False
    with os.fdopen(fd,'wb') as f:f.write(payload);f.flush();os.fsync(f.fileno())
    if os.name=='posix':
        fd=os.open(receipt.parent,os.O_RDONLY|getattr(os,'O_DIRECTORY',0))
        try:os.fsync(fd)
        finally:os.close(fd)
    return True

async def apply(db,w,client,ctx,request,event):
    r=validate(request);a=db.inspect();active=a['active'];bound=BoundIntent(db,w)
    if active is None or r['profile']!=db.profile_id or r['token']!=active['token'] or r['head']!=a['head']:return 'stale_resolution_request'
    expected=bytes((0,ACTIONS[r['action']]))
    if not bound.identity_matches() or not await w.check() or client.previous_death_link!=ctx.last_death_link:return 'resolution_witness_refused'
    # Recheck the exact request after the await. It is an operator artifact,
    # not a durable capability; no action follows if it has been replaced.
    if read_request(w.record['save_path'])!=r:return 'resolution_request_changed'
    if not claim_request(w.record['save_path'],r,w):return 'resolution_already_attempted'
    if [(x,y,z) for x,y,z in w.guards if x==RECV and z==BUS]!=[(RECV,expected,BUS)]:return 'resolution_flag_mismatch'
    if not await w.check() or client.previous_death_link!=ctx.last_death_link or read_request(w.record['save_path'])!=r:return 'resolution_witness_refused'
    ok,token=db.resolve_current(r['token'],r['head'],r['action'],event,w.record)
    if not ok:return 'stale_resolution_request'
    if token is None:return 'history_closed_no_flag'
    if r['action']=='send-current':return await Dispatcher(db,w,client,ctx).run(event,prepared_token=token)
    if client.previous_death_link!=ctx.last_death_link or not await bound.matches(token):return 'manual_resolution_required'
    if client.previous_death_link!=ctx.last_death_link:return 'manual_resolution_required'
    step(db,token,'abandon_authorized','clear_started')
    if not await clear_bound(w):return 'manual_resolution_required'
    step(db,token,'clear_started','native_cleared')
    return 'current_flag_discarded'
