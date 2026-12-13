import struct
GUARD=bytes.fromhex('0549096804229143002902d10021034a1047034a10470000602b02022d5f0a08256d0a08')
def patch_capture(rom,names):
    out=bytearray(rom)
    if out[0xf00000:0xf00000+len(GUARD)]!=GUARD:raise ValueError('ball guard signature')
    if out[0x1e0877:0x1e087e]!=bytes.fromhex('2e9e3e020207f7'):raise ValueError('capture success script')
    for off,sig,symbol in [(0xf00000,GUARD[:8],'nz_capture_ball_hook'),(0x2dd70,bytes.fromhex('f0b54f464646c0b4'),'nz_capture_caught_hook')]:
        if out[off:off+8]!=sig:raise ValueError('capture hook signature '+symbol)
        dest=names[symbol]
        if not(dest&1 and 0x09020000<=dest<0x0902d000):raise ValueError('capture hook target')
        out[off:off+8]=bytes.fromhex('004b1847')+struct.pack('<I',dest)
    expected=bytes.fromhex('2a007c3d0202050020081e08600b100b01f133081e08100f013a2e963e020200f2100d013a2e963e020200f376081e08')
    if out[0x1e0812:0x1e0812+len(expected)]!=expected:raise ValueError('capture success prefix')
    if out[0x102d040:0x102d04e]!=bytes.fromhex('2b04602b0202fbffffffa0d00209'):raise ValueError('deferred script signature')
    out[0x1e0812:0x1e0817]=bytes.fromhex('2840d00209')
    return out
