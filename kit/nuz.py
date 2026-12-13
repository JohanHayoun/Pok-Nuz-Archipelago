"""Portable Nuz C240 distribution entrypoint. No ROM or personal config bundled."""
import argparse, hashlib, json, os, subprocess, sys, tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def verify():
    seen=set()
    for line in (ROOT/'SHA256SUMS').read_text(encoding='utf-8').splitlines():
        h,name=line.split('  ',1);p=ROOT/name
        if len(h)!=64 or name in seen or not p.is_file() or p.is_symlink() or not p.resolve().is_relative_to(ROOT) or digest(p)!=h:raise ValueError('Package integrity: '+name)
        seen.add(name)
    expected={'nuz.py','launch_nuz.py','save_worker.py','pokemon_nuz.apworld','pokemon-nuz-en.zip','pokemon-nuz-fr.zip','connector/connector_nuz.lua','connector/connector_c127.lua','connector/nuz_flush.lua','connector/worker_writer.lua'}
    if not expected<=seen:raise ValueError('Incomplete manifest')
    actual={p.relative_to(ROOT).as_posix() for p in ROOT.rglob('*') if p.is_file() and p.name!='SHA256SUMS' and '__pycache__' not in p.parts}
    if actual!=seen:raise ValueError('Unexpected or missing package files')
    return len(seen)

def install(ap):
    ap=ap.resolve(strict=True)
    if not ap.is_dir() or not any((ap/n).is_file() for n in ('ArchipelagoLauncher','ArchipelagoLauncher.exe')):raise ValueError('Choose the Archipelago installation directory')
    custom=ap/'custom_worlds'
    if custom.is_symlink():raise ValueError('custom_worlds symlink')
    custom.mkdir(exist_ok=True)
    p=custom/'pokemon_nuz.apworld';source=ROOT/p.name
    if p.is_symlink() or (p.exists() and (not p.is_file() or p.stat().st_nlink!=1)):raise ValueError('Unsafe destination')
    # Other versions of the same world cannot coexist. Never remove one silently.
    import zipfile
    for other in custom.glob('*.apworld'):
        if other==p:continue
        with zipfile.ZipFile(other) as z:
            if any(n.startswith('pokemon_nuz/') for n in z.namelist()):raise ValueError('Another Nuz APWorld exists: '+other.name)
    if p.exists():
        if digest(p)==digest(source):return 'Already installed (identical)'
        raise ValueError('Different Nuz APWorld exists: back it up outside custom_worlds before installation')
    # Stage in the destination directory; publish atomically without overwriting
    # an existing world. Local filesystems with hardlinks are required.
    fd,tmp=tempfile.mkstemp(prefix='.nuz-install-',suffix='.tmp',dir=custom)
    t=Path(tmp)
    try:
        with os.fdopen(fd,'wb') as f:f.write(source.read_bytes());f.flush();os.fsync(f.fileno())
        if digest(t)!=digest(source):raise ValueError('Staged file verification failed')
        os.link(t,p)  # fails if another installation has created p
    finally:t.unlink(missing_ok=True)
    if digest(p)!=digest(source):raise ValueError('Installed file verification failed')
    return 'Installed '+str(p)

def audit(profile):
    """Read-only inventory; no recovery, no lock removal, no emulator launch."""
    from launch_nuz import generation, preflight
    profile=profile.absolute()
    if profile.resolve(strict=True)!=profile or not profile.is_dir():raise ValueError('Noncanonical profile')
    save=profile/'SaveRAM'
    if save.resolve(strict=True)!=save or not save.is_dir():raise ValueError('Noncanonical SaveRAM directory')
    rows=[]
    for p in sorted(save.iterdir()):
        if '.SaveRAM' not in p.name:continue
        row={'name':p.name}
        if p.is_symlink() or not p.is_file() or p.stat().st_nlink!=1:row['status']='unsafe path (not read)'
        else:
            row['bytes']=p.stat().st_size
            if row['bytes']==131088:
                b=p.read_bytes();row.update(sha256=hashlib.sha256(b).hexdigest(),generation=generation(b))
            else:row['status']='unexpected length (not read)'
        rows.append(row)
    lock=profile/'session.lock'
    locked=lock.exists() or lock.is_symlink()
    try: result=preflight(save); permitted=not locked
    except (OSError,ValueError) as e:result=str(e);permitted=False
    return {'profile':str(profile),'session_lock_present':locked,'file_preflight':result,'file_preflight_and_lock_ok':permitted,'files':rows,'note':'Read-only snapshot. A running session may change files; inspect only with all processes closed. No restoration or lock removal performed.'}

def main():
    if sys.version_info<(3,11):raise ValueError('Python 3.11+ required')
    p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest='action',required=True);s.add_parser('verify');u=s.add_parser('audit');u.add_argument('profile',type=Path);i=s.add_parser('install');i.add_argument('archipelago',type=Path);l=s.add_parser('play');l.add_argument('rom',type=Path);l.add_argument('--bizhawk',type=Path,required=True);l.add_argument('--config-source',type=Path);l.add_argument('--profiles',type=Path,required=True);l.add_argument('--mono',default='mono');l.add_argument('--gdi',action='store_true');a=p.parse_args()
    print('NUZ PACKAGE VERIFIED',verify(),flush=True)
    if a.action=='verify':return 0
    if a.action=='audit':
        report=audit(a.profile);print(json.dumps(report,indent=2,ensure_ascii=True));return 0 if report['file_preflight_and_lock_ok'] else 3
    if a.action=='install':print(install(a.archipelago));return 0
    biz=a.bizhawk.resolve(strict=True);config=a.config_source or biz/'config.ini'
    if not (biz/'EmuHawk.exe').is_file():raise ValueError('EmuHawk.exe missing')
    if not config.is_file():raise ValueError('Start BizHawk once to create config.ini, or supply --config-source')
    cmd=[sys.executable,str(ROOT/'launch_nuz.py'),str(a.rom),'--bizhawk',str(biz),'--config-source',str(config),'--profiles',str(a.profiles),'--mono',a.mono]
    if a.gdi:cmd.append('--gdi')
    return subprocess.call(cmd)
if __name__=='__main__':
    try:sys.exit(main())
    except (OSError,ValueError,RuntimeError) as e:print('NUZ REFUSED:',e,file=sys.stderr);sys.exit(2)
