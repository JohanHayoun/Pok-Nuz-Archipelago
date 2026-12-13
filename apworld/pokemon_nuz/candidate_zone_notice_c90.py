import struct
C=0xf44000; S=0xf50000; LANG=0xf44ff0
def patch(rom,code,lang,battle_addr,old,data,heap_sites):
 if lang not in (0,1):raise ValueError('language')
 if not any(rom[0xf03004:0xf0300e]):return rom
 if rom[C:C+len(old)]!=old or rom[0xf40100:0xf40108]!=bytes.fromhex('004b18470140f408'):raise ValueError('C75 dispatcher ABI')
 if rom[C+len(old):LANG+1]!=b'\xff'*(LANG+1-C-len(old)) or len(code)>LANG-C or rom[S:S+len(data)]!=b'\xff'*len(data):raise ValueError('occupied')
 for s in heap_sites:
  o=int(s['patch_offset'],16)
  if rom[o:o+2]!=bytes.fromhex(s['new']):raise ValueError('heap ABI')
 if rom[0x821e8:0x821f0]!=bytes.fromhex('004b18470100f408'):raise ValueError('battle ABI')
 out=bytearray(rom);out[0x821e8:0x821f0]=bytes.fromhex('004b1847')+struct.pack('<I',battle_addr['battle_snapshot_entry']|1)
 o=0x708f0;n='flag_set_entry';sig='10b50004040c201c'
 if rom[o:o+8]!=bytes.fromhex(sig):raise ValueError(n+' ABI')
 out[o:o+8]=bytes.fromhex('004b1847')+struct.pack('<I',battle_addr[n]|1)
 # OFF profile only, never silently patch the different Turn-Over ON reset.
 if len(rom)==0x1000000:
  o=0x2bb8;n='heap_reset_off';sig='004b18475580f108'
  if rom[o:o+8]!=bytes.fromhex(sig):raise ValueError(n+' ABI')
  out[o:o+8]=bytes.fromhex('004b1847')+struct.pack('<I',battle_addr[n]|1)
 out[C:C+len(code)]=code;out[LANG]=lang;out[S:S+len(data)]=data;return bytes(out)
