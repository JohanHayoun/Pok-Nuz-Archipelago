"""C235 candidate: launcher-side SaveRAM publication. Local, single owner only.
No automatic recovery, no arbitrary path write, no dependency on NLua/.NET writer.
"""
import os,struct,tempfile
from pathlib import Path
N=131088
SIZES=(0xf40,)+(0xf80,)*12+(0x7d0,)
BLANK=b'\xff'*N

def selected(data):
    if len(data)!=N or data[-16:]!=b'\xff'*16:return None
    valid=[]
    for slot in (0,1):
        ids=set();g=None;trainer=None
        for k in range(14):
            at=(slot*14+k)*4096
            ident,checksum,signature,v=struct.unpack_from('<HHII',data,at+0xff4)
            if ident>=14 or ident in ids or signature!=0x08012025 or v%2!=slot or (g is not None and g!=v):break
            total=sum(x[0] for x in struct.iter_unpack('<I',data[at:at+SIZES[ident]]))&0xffffffff
            if ((total>>16)+total)&0xffff!=checksum:break
            ids.add(ident);g=v
            if ident==0:trainer=data[at:at+9]+data[at+10:at+14]  # name+gender+trainer ID; byte 9 is a game warp flag, not identity
        if len(ids)==14:valid.append((g,slot,trainer))
    if len(valid)==1:return valid[0]
    if len(valid)==2:
        a,b=valid
        if (a[0]-b[0])&0xffffffff==1:return a
        if (b[0]-a[0])&0xffffffff==1:return b
    return None

def adjacent(old,new):
    a,b=selected(old or BLANK),selected(new)
    if b is None:return False
    if a is None:return (old is None or old==BLANK) and b[0]==1
    p=a[1]*14*4096
    return (b[0]-a[0])&0xffffffff==1 and a[2]==b[2] and old[p:p+14*4096]==new[p:p+14*4096]

def check_path(p):
    if not p.is_absolute() or p.resolve()!=p:raise ValueError('noncanonical path')
    for q in (p,*p.parents):
        if q.is_symlink():raise ValueError('symlink path')
    if p.exists() and (not p.is_file() or p.stat().st_nlink!=1):raise ValueError('unsafe file')

def read(p):
    check_path(p)
    if not p.exists():return None
    if p.stat().st_size!=N:raise ValueError('unexpected SaveRAM length')
    return p.read_bytes()

def stage(p,b):
    fd,n=tempfile.mkstemp(prefix=p.name+'.nuz-',suffix='.tmp',dir=p.parent)
    tmp=Path(n)
    try:
        with os.fdopen(fd,'wb') as f:f.write(b);f.flush();os.fsync(f.fileno())
        if tmp.read_bytes()!=b:raise ValueError('staged bytes differ')
        return tmp
    except BaseException:
        tmp.unlink(missing_ok=True);raise

def publish(p,old,new):
    backup=p.with_name(p.name+'.bak');check_path(p);check_path(backup)
    if read(p)!=old:raise ValueError('primary changed')
    temp=stage(p,new);bt=None
    try:
        if old is not None:
            bt=stage(backup,old)
            if read(p)!=old:raise ValueError('primary changed before backup')
            os.replace(bt,backup);bt=None
            if read(backup)!=old:raise ValueError('backup verification')
        if read(p)!=old:raise ValueError('primary changed before publish')
        os.replace(temp,p)
        if read(p)!=new:raise ValueError('publication verification')
    finally:
        temp.unlink(missing_ok=True)
        if bt:bt.unlink(missing_ok=True)

def commit(save,p,old,new):
    p=Path(p);check_path(p)
    if p.parent!=save or not p.name.endswith(('.SaveRAM','.SaveRAM.nuz-committed')) or '.AutoSaveRAM' in p.name:raise ValueError('outside dedicated SaveRAM')
    primary=p if p.name.endswith('.SaveRAM') else p.with_name(p.name.removesuffix('.nuz-committed'))
    mirror=primary.with_name(primary.name+'.nuz-committed')
    primaries=list(save.glob('*.SaveRAM'));mirrors=list(save.glob('*.SaveRAM.nuz-committed'))
    if any(q!=primary for q in primaries) or any(q!=mirror for q in mirrors):raise ValueError('ambiguous profile')
    if p==primary:
        prev=read(mirror)
        if prev is None:
            if old not in (None,BLANK):raise ValueError('missing checkpoint')
        elif prev!=old:raise ValueError('checkpoint differs from primary')
        if not adjacent(old,new):raise ValueError('native generation not adjacent')
    else:
        if read(primary)!=new or selected(new) is None:raise ValueError('mirror requires exact valid primary')
        if old is not None and not adjacent(old,new):raise ValueError('mirror not adjacent')
    publish(p,old,new)

def service(spool,save):
    req=spool/'request.bin';resp=spool/'response.txt'
    if not req.exists():return
    try:
        if resp.exists():raise ValueError('unconsumed response')
        if req.is_symlink() or req.stat().st_size>2*N+4096:raise ValueError('invalid request')
        path,length,payload=req.read_bytes().split(b'\n',2);length=int(length)
        if length not in (0,N) or len(payload)!=length+N:raise ValueError('invalid payload')
        commit(save,os.fsdecode(path),payload[:length] if length else None,payload[length:])
        result='OK';print('NUZ WORKER COMMIT',os.fsdecode(path),selected(payload[length:])[0],flush=True)
    except (OSError,ValueError,TypeError) as e:
        result='REFUSED: '+str(e);print('NUZ WORKER',result,flush=True)
    req.unlink(missing_ok=True)
    t=spool/'response.new'
    with t.open('x',encoding='utf-8') as f:f.write(result)
    os.replace(t,resp)
