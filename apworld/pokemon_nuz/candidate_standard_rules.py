"""Experimental Standard non-Turn-Over only, native ordinary/Safari battles. No save migration."""
import hashlib,struct,json
PAYLOAD=0xf04000
SHA='ccf4e371816f58ab431a81c77f09b3d993079f33b0363aea7985ef801571cbeb'
START=0x81c70
START_OLD=bytes.fromhex('30b5041c0d1c2406240e2d042d0c09480121f7f783fd0006000e074a81000918c90089184c81281cc2f7f8ff30bc01bc0047')
BALL=0xf00000
BALL_OLD=bytes.fromhex('0549096804229143002902d10021034a1047034a10470000602b02022d5f0a08')
P=lambda v:struct.pack('<I',v)
def patch(rom,code,config):
    opt=json.loads(config)
    if set(opt)!={'version','shiny','duplicates'} or opt['version']!=2 or type(opt['shiny']) is not bool or type(opt['duplicates']) is not bool:raise ValueError('Standard lab option format')
    if len(rom)!=0x1000000 or rom[0xbc]!=1 or rom[0x100:0x104]!=P(5):raise ValueError('Standard lab ROM profile')
    if hashlib.sha256(code).hexdigest()!=SHA or len(code)!=2584 or code[0x54:0x56]!=b"\0\0":raise ValueError('Standard lab payload identity')
    if hashlib.sha256(rom[0x254e26:0x254e26+822]).hexdigest()!="c929fdf33e28cd9a7ffd9b7c2c8d1b321d1a0fe9881e7f8ab79b231b768246b1":raise ValueError("national table signature")
    # Alpha's network hook must see an empty enabled mask; it must never write the capture ledger.
    checks={START:START_OLD,BALL:BALL_OLD,PAYLOAD:b'\xff'*len(code),0xf03000:b'CNZ1'+bytes(476),0x9d410:bytes.fromhex('30b50004040c09040d0c201c01f0fefb'),0x7024c:bytes.fromhex('004b18475511f008'),0x18c:P(0x3e00),0xe3228:bytes.fromhex("30b50b48c18d0122101c084000282ed0"),0xe38f8:P(0x080e3229),0x252c90:P(0x08016c9d),0x16c9c:bytes.fromhex("0d4a0e490e4800784018007810700d48002101800c480180"),0x16ce8:P(0x02039c3c)}
    # SaveBlock1 size is stored at 0x18c by alpha SAVE_CHANGES, not a guessed allocation.
    for i in range(1,13):checks[0x3e74b8+44*i+36]=P(0x08f00001)
    for off,b in checks.items():
        if rom[off:off+len(b)]!=b:raise ValueError('Standard lab signature '+hex(off))
    out=bytearray(rom)
    out[PAYLOAD:PAYLOAD+len(code)]=code;out[PAYLOAD+0x54]=int(opt['shiny']);out[PAYLOAD+0x55]=int(opt['duplicates'])
    for off,target in [(START,0x08f04001),(BALL,0x08f04025),(0xe3228,0x08f04069)]:out[off:off+8]=bytes.fromhex('004b1847')+P(target)
    return bytes(out)
