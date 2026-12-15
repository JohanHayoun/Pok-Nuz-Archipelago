"""C271: BizHawk version check and one-click official BizHawk 2.11.1 install (play.py).

  py -3 tests/test_bizhawk_check.py <apworld source dir> <BizHawk 2.11.1 dir> [<official BizHawk-2.11.1-win-x64.zip>]
No network: downloads are file:// URLs. With the official zip (env/downloads), the real archive is installed too.
"""
import hashlib, importlib.util, io, struct, sys, tempfile, types, zipfile
from pathlib import Path

src = Path(sys.argv[1]).resolve()
pkg = types.ModuleType('pn'); pkg.__path__ = [str(src)]; sys.modules['pn'] = pkg
spec = importlib.util.spec_from_file_location('pn.play', src / 'play.py')
play = importlib.util.module_from_spec(spec); sys.modules['pn.play'] = play; spec.loader.exec_module(play)

ok = total = 0
def check(name, cond, detail=''):
    global ok, total
    total += 1; ok += bool(cond)
    print('PASS' if cond else 'FAIL', 'bizhawk', name, '' if cond else detail, flush=True)

def fake_exe(a, b, c):
    """Bytes with a VS_FIXEDFILEINFO like EmuHawk.exe's (file version a.b.c.0)."""
    return b'MZ' + b'\0' * 100 + struct.pack('<IIII', 0xFEEF04BD, 0x00010000, (a << 16) | b, c << 16) + b'\0' * 40

def zip_bytes(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as z:
        for n, d in files.items(): z.writestr(n, d)
    return buf.getvalue()

tmp = Path(tempfile.mkdtemp(prefix='nuz_biz_'))
check('real BizHawk 2.11.1 read as 2.11.1', play.bizhawk_version(Path(sys.argv[2])) == '2.11.1', play.bizhawk_version(Path(sys.argv[2])))
old = tmp / 'old210'; old.mkdir(); (old / 'EmuHawk.exe').write_bytes(fake_exe(2, 10, 0)); (old / 'config.ini').write_text('{"keys": "mine"}')
old29 = tmp / 'old29'; old29.mkdir(); (old29 / 'EmuHawk.exe').write_bytes(fake_exe(2, 9, 1)); (old29 / 'config.ini').write_text('{"keys": "old"}')
check('other versions read (2.10, 2.9.1)', play.bizhawk_version(old) == '2.10.0' and play.bizhawk_version(old29) == '2.9.1')
check('no EmuHawk.exe: unknown', play.bizhawk_version(tmp / 'nothing') == '')
check('version wanted is 2.11.1, official zip pinned', play.BIZHAWK_VERSION == '2.11.1' and play.BIZHAWK_URL.endswith('/2.11.1/BizHawk-2.11.1-win-x64.zip')
      and len(play.BIZHAWK_SHA256) == 64)

good = tmp / 'good.zip'; good.write_bytes(zip_bytes({'EmuHawk.exe': fake_exe(2, 11, 1), 'dll/x.dll': b'x'}))
sha = hashlib.sha256(good.read_bytes()).hexdigest()
logs = []
dest = play.install_bizhawk(logs.append, url=good.as_uri(), sha256=sha, dest=tmp / 'inst' / 'BizHawk-2.11.1', old=old)
check('install: unpacked, 2.11.1', play.bizhawk_version(dest) == '2.11.1' and (dest / 'dll' / 'x.dll').is_file())
check('install: keys/gamepad config copied from a 2.10 BizHawk', (dest / 'config.ini').read_text() == '{"keys": "mine"}')
dest2 = play.install_bizhawk(logs.append, url=good.as_uri(), sha256=sha, dest=tmp / 'inst2' / 'B', old=old29)
check('install: config of a 2.9 BizHawk not copied (too old)', not (dest2 / 'config.ini').exists())
try:
    play.install_bizhawk(logs.append, url=good.as_uri(), sha256='0' * 64, dest=tmp / 'bad' / 'B'); refused = False
except ValueError as e:
    refused = 'SHA-256' in str(e)
check('install: download with a wrong SHA-256 refused, nothing installed', refused and not (tmp / 'bad' / 'B').exists())
slip = tmp / 'slip.zip'; slip.write_bytes(zip_bytes({'../evil.txt': b'x', 'EmuHawk.exe': fake_exe(2, 11, 1)}))
try:
    play.install_bizhawk(logs.append, url=slip.as_uri(), sha256=hashlib.sha256(slip.read_bytes()).hexdigest(), dest=tmp / 's' / 'B'); refused = False
except ValueError as e:
    refused = 'bad path' in str(e)
check('install: zip with ../ paths refused', refused and not (tmp / 'evil.txt').exists())
wrongv = tmp / 'wv.zip'; wrongv.write_bytes(zip_bytes({'EmuHawk.exe': fake_exe(2, 10, 0)}))
try:
    play.install_bizhawk(logs.append, url=wrongv.as_uri(), sha256=hashlib.sha256(wrongv.read_bytes()).hexdigest(), dest=tmp / 'w' / 'B'); refused = False
except ValueError:
    refused = True
check('install: zip without EmuHawk 2.11.1 refused', refused and not (tmp / 'w' / 'B').exists())
t = play.T
check('messages FR/EN', all(k in t and all(t[k]) for k in ('biz_none', 'biz_wrong', 'biz_install', 'biz_choose', 'biz_installing',
      'biz_failed', 'biz_installed', 'biz_not_started', 'ap_newer')) and '{v}' in t['biz_wrong'][0] and '{v}' in t['biz_wrong'][1])
check('Archipelago newer than tested is noticed', play.AP_TESTED == (0, 6, 8) and (0, 6, 9) > play.AP_TESTED and not (0, 6, 8) > play.AP_TESTED)
if len(sys.argv) > 3:   # the real official archive (local copy), with the pinned SHA-256
    real = play.install_bizhawk(logs.append, url=Path(sys.argv[3]).resolve().as_uri(), dest=tmp / 'real' / 'BizHawk-2.11.1')
    check('official BizHawk 2.11.1 zip: SHA-256 matches, installed, EmuHawk 2.11.1', play.bizhawk_version(real) == '2.11.1'
          and (real / 'dll').is_dir() and (real / 'Lua').is_dir())
print(f'TOTAL {ok} / {total}')
import shutil; shutil.rmtree(tmp, ignore_errors=True)
sys.exit(0 if ok == total else 1)
