"""Extract map data from a patched Nuz ROM into a Lua table for in-game scenarios.

  py -3 tools/ingame/mapdata.py <rom.gba> <extracted_data.json> <out.lua>

Per map: group/num, size, a walkability grid, warps, connections, object events, bg events.
Grid chars: '.' walkable  '#' wall  'w' water  'g' tall grass  'v' '^' '<' '>' ledges (jump direction)
            'c' counter  'd' door/warp tile  'x' other impassable behaviour.
Layout offsets follow pokefirered (MapHeader, MapLayout, Tileset, MapEvents).
"""
import json, struct, sys

ROM_BASE = 0x08000000
WATER = {0x10, 0x11, 0x12, 0x13, 0x15, 0x19, 0x1a}   # pond/semi-deep/deep/waterfall/ocean/...
GRASS = {0x02, 0x03}
LEDGE = {0x38: '>', 0x39: '<', 0x3a: '^', 0x3b: 'v'}
COUNTER = {0x80}
DIRS = {1: 'south', 2: 'north', 3: 'west', 4: 'east', 5: 'dive', 6: 'emerge'}


def main(rom_path, data_path, out_path):
    rom = open(rom_path, 'rb').read()
    data = json.load(open(data_path, encoding='utf-8'))
    U32 = lambda a: struct.unpack_from('<I', rom, a)[0]
    S32 = lambda a: struct.unpack_from('<i', rom, a)[0]
    U16 = lambda a: struct.unpack_from('<H', rom, a)[0]
    S16 = lambda a: struct.unpack_from('<h', rom, a)[0]
    off = lambda p: p - ROM_BASE
    headers = {v['header_address']['leafgreen_rev1']: n for n, v in data['maps'].items()}

    # gMapGroups: find the table of group tables by locating Pallet Town's header pointer.
    pallet = struct.pack('<I', ROM_BASE + data['maps']['MAP_PALLET_TOWN']['header_address']['leafgreen_rev1'])
    is_hdr = lambda p: ROM_BASE <= p < ROM_BASE + len(rom) and off(p) in headers
    at = rom.index(pallet)
    while is_hdr(U32(at - 4)): at -= 4
    gptr = rom.index(struct.pack('<I', ROM_BASE + at))
    while ROM_BASE <= U32(gptr - 4) < ROM_BASE + len(rom) and is_hdr(U32(off(U32(gptr - 4)))): gptr -= 4
    ids, by_id = {}, {}
    g = 0
    while ROM_BASE <= U32(gptr + 4 * g) < ROM_BASE + len(rom) and is_hdr(U32(off(U32(gptr + 4 * g)))):
        t = off(U32(gptr + 4 * g)); n = 0
        while is_hdr(U32(t + 4 * n)):
            name = headers[off(U32(t + 4 * n))]; ids[name] = (g, n); by_id[(g, n)] = name; n += 1
        g += 1

    attr_cache = {}
    def behaviours(tileset_ptr, secondary):
        if tileset_ptr == 0: return []
        key = tileset_ptr
        if key not in attr_cache:
            ts = off(tileset_ptr)
            attrs = off(U32(ts + 20))
            count = 640 if not secondary else 384
            attr_cache[key] = [U32(attrs + 4 * i) & 0x1ff for i in range(count)]
        return attr_cache[key]

    maps = {}
    for name, (g, n) in ids.items():
        h = data['maps'][name]['header_address']['leafgreen_rev1']
        layout, events, conns = U32(h), U32(h + 4), U32(h + 12)
        if not layout: continue
        lo = off(layout)
        w, ht = S32(lo), S32(lo + 4)
        if not (0 < w < 256 and 0 < ht < 256): continue
        blocks = off(U32(lo + 12))
        prim, sec = behaviours(U32(lo + 16), False), behaviours(U32(lo + 20), True)
        warps, objs, bgs, coords = [], [], [], []
        if events:
            e = off(events)
            no, nw, nc, nb = rom[e], rom[e + 1], rom[e + 2], rom[e + 3]
            po, pw, pc, pb = (off(U32(e + 4 + 4 * i)) if U32(e + 4 + 4 * i) else 0 for i in range(4))
            for i in range(nw):
                a = pw + 8 * i
                warps.append((S16(a), S16(a + 2), rom[a + 5], by_id.get((rom[a + 7], rom[a + 6]), '?')))
            for i in range(no):
                a = po + 24 * i
                objs.append((rom[a], rom[a + 1], S16(a + 4), S16(a + 6), U16(a + 20), U16(a + 12)))
            for i in range(nc):
                a = pc + 16 * i
                coords.append((S16(a), S16(a + 2), U16(a + 6), U16(a + 8)))
            for i in range(nb):
                a = pb + 12 * i
                bgs.append((S16(a), S16(a + 2), rom[a + 5]))
        warp_tiles = {(x, y) for x, y, *_ in warps}
        rows = []
        for y in range(ht):
            row = []
            for x in range(w):
                b = U16(blocks + 2 * (y * w + x))
                mt, coll = b & 0x3ff, (b >> 10) & 3
                beh = (prim[mt] if mt < 640 else (sec[mt - 640] if mt - 640 < len(sec) else 0))
                if (x, y) in warp_tiles: c = 'd'
                elif beh in WATER: c = 'w'
                elif beh in LEDGE: c = LEDGE[beh]
                elif beh in COUNTER: c = 'c'
                elif coll: c = '#'
                elif beh in GRASS: c = 'g'
                else: c = '.'
                row.append(c)
            rows.append(''.join(row))
        connections = []
        if conns:
            c0 = off(conns); cnt, cp = S32(c0), U32(c0 + 4)
            for i in range(cnt if 0 < cnt < 8 else 0):
                a = off(cp) + 12 * i
                connections.append((DIRS.get(rom[a], '?'), S32(a + 4), by_id.get((rom[a + 8], rom[a + 9]), '?')))
        maps[name] = dict(g=g, n=n, w=w, h=ht, rows=rows, warps=warps, objs=objs, bgs=bgs, coords=coords, conns=connections)

    q = lambda s: '"' + s.replace('\\', '\\\\').replace('"', '\\"') + '"'
    out = ['-- generated by tools/ingame/mapdata.py; do not edit', 'local M = {}']
    for name in sorted(maps):
        m = maps[name]
        out.append(f'M[{q(name)}] = {{ g = {m["g"]}, n = {m["n"]}, w = {m["w"]}, h = {m["h"]},')
        out.append('  rows = {' + ','.join(q(r) for r in m['rows']) + '},')
        out.append('  warps = {' + ','.join(f'{{x={x},y={y},to_warp={i},to={q(t)}}}' for x, y, i, t in m['warps']) + '},')
        out.append('  conns = {' + ','.join(f'{{dir={q(d)},offset={o},to={q(t)}}}' for d, o, t in m['conns']) + '},')
        out.append('  objs = {' + ','.join(f'{{id={i},gfx={gf},x={x},y={y},flag={fl},trainer={tr}}}' for i, gf, x, y, fl, tr in m['objs']) + '},')
        out.append('  coords = {' + ','.join(f'{{x={x},y={y},var={v},val={val}}}' for x, y, v, val in m['coords']) + '},')
        out.append('  bgs = {' + ','.join(f'{{x={x},y={y},kind={k}}}' for x, y, k in m['bgs']) + '} }')
    out.append('M._by_id = {}')
    out.append('for name, m in pairs(M) do if name ~= "_by_id" then M._by_id[m.g * 256 + m.n] = name end end')
    out.append('return M')
    open(out_path, 'w', encoding='utf-8', newline='\n').write('\n'.join(out) + '\n')
    print('maps', len(maps), '->', out_path)


if __name__ == '__main__':
    main(*sys.argv[1:4])
