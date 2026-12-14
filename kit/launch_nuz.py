"""C236 isolated launch candidate, not an installer or production release."""
import argparse, hashlib, json, os, platform, shutil, subprocess, sys, time, uuid
from save_worker import service
from pathlib import Path

# C242: disabled AutoSave deliberately leaves the field hook and reserved range unmodified.
def rom_identity(rom):
    data=rom.read_bytes()
    if len(data) not in (16*1024*1024,32*1024*1024) or data[0xac:0xb0]!=b'BPGE' or data[0xbc]!=1 or data[0x108:0x128].rstrip(b'\0')!=b'nuz green version AP' or data[0x1b8:0x1bc]!=bytes.fromhex('01005a4e'):
        raise ValueError('ROM Nuz LeafGreen Rev1 incompatible; no emulator launched')
    turn=int(len(data)==32*1024*1024)
    legacy=bytes.fromhex('004b184755f00309' if turn else '004b18471990f008')
    hook=data[0x7024c:0x70254];cfg=data[0x810800:0x81080c]
    if hook==legacy and data[0x810000:0x811000]==b'\xff'*0x1000:
        pass # disabled, indistinguishable from the compatible legacy layout
    elif hook==bytes.fromhex('004b184701008108') and cfg[:8]==b'NZAS'+legacy[4:] and cfg[8] in (1,2,3) and cfg[9:12]==bytes([turn,1,0]):
        pass
    else: raise ValueError('ROM Nuz field hook / AutoSave configuration incompatible; no emulator launched')
    return hashlib.sha256(data).hexdigest()

# Independent read-only validation before BizHawk can load or rewrite the file.
SIZES=(0xf40,)+(0xf80,)*12+(0x7d0,)
BLANK=b'\xff'*131088

def generation(data):
    import struct
    if len(data)!=131088 or data[-16:]!=b'\xff'*16:return None
    if data==BLANK:return 'blank'
    valid=[]
    for slot in (0,1):
        ids=set();g=None
        for k in range(14):
            at=(slot*14+k)*4096
            ident,checksum,signature,v=struct.unpack_from('<HHII',data,at+0xff4)
            if ident>=14 or ident in ids or signature!=0x08012025 or v%2!=slot or (g is not None and g!=v):break
            total=sum(x[0] for x in struct.iter_unpack('<I',data[at:at+SIZES[ident]]))&0xffffffff
            if ((total>>16)+total)&0xffff!=checksum:break
            ids.add(ident);g=v
        if len(ids)==14:valid.append(g)
    if len(valid)==1:return valid[0]
    if len(valid)==2:
        a,b=valid
        if (a-b)&0xffffffff==1:return a
        if (b-a)&0xffffffff==1:return b
    return None

def preflight(save):
    primary=list(save.glob('*.SaveRAM'));mirror=list(save.glob('*.SaveRAM.nuz-committed'))
    backups=list(save.glob('*.SaveRAM.bak'))+list(save.glob('*.SaveRAM.nuz-committed.bak'))
    staged=list(save.glob('*.SaveRAM*.nuz-*.tmp'))
    if any(p.is_symlink() or not p.is_file() or p.stat().st_nlink!=1 for p in primary+mirror+backups+staged):raise ValueError('unsafe save path')
    if len(primary)>1 or len(mirror)>1 or any(p.name.endswith('.AutoSaveRAM.SaveRAM') for p in primary):raise ValueError('ambiguous SaveRAM profile')
    if staged:raise ValueError('interrupted staging; preserve all files, audit required')
    if not primary:
        if mirror or backups:raise ValueError('primary missing; checkpoint or backup preserved, audit required')
        return 'new'
    p=primary[0];data=p.read_bytes();g=generation(data)
    if g is None:raise ValueError('invalid primary; no automatic recovery')
    if any(q.name not in (p.name+'.bak',p.name+'.nuz-committed.bak') for q in backups):raise ValueError('backup filename differs from primary')
    if g=='blank':
        if mirror or any(q.read_bytes()!=BLANK for q in backups):raise ValueError('blank primary conflicts with previous save evidence')
    elif not mirror:
        raise ValueError('valid primary without independent checkpoint; preserve files, audit required')
    elif mirror[0].name!=p.name+'.nuz-committed' or mirror[0].read_bytes()!=data:
        raise ValueError('primary/checkpoint mismatch; no automatic recovery')
    return str(g)

def prepare_config(template, profile):
    c=json.loads(template.read_text(encoding='utf-8-sig'))
    c.update(AutosaveSaveRAM=False, AutoLoadLastSaveSlot=False, AutoSaveLastSaveSlot=False, BackupSaveram=False, StartPaused=False, RunLuaDuringTurbo=True)
    c['Rewind']['Enabled']=False
    for k in ('RecentLua','RecentLuaSession'):
        c[k]['AutoLoad']=False
    entries=c['PathEntries']['Paths']
    for key,value in [('Base',str(profile)),('Save RAM',str(profile/'SaveRAM'))]:
        matches=[e for e in entries if e['System']=='GBA' and e['Type']==key]
        if len(matches)!=1: raise ValueError('Ambiguous GBA configuration')
        matches[0]['Path']=value
    return c

# C259: controls are shared by every Nuz game. Each ROM has its own BizHawk profile (config.ini), so a new seed
# used to start from BizHawk's own config and lose the player's bindings. Only these player preferences are
# shared (profiles root/bizhawk_prefs.json); everything prepare_config enforces stays per game.
PREF_KEYS=('HotkeyBindings','AllTrollers','AllTrollersAutoFire','AllTrollersAnalog','AllTrollersFeedbacks','SoundEnabled','SoundVolume')

def pick_prefs(c):return {k:c[k] for k in PREF_KEYS if k in c}

def load_prefs(root, base):
    """The shared preferences; the first time, taken from the newest game whose controls differ from BizHawk's."""
    f=root/'bizhawk_prefs.json'
    try:
        if f.is_file():return json.loads(f.read_text(encoding='utf-8'))
        mine=pick_prefs(base)
        for cfg in sorted(root.glob('*/config.ini'),key=lambda q:q.stat().st_mtime,reverse=True):
            prefs=pick_prefs(json.loads(cfg.read_text(encoding='utf-8-sig')))
            if prefs and any(prefs.get(k)!=mine.get(k) for k in ('HotkeyBindings','AllTrollers')):return prefs
    except (OSError,ValueError):pass
    return {}

def save_prefs(root, config, applied):
    """After BizHawk closes: keep its (possibly changed) preferences for the next game."""
    try:
        prefs=pick_prefs(json.loads(config.read_text(encoding='utf-8-sig')))
        if prefs and prefs!=applied:
            tmp=root/'bizhawk_prefs.json.tmp';tmp.write_text(json.dumps(prefs),encoding='utf-8');os.replace(tmp,root/'bizhawk_prefs.json')
            print('NUZ PREFS SAVED',flush=True)
    except (OSError,ValueError):pass

# C257: optional tester play log. NUZ_LOG_ROOT (set by the apworld play launcher) gets one folder per play session
# (events.txt written by connector/nuz_log.lua, bug snapshots in bugs/). Old sessions without bug reports are pruned.
def open_session_log(rom, keep=30):
    root=os.environ.get('NUZ_LOG_ROOT')
    if not root:return None
    try:
        root=Path(root);root.mkdir(parents=True,exist_ok=True)
        sessions=sorted((d for d in root.iterdir() if d.is_dir() and not d.is_symlink()),key=lambda d:d.name)
        for d in sessions[:max(0,len(sessions)-keep)]:
            if not any((d/'bugs').glob('*')):shutil.rmtree(d,ignore_errors=True)
        d=root/(time.strftime('%Y-%m-%d_%H-%M-%S')+'_'+rom.stem);(d/'bugs').mkdir(parents=True,exist_ok=True)
        return d
    except OSError:
        return None

def main():
    p=argparse.ArgumentParser();p.add_argument('rom',type=Path);p.add_argument('--bizhawk',type=Path,required=True);p.add_argument('--config-source',type=Path,required=True);p.add_argument('--profiles',type=Path,required=True);p.add_argument('--mono',default='mono');p.add_argument('--gdi',action='store_true');a=p.parse_args()
    rom=a.rom.resolve(strict=True);biz=a.bizhawk.resolve(strict=True);root=a.profiles.resolve();digest=rom_identity(rom)
    if platform.system() not in ('Linux','Windows'): raise ValueError('Unsupported OS')
    if platform.machine().lower() not in ('x86_64','amd64'): raise ValueError('x64 only')
    # Use separate profile per ROM content. No overwrite of global config.
    profile=root/digest;profile.mkdir(parents=True,exist_ok=True)
    if profile.is_symlink() or profile.resolve()!=profile: raise ValueError('noncanonical profile')
    save=profile/'SaveRAM';save.mkdir(exist_ok=True)
    if save.resolve()!=save: raise ValueError('noncanonical SaveRAM directory')
    lock=profile/'session.lock'
    # Persistent fail-closed lock: after abrupt launcher exit, inspect before manual removal.
    fd=os.open(lock,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'w') as f:f.write(str(os.getpid())+'\n')
    try:
        identity=profile/'identity.json'
        expected={'sha256':digest,'rom_name':rom.name}
        if identity.is_symlink():raise ValueError('identity symlink')
        if identity.exists():
            if json.loads(identity.read_text())!=expected:raise ValueError('ROM filename changed; explicit profile migration required')
        print('NUZ PREFLIGHT',preflight(save),flush=True)
        if not identity.exists():
            with identity.open('x') as f:json.dump(expected,f)
        config=profile/'config.ini';source=config if config.exists() else a.config_source.resolve(strict=True)
        if config.is_symlink(): raise ValueError('config symlink')
        c=prepare_config(source,profile)
        prefs=load_prefs(root,json.loads(a.config_source.resolve(strict=True).read_text(encoding='utf-8-sig')))
        c.update(prefs);prefs=pick_prefs(c)
        tmp=profile/'config.new';
        with tmp.open('x',encoding='utf-8') as f:json.dump(c,f);f.flush();os.fsync(f.fileno())
        os.replace(tmp,config)
        script=Path(__file__).resolve().parent/'connector'/'connector_nuz.lua'
        exe=biz/'EmuHawk.exe';cmd=[str(exe)] if platform.system()=='Windows' else [a.mono,str(exe)]
        cmd+=['--config',str(config),'--lua',str(script)]
        if a.gdi:cmd+=['--gdi']
        cmd+=[str(rom)]
        env=os.environ.copy()
        status=profile/('start-'+uuid.uuid4().hex+'.status')
        env['NUZ_CONNECTOR_DIR']=str(script.parent);env['NUZ_START_STATUS']=str(status)
        env['NUZ_EXPECTED_SAVE_DIR']=str(save)
        session_log=open_session_log(rom)
        if session_log:env['NUZ_LOG_DIR']=str(session_log);print('NUZ LOG',session_log,flush=True)
        env['NUZ_EXPECTED_PRIMARY']=str(next(save.glob('*.SaveRAM'), ''))
        spool=profile/('worker-'+uuid.uuid4().hex);spool.mkdir(mode=0o700);env['NUZ_SAVE_SPOOL']=str(spool)
        if platform.system()=='Linux':
            env['LD_LIBRARY_PATH']=os.pathsep.join([str(biz/'dll'),str(biz),env.get('LD_LIBRARY_PATH','')]);env['MONO_PATH']=os.pathsep.join([str(biz/'dll'),env.get('MONO_PATH','')]);env['MONO_WINFORMS_XIM_STYLE']='disabled'
        print('NUZ PROFILE',profile,flush=True)
        # Do not silently restore, use only primary; connector verifies checkpoint.
        child=subprocess.Popen(cmd,cwd=biz,env=env)
        print('NUZ EMU PID',child.pid,flush=True)  # C265: the all-in-one window finds BizHawk's window by it
        deadline=time.monotonic()+60  # slow first BizHawk start (antivirus scan, busy PC)
        while child.poll() is None and time.monotonic()<deadline and not status.exists():
            service(spool,save);time.sleep(.01)
        result=status.read_text() if status.exists() else 'NO HANDSHAKE'
        print('NUZ START HANDSHAKE',result,flush=True)
        if result!='READY':
            if child.poll() is None:child.terminate();child.wait(timeout=10)
            return 3
        while child.poll() is None:
            service(spool,save);time.sleep(.01)
        code=child.wait()
        print('NUZ EMULATOR EXIT',code,flush=True)
        save_prefs(root,config,prefs)
        try: print('NUZ EXIT PREFLIGHT',preflight(save),flush=True)
        except (OSError,ValueError) as e:
            print('NUZ EXIT CHECKPOINT MISMATCH:',e,flush=True);return 4
        return code
    finally:
        # If interrupted while child might still run, leave the lock for explicit review.
        if 'child' not in locals() or child.poll() is not None:lock.unlink()
if __name__=='__main__':
    try: sys.exit(main())
    except (OSError,ValueError,KeyError) as e: print('NUZ LAUNCH REFUSED:',e,file=sys.stderr);sys.exit(2)
