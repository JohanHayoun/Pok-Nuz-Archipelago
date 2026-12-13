"""C241 tests using exact native fixtures extracted from C240; no emulator involved."""
import hashlib,json,os,subprocess,sys,tempfile
from pathlib import Path
ROOT=Path(sys.argv[1]).resolve(); FIX=Path(sys.argv[2]).resolve()
sys.path.insert(0,str(ROOT));import launch_nuz as l,save_worker as w,nuz
A=(FIX/'gen1.SaveRAM.fixture').read_bytes();B=(FIX/'primary.SaveRAM').read_bytes();T=(FIX/'turn_gen2.SaveRAM.fixture').read_bytes();U=(FIX/'turn_gen3.SaveRAM.fixture').read_bytes()
assert [l.generation(x) for x in (A,B,T,U)]==[1,2,2,3]
assert w.adjacent(None,A) and w.adjacent(A,B) and w.adjacent(T,U)
results=[]
def fingerprint(d):return {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in d.iterdir() if p.is_file() and not p.is_symlink()}
def evaluate(d):
 try:return l.preflight(d)
 except (ValueError,OSError) as e:return 'REFUSED: '+str(e)
def check(name,files,want,lock=False):
 with tempfile.TemporaryDirectory(prefix='nuz C241 ') as root:
  profile=Path(root);d=profile/'SaveRAM';d.mkdir()
  for n,b in files.items():(d/n).write_bytes(b)
  if lock:(profile/'session.lock').write_text('12345')
  before=fingerprint(d);r=evaluate(d);assert r.startswith(want),(name,r,want)
  a=nuz.audit(profile);assert a['file_preflight_and_lock_ok']==(not r.startswith('REFUSED') and not lock);assert fingerprint(d)==before
  results.append(dict(test=name,preflight=r,audit_read_only=True,lock=lock))
p='Nuz é.SaveRAM';m=p+'.nuz-committed';b=p+'.bak';mb=m+'.bak';s=p+'.nuz-test.tmp'
for name,files,want in [
 ('fresh',{},'new'),('blank',{p:w.BLANK},'blank'),('blank with blank backup',{p:w.BLANK,b:w.BLANK},'blank'),
 ('first complete',{p:A,m:A},'1'),('normal next',{p:B,m:B,b:A,mb:A},'2'),('turn next',{p:U,m:U,b:T,mb:T},'3'),
 ('first interrupted',{p:A},'REFUSED'),('mirror lost',{p:B,b:A},'REFUSED'),('primary lost',{m:B,b:A},'REFUSED'),('only backup',{b:A},'REFUSED'),('only checkpoint backup',{mb:A},'REFUSED'),('only blank backup',{b:w.BLANK},'REFUSED'),('only staged',{s:A[:32768]},'REFUSED'),('staged with good pair',{p:A,m:A,s:B},'REFUSED'),('between publications',{p:B,m:A,b:A},'REFUSED'),('mirror ahead',{p:A,m:B},'REFUSED'),('blank over old backup',{p:w.BLANK,b:A},'REFUSED'),('blank over old checkpoint',{p:w.BLANK,m:A},'REFUSED'),('blank over checkpoint backup',{p:w.BLANK,mb:A},'REFUSED'),('truncated primary',{p:A[:-1],m:A},'REFUSED'),('wrong mirror filename',{p:A,'Other.SaveRAM.nuz-committed':A},'REFUSED'),('wrong backup filename',{p:A,m:A,'Other.SaveRAM.bak':A},'REFUSED'),('two primaries',{p:A,m:A,'Other.SaveRAM':A},'REFUSED'),('two mirrors',{p:A,m:A,'Other.SaveRAM.nuz-committed':A},'REFUSED')]:check(name,files,want)
check('locked profile',{p:A,m:A},'1',True)
# Real subprocess termination immediately before/after atomic replacement, using actual worker commit.
child=r'''
import os,sys
from pathlib import Path
sys.path.insert(0,sys.argv[1]);import save_worker as w
p=Path(sys.argv[2]);old=Path(sys.argv[3]).read_bytes() if sys.argv[3]!='NONE' else None;new=Path(sys.argv[4]).read_bytes();fault=sys.argv[5];m=p.with_name(p.name+'.nuz-committed');real=os.replace
def replace(src,dst):
 d=Path(dst)
 if fault=='before_primary' and d==p:os._exit(71)
 if fault=='before_mirror' and d==m:os._exit(72)
 real(src,dst)
 if fault=='after_primary' and d==p:os._exit(73)
 if fault=='after_mirror' and d==m:os._exit(74)
w.os.replace=replace
w.commit(p.parent,str(p),old,new);w.commit(p.parent,str(m),old,new)
'''
for label,oldname,newname,gen in [('first',None,'gen1.SaveRAM.fixture',1),('normal','gen1.SaveRAM.fixture','primary.SaveRAM',2),('turn','turn_gen2.SaveRAM.fixture','turn_gen3.SaveRAM.fixture',3)]:
 old=(FIX/oldname).read_bytes() if oldname else None;new=(FIX/newname).read_bytes()
 for fault,code in [('before_primary',71),('after_primary',73),('before_mirror',72),('after_mirror',74),('none',0)]:
  with tempfile.TemporaryDirectory(prefix='nuz fault ') as root:
   d=Path(root);primary=d/p;mirror=d/m
   if old:primary.write_bytes(old);mirror.write_bytes(old)
   proc=subprocess.run([sys.executable,'-c',child,str(ROOT),str(primary),str(FIX/oldname) if oldname else 'NONE',str(FIX/newname),fault],capture_output=True,text=True)
   assert proc.returncode==code,(fault,proc.returncode,proc.stderr)
   r=evaluate(d)
   if fault in ('after_mirror','none'):assert r==str(gen) and primary.read_bytes()==mirror.read_bytes()==new
   else:assert r.startswith('REFUSED'),(label,fault,r)
   if fault=='before_primary':assert (primary.read_bytes() if primary.exists() else None)==old
   if fault in ('after_primary','before_mirror'):assert primary.read_bytes()==new and (mirror.read_bytes() if mirror.exists() else None)==old
   if old and fault in ('after_mirror','none'):assert (d/mb).read_bytes()==old
   results.append(dict(test=f'{label}/{fault}',exit=proc.returncode,preflight=r,files=fingerprint(d)))
# symlink/hardlink refusal, no changes to targets
for kind in ('symlink','hardlink'):
 with tempfile.TemporaryDirectory() as root:
  prof=Path(root);d=prof/'SaveRAM';d.mkdir();target=prof/'outside';target.write_bytes(A)
  if kind=='symlink':(d/p).symlink_to(target)
  else:os.link(target,d/p)
  assert evaluate(d).startswith('REFUSED');assert not nuz.audit(prof)['file_preflight_and_lock_ok'];assert target.read_bytes()==A
  results.append(dict(test=kind,preflight='REFUSED',target_unchanged=True))
print(json.dumps({'passed':len(results),'fixture_sha256':{x.name:hashlib.sha256(x.read_bytes()).hexdigest() for x in FIX.iterdir()},'results':results},indent=2))
