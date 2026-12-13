from pathlib import Path
import shutil,hashlib,subprocess,json,zipfile,sys,tempfile,importlib.util,unittest.mock as mock
root=Path(sys.argv[1]).resolve();original_classic=Path(sys.argv[2]);results=[]
with tempfile.TemporaryDirectory(prefix='nuz qualification ') as tmp:
 D=Path(tmp);pdir=D/'kit extrait';shutil.copytree(root,pdir);py=pdir/'nuz.py';ap=D/'AP installation';ap.mkdir();(ap/'ArchipelagoLauncher').touch();custom=ap/'custom_worlds';custom.mkdir();classic=custom/'pokemon_frlg.apworld';shutil.copy(original_classic,classic);h=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();ch=h(classic);p=custom/'pokemon_nuz.apworld'
 def run(n,args,code):
  c=subprocess.run([sys.executable,str(py),*map(str,args)],capture_output=True,text=True);assert c.returncode==code,(n,c.stdout,c.stderr);results.append({'test':n,'exit':c.returncode,'output':c.stdout+c.stderr});assert h(classic)==ch
 run('install beside classic',['install',ap],0);assert h(p)==h(root/p.name);run('idempotent',['install',ap],0)
 p.write_bytes(b'old version');run('refuse overwrite',['install',ap],2);assert p.read_bytes()==b'old version';p.unlink();shutil.copy(root/'pokemon_nuz.apworld',custom/'previous.apworld');run('refuse duplicate module',['install',ap],2);assert not p.exists();(custom/'previous.apworld').unlink();run('install after explicit removal',['install',ap],0)
 f=pdir/'connector/nuz_flush.lua';orig=f.read_bytes();f.write_bytes(orig+b'\n');run('reject modified package',['verify'],2);f.write_bytes(orig);run('verify restored',['verify'],0)
 f=pdir/'extraneous.txt';f.touch();run('reject extraneous file',['verify'],2);f.unlink();(ap/'EmuHawk.exe').touch();run('reject missing config',['play','x.gba','--bizhawk',ap,'--profiles',D/'p'],2)
 spec=importlib.util.spec_from_file_location('nuz_release',py);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);p.unlink()
 with mock.patch.object(m.os,'link',side_effect=OSError('simulated publish failure')):
  try:m.install(ap);raise AssertionError('unexpected success')
  except OSError:pass
 assert not p.exists() and not list(custom.glob('.nuz-install-*'));results.append({'test':'refuse publication error without partial file','exit':0})
 real_link=m.os.link
 def race(src,dst):Path(dst).write_bytes(b'concurrent');return real_link(src,dst)
 with mock.patch.object(m.os,'link',side_effect=race):
  try:m.install(ap);raise AssertionError('unexpected overwrite')
  except FileExistsError:pass
 assert p.read_bytes()==b'concurrent' and not list(custom.glob('.nuz-install-*'));results.append({'test':'concurrent publication preserved','exit':0})
 assert h(classic)==ch
print(json.dumps(results,indent=2))
