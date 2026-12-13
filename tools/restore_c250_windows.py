#!/usr/bin/env python3
"""Windows port of the Nuz' C250 history restoration (08_OUTILS/reconstituer.py).

The original orchestration needs Linux only for two things: the `zstd` CLI and
zlib 1.3.1 byte-identical DEFLATE output. This wrapper:
  phase 1 (needs Python >= 3.14, which ships compression.zstd):
      decompress each condensed payload.zst to payload.raw
  phase 2 (needs a Python whose zlib is classic zlib, NOT zlib-ng; e.g. py -3.10):
      rebuild the 7 original permanent archives exactly like condense.py,
      then restore the C250 tree exactly like gerer_archives.py.
Every blob, ZIP, permanent archive and restored file is still SHA-256 checked
against the friend's manifests: a zlib difference would fail loudly, never silently.

Windows-specific: paths that collide case-insensitively get a `.__casedup<N>`
suffix on the later copy; they are listed in CASE_COLLISIONS.txt.

Usage (from anywhere):
  py -3.14 restore_c250_windows.py phase1 --passation <.../NUZ_PASSATION_C250> --work <workdir>
  py -3.10 restore_c250_windows.py phase2 --passation <...> --work <workdir> --out <new dir>
"""
import argparse, hashlib, importlib.util, io, json, os, sys, zipfile
from collections import defaultdict
from pathlib import Path

BUNDLES = {'p16': 'Archives_permanentes_CONDENSEES.zip', 'p7': 'Archives permanentes 7_CONDENSEE.zip'}

def sha(b): return hashlib.sha256(b).hexdigest()
def die(msg): print('ARRET :', msg, file=sys.stderr); sys.exit(1)
def need(c, msg):
    if not c: die(msg)

def phase1(passation, work):
    from compression import zstd
    hist = passation / '03_SOURCES_HISTORIQUES'
    for key, name in BUNDLES.items():
        d = work / key; d.mkdir(parents=True, exist_ok=True)
        raw = d / 'payload.raw'
        if raw.exists(): print('deja present', raw); continue
        with zipfile.ZipFile(hist / name) as z:
            need(z.testzip() is None, 'CRC bundle ' + name)
            for m in ('manifest.json', 'condense.py'): z.extract(m, d)
            dec = zstd.ZstdDecompressor(options={zstd.DecompressionParameter.window_log_max: 27})
            tmp = d / 'payload.raw.part'
            with z.open('payload.zst') as src, open(tmp, 'wb') as dst:
                while chunk := src.read(1 << 22): dst.write(dec.decompress(chunk))
            tmp.rename(raw)
        print('payload decompresse', raw, raw.stat().st_size)

def load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m); return m

def rebuild_permanents(work, out_dir):
    out_dir.mkdir(parents=True, exist_ok=True); result = {}
    for key in BUNDLES:
        d = work / key; cond = load_module(d / 'condense.py', 'condense_' + key)
        m = json.loads((d / 'manifest.json').read_text(encoding='utf-8')); need(m['version'] == 1, 'format condense')
        with open(d / 'payload.raw', 'rb') as f:
            def read(ref):
                t = ref[0]
                if t == 0:
                    off, n, h = m['blobs'][ref[1]]; f.seek(off); b = f.read(n)
                    need(len(b) == n and sha(b) == h, 'Blob SHA'); return b
                if t == 2: return cond.deflate(read(ref[2]), ref[1])
                if t == 1:
                    n, h, parts = m['nodes'][ref[1]]; b = b''.join(read(p) for p in parts)
                    need(len(b) == n and sha(b) == h, 'ZIP node SHA (zlib differente ?) ' + h); return b
                die('noeud inconnu')
            for name, root in m['roots'].items():
                dest = out_dir / name
                if dest.exists() and sha(dest.read_bytes()) == root['sha256']: print('OK deja', name); result[name] = dest; continue
                b = read(root['ref']); need(len(b) == root['size'] and sha(b) == root['sha256'], 'Root SHA ' + name)
                dest.write_bytes(b); result[name] = dest; print('VERIFIE', name, len(b), flush=True)
    return result

def restore_tree(passation, perms, out, work):
    current = passation / '03_SOURCES_HISTORIQUES' / 'Nuzlocke_dev_work_CURRENT.zip'
    with zipfile.ZipFile(current) as z: z.extract('__NUZ_ARCHIVE__/gerer_archives.py', work)
    ga = load_module(work / '__NUZ_ARCHIVE__' / 'gerer_archives.py', 'gerer_archives')
    need(not out.exists(), 'destination existe deja : %s' % out)
    from contextlib import ExitStack
    with ExitStack() as st:
        z = ga.open_zip(st, current); idx = ga.read_index(z, 'current'); files = idx['files']; store = idx['storage']
        supplied = ga.permanent_map([str(p) for p in perms]); pz = {}
        for n, h in idx['permanent'].items():
            p = supplied[ga.permanent_name(n)]; need(ga.file_sha(p) == h, 'Permanente incorrecte ' + n)
            pz[n] = ga.load_permanent(st, p)
        tmp = out.parent / (out.name + '.part'); need(not tmp.exists(), 'dossier .part existe : %s' % tmp)
        tmp.mkdir(parents=True)
        seen = {}; collisions = []; by_hash = defaultdict(list); cache = {}
        for n, h in files.items(): by_hash[h].append(n)
        written = {}
        for h, ns in by_hash.items():
            v = store[h]; src = z if v['archive'] == 'CURRENT' else pz[v['archive']]['zip']
            data = src.read(v['member'])
            if 'codec' in v:
                bh = v['base']; bv = store[bh]
                if bh not in cache:
                    bs = z if bv['archive'] == 'CURRENT' else pz[bv['archive']]['zip']; cache[bh] = bs.read(bv['member'])
                data = ga.apply_zip_delta(cache[bh], data)
            need(sha(data) == h, 'Payload SHA ' + v['member'])
            for n in ns:
                rel = n; key = rel.lower(); k = 0
                while key in seen: k += 1; rel = '%s.__casedup%d' % (n, k); key = rel.lower()
                if rel != n: collisions.append((n, rel, seen[n.lower()]))
                seen[key] = n
                p = tmp / rel; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(data)
                mt = idx['metadata'][n]['mtime_ns']; os.utime(p, ns=(mt, mt)); written[n] = p
        # verify every logical file from disk
        for n, h in files.items(): need(sha(written[n].read_bytes()) == h, 'Verification ' + n)
        inv = written.get(ga.INV) if hasattr(ga, 'INV') else None
        checked = 0
        if inv:
            for line in inv.read_text(encoding='utf-8').splitlines():
                if not line.strip(): continue
                h, n = line.split('  ', 1); need(n in written and sha(written[n].read_bytes()) == h, 'Inventaire ' + n); checked += 1
        (tmp / 'CASE_COLLISIONS.txt').write_text(
            'Chemins renommes sous Windows (insensible a la casse) : original -> nom sur disque (conflit avec)\n' +
            ''.join('%s -> %s (%s)\n' % c for c in collisions), encoding='utf-8')
        tmp.rename(out)
    print(json.dumps({'files': len(files), 'unique_payloads': len(store), 'inventory_checked': checked,
                      'case_collisions': len(collisions), 'out': str(out)}, indent=2))

def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('phase', choices=['phase1', 'phase2']); p.add_argument('--passation', type=Path, required=True)
    p.add_argument('--work', type=Path, required=True); p.add_argument('--out', type=Path)
    a = p.parse_args(); a.work.mkdir(parents=True, exist_ok=True)
    if a.phase == 'phase1': return phase1(a.passation, a.work)
    need(a.out, '--out requis'); import zlib
    need('ng' not in zlib.ZLIB_RUNTIME_VERSION, 'zlib-ng detecte : lancer la phase 2 avec py -3.10 (zlib classique)')
    built = rebuild_permanents(a.work, a.work / 'permanentes')
    hist = a.passation / '03_SOURCES_HISTORIQUES'
    perms = [built['Archives permanentes %d.zip' % i] for i in range(1, 8)] + [hist / ('Archives permanentes %d.zip' % i) for i in range(8, 13)]
    restore_tree(a.passation, perms, a.out.resolve(), a.work)
    w01 = built.get('NUZ_WORK_TRACKER_W01_RETURN.zip')
    if w01: print('Retour W01 :', w01)

if __name__ == '__main__': main()
