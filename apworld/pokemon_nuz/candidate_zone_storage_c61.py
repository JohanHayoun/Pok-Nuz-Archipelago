"""Experimental C61 AP final-stage storage ABI. Only exact audited executable windows.
Not ROM authentication; caller is the official Nuz patch pipeline. No player save edits.
Do not use with C52 saves outside the disposable laboratory.
"""
import hashlib
BASE_EDITS=((315312, b'\xf3 \x00\x01\x81F', b'\xf4 \x00\x01\x81F'),
 (315484, b'0\x0f\x00\x02', b'@\x0f\x00\x02'),
 (315496, b'0M\x00\x02', b'@M\x00\x02'),
 (4349484, b'\x00\x000\x0f', b'\x00\x00@\x0f'))
GUARD_EDITS=((15815008, b'\xf3!', b'\xf4!'),
 (15815040, b'P5', b'@5'),
 (15815144, b'0\x0f\x00\x02', b'@\x0f\x00\x02'),
 (15815486, b'\xf3 ', b'\xf4 '),
 (15816572, b'0\x0f\x00\x02', b'@\x0f\x00\x02'),
 (15816580, b'\xd0\xb2\xff\xfd', b'\xc0\xb2\xff\xfd'),
 (15818654, b'\xf3 ', b'\xf4 '),
 (16923468, b'\xf3!', b'\xf4!'),
 (16923500, b'P5', b'@5'),
 (16923604, b'0\x0f\x00\x02', b'@\x0f\x00\x02'),
 (16923946, b'\xf3 ', b'\xf4 '),
 (16925004, b'0\x0f\x00\x02', b'@\x0f\x00\x02'),
 (16925012, b'\xd0\xb2\xff\xfd', b'\xc0\xb2\xff\xfd'),
 (16928158, b'\xf3 ', b'\xf4 '))
BASE_WINDOWS=((315156, 352, '60969deaedd89ee70cdf733cd27ef65751b71f9061e58bef5fbead3d96ed523f'),
 (4349484, 56, 'ba285d275b1960dfbea6658fe279d93548904c3450ed1949e4ca446d9edd787f'))
GUARD_WINDOWS=((15815000, 18, '851deb021691b10668168361b873caa94f3c2f1ada38d935b7c50fc5d1ee8254'),
 (15815032, 18, '2c140eb758d0cd6b36e64f21bd06e96737664cc6065e9e8113b1427572316a48'),
 (15815136, 20, 'ec578ea9c1d60317227d327876307d8e202f6022b3280d530c599bd2cc53b06c'),
 (15815478, 18, '934559746e9be89f9e33b8a3f33628a5e93717820b898fe152f7f0d18151d127'),
 (15816564, 20, 'ac7140cf7c43e279a92bf635f9750fbc186b82583c403bb3672d99494af5c089'),
 (15816572, 20, '4a9f0293df70623c9f114595aa80dd28285adb44d202bc50b70a99be1aa6607b'),
 (15818646, 18, '92fae0f2e9038bca50aa574b1a9ff60e732eb21c484d02ba8ff6669d4b40a742'),
 (16923460, 18, '851deb021691b10668168361b873caa94f3c2f1ada38d935b7c50fc5d1ee8254'),
 (16923492, 18, '2c140eb758d0cd6b36e64f21bd06e96737664cc6065e9e8113b1427572316a48'),
 (16923596, 20, 'e9309e19b465a764569bf79d993b53371583a890eb28902119e086ac4e46a0d4'),
 (16923938, 18, '934559746e9be89f9e33b8a3f33628a5e93717820b898fe152f7f0d18151d127'),
 (16924996, 20, '36fbf978e805af1c93cb98a08f96bf80d9110bbd2522866587b46f0d82910465'),
 (16925004, 20, '4a9f0293df70623c9f114595aa80dd28285adb44d202bc50b70a99be1aa6607b'),
 (16928150, 18, '92fae0f2e9038bca50aa574b1a9ff60e732eb21c484d02ba8ff6669d4b40a742'))

MARKER_ON=bytes.fromhex('01000000010000000200000000be0102')
MARKER_OFF=b'\xff'*16

def patch(rom,mode):
    if mode not in ('on','off') or type(rom) is not bytes:
        raise ValueError('unsupported C61 input')
    on=mode=='on'
    if len(rom)!=(0x2000000 if on else 0x1000000) or rom[0xac:0xb0]!=b'BPGE' or rom[0xbc]!=1 or rom[0xf17e00:0xf17e10]!=(MARKER_ON if on else MARKER_OFF):
        raise ValueError('C61: incompatible game/profile')
    for o,n,h in BASE_WINDOWS+(GUARD_WINDOWS if on else ()):
        if hashlib.sha256(rom[o:o+n]).hexdigest()!=h:raise ValueError('C61: incompatible native window %x'%o)
    edits=BASE_EDITS+(GUARD_EDITS if on else ())
    for o,old,new in edits:
        if rom[o:o+len(old)]!=old or len(old)!=len(new):raise ValueError('C61: incompatible native edit %x'%o)
    out=bytearray(rom)
    for o,old,new in edits:out[o:o+len(old)]=new
    return bytes(out)
