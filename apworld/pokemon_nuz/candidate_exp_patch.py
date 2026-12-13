"""Known LeafGreen Rev1 hook signatures, lab-only cap-on profile."""
import struct
HOOKS=[(139056, '1ef0f6fb64280ad0', 'nz_exp_check1'), (139796, '38211ef083fa6428', 'nz_exp_check2'), (1233616, '382113f725fa6428', 'nz_candy_check'), (139530, '27682c48874200dd071c2760', 'nz_exp_clamp')]
def patch_exp(rom,names):
    out=bytearray(rom)
    for off,sig,symbol in HOOKS:
        sig=bytes.fromhex(sig)
        if out[off:off+len(sig)]!=sig:raise ValueError('EXP hook signature '+symbol)
        dest=names[symbol]
        if not (dest&1 and 0x09020000<=dest<0x0902d000):raise ValueError('EXP hook destination')
        data=(bytes.fromhex('004b1847')+struct.pack('<I',dest)) if off%4==0 else (bytes.fromhex('014b1847c046')+struct.pack('<I',dest)+bytes.fromhex('c046'))
        if len(data)!=len(sig):raise ValueError('EXP hook size')
        out[off:off+len(sig)]=data
    return out
