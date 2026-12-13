"""Apply prelinked seed-dependent native additions after normal alpha patch steps."""
import hashlib,json,struct
from .candidate_native_patch import patch_guard,patch_trace,patch_native_lifecycle
from .candidate_milestones import export as milestone_export
from .candidate_physical import export as physical_export
from .candidate_materialize import materialize
def digest(b):return hashlib.sha256(b).hexdigest()
def apply_embedded(rom,blob,options):
    rom=bytes(rom);opt=json.loads(options)
    if type(opt['duplicates']) is not bool:raise ValueError('duplicates')
    tag=int(digest(rom)[:8],16);catalog=milestone_export(rom);physical=physical_export(rom,catalog)
    restrict=opt.get('exp_restrict',False)
    if type(restrict) is not bool:raise ValueError('EXP fixture option')
    from .candidate_materialize_exp import materialize as materializer
    from .candidate_physical_full import export as full_export
    physical=full_export(rom,catalog)
    capture=opt.get('capture_lab',False)
    if type(capture) is not bool:raise ValueError('capture lab option')
    # Both profiles share the exact gift hook ABI. Only capture script changes
    # are conditional, so disabling Shiny does not permit wild captures.
    from .candidate_materialize_capture import materialize as materializer
    code,names=materializer(catalog,physical,tag,opt['duplicates'])
    # C242: diagnostic sector trace overwrites the live rotation FIFO; retain the native guard only.
    out=bytearray(patch_guard(patch_native_lifecycle(rom)))
    for start,end,old,new in ((0xf17e10,0xf17e70,0x08f14241,'nz_common_native_new'),(0xf17e70,0xf17f00,0x08f1415d,'nz_common_native_load'),(0xf19000,0xf19800,0x08f1408d,'nz_common_native_save')):
        pat=struct.pack('<I',old);b=out[start:end];assert b.count(pat)==1;off=start+b.index(pat);out[off:off+4]=struct.pack('<I',names[new]|1)
    for start,old,new in ((0x41680,'004b18478542f108','nz_gift_hook'),(0xf01154,'f0b503af83b03d48','nz_ap_gate_hook'),(0xf011ec,'1b482d1870880028','nz_dynamic_hook'),(0x56630,'0a4b0b4802685068','nz_probe_hook')):
        assert out[start:start+8]==bytes.fromhex(old);out[start:start+8]=bytes.fromhex('004b1847')+struct.pack('<I',names[new]|1)
    if len(rom)!=0x1000000 or not 0<len(code)<0xe000 or len(blob)!=4064 or blob[:8]!=b'NZP2M\x004\x00':raise ValueError('candidate dimensions')
    out.extend(b'\xff'*0x1000000);out[0x1020000:0x1020000+len(code)]=code;out[0x102e000:0x102e000+len(blob)]=blob
    if restrict:
        from .candidate_exp_patch import patch_exp
        out=patch_exp(out,names)
    if capture:
        from .candidate_capture_patch import patch_capture
        out=patch_capture(out,names)
    from .candidate_daycare import lock_daycare
    from .candidate_native_gifts import patch_native_gifts
    out=patch_native_gifts(lock_daycare(bytes(out)))
    from .candidate_gift_nickname import patch_nickname,NATIVE
    from .candidate_special_capture import patch_special
    from .candidate_safari import patch_safari
    from .candidate_safari_menu import patch as patch_menu
    from .candidate_fixed_common import patch as patch_fixed
    from .candidate_capacity_common import patch as patch_capacity
    from .candidate_resources import resource
    out = patch_fixed(patch_menu(patch_safari(patch_special(patch_nickname(out,NATIVE),capture),capture),capture),capture)
    from .candidate_capacity_script_gift import patch as patch_script_gift
    out = patch_capacity(out, resource("candidate_assets/integration_beta_capacity_common/shop.bin"), resource("candidate_assets/integration_beta_capacity_common/ap.bin"))
    from .candidate_rotation_notice import patch as patch_notice
    out = patch_script_gift(out, resource("candidate_assets/integration_beta_capacity_script_gift/gift.bin"))
    out = patch_notice(out, resource("candidate_assets/integration_beta_native_rotation_notice/native.bin"))
    from .candidate_reservation_native import patch as patch_reservation
    out = patch_reservation(out, resource("candidate_assets/integration_beta_reservation_native/native.bin"))
    return patch_split(out,True)

# Experimental C13; invoked only by the existing active Turn-Over procedure.
import hashlib,struct
SPLIT_SIGNATURES = [(869148, 366, '41bbcd1104f5877b4cd6d9016ffa55145615ffb8f9454f5babc84574b62f76d3'), (257868, 32, '572e304898d83665e271a20bb8c697f4aabccae8b509f8943549062108f4a7f6'), (268200, 32, 'dc41788add9267c59b24589b5a2ffe26408490a84ad55f87e60266dbd11ada5b'), (16918468, 32, '1e359424e57c870fb44282c3dfb7a92a145a16f858280d2aa56eb2eb57773b74'), (16915548, 32, '00c55a5f5035425f20c9b871c78482bd9d6d1891e7cdc080755d8ece66a9838d'), (17015652, 32, '6c8092ba2948678aa1210decbc197fcef21ad28623f4a829be6481c07fceaeda'), (16925016, 32, '7c431750f8ca2fe7068c43a878013557db20bd08d4c011ccf2ee4682a8d61040'), (16921876, 32, '87370bf0027252be2724d0743f3778fe46a4b2b34576626205736c9a83582e5b'), (16925332, 32, 'ace0199775945f6b66e8a8bac4709028164c18903d0ed95cf2d5f9886fb6c405'), (17015684, 32, 'ab5d29663671d7428f2596224aaf8882d03a6ce536a20fcb6ad027aaa1641ef0')]
SPLIT_CODE = bytes.fromhex('10b500f065f8002803d010bc01bc034b184710bc01bc024b1847000029440d0887440d08f0b503af89b0009100251f2101260400cc4034406b00e518224c9c4201d2224bed18491e4b1cf2d331040191491c0491002103911f21029133000692079005950499089359434140029a03980b00d340334045005819ac4201d2134bc018521e531cf3d3059da842069a0798089b0fd10024002a09d0009d08cd8b4203d0641ca242f9d109e00798089b9442054c04d05b1c01998b42d3d10100080009b0f0bc02bc084757020000a8fdfffff0b503afffb0e4b00400af4802780026e2960623e193e096df96de960420c043911f814232d364210d005543a7482818a0422bd10c910d930e92e2a9a44a200000f05ef941424141972040000b90421ce2980a92801a421e9041084301280fd0dfa8dea99b4a00f04bf99b49884207d19a4800689a4a904202d1086800280cd0002630002654401c6428fbd13000fe1f053eb546f0bc02bc08479248924900f030f90028ecd00120039000204b21c900864e325c48ab1a54401c8842f9d148a8401900210a008154521c642afbd1de99012048aa1cab854d00f014f90028cfd023786278a178e578207909906079a6790796e67908960e9e002ec1d01202d218090451182a0689180491000209994018079909044018089909064018089000210a00099148ab5b181d795879000240199d792d044019db791b06c018089b98422cd148ab0693585c07905b1858780002079e8619987800043618d87800063018079009988000059029a8079d059e85510698405c5d782d0228189d782d044019db781b06c018099b5b1c0993049b984204d10d9806280d9200d071e76431521c0e989042bed10d98062800d168e70d980c99414348a84018e2a9454a00f0a0f8e2990b9a891a4a1e91410028039800d00800002800d053e729a9049d2800099afff7b8fe0d90a84200d149e70021625c2fab5a54491c6429f9d100210d9a2fab5a54491c120a0429f9d120210322d0432fab5d5c5b185e78360275199e783604ad19de783606ad19049a55400d9a554006009a191571721c2d0ab24294466646f7d20a1d4c2994466146e1d3e0a80190e1a800901ca848a92faa0fab244d00f051f8002800d10be7e098411e8841e1990e9a914200d103900398002800d0ffe600202fa9095c2154401c6428f9d11949200000f036f8de990c48009001261caa0fab154d300000f02df8002800d1e7e6124800f028f80c4b2033002109480a9a00f022f8e2e6c0463d40020298420202c52702095d1c020900be010280be010255545a4ed0bf010265a3030959410209153502094def030895420209a917040810470847284700471847000024fcff7f01000000f6ffff7f01000000')
def patch_split(rom,enabled):
    if type(enabled) is not bool: raise ValueError('split option')
    if not enabled: return rom
    if len(rom)!=0x2000000 or rom[0x103e000:0x103f000]!=b'\xff'*0x1000: raise ValueError('split layout')
    for off,n,digest in SPLIT_SIGNATURES:
        if hashlib.sha256(rom[off:off+n]).hexdigest()!=digest: raise ValueError('split ABI signature %x'%off)
    out=bytearray(rom)
    out[0xd4420:0xd4428]=bytes.fromhex('004b1847')+struct.pack('<I',0x0903e001)
    out[0x103e000:0x103e000+len(SPLIT_CODE)]=SPLIT_CODE
    return bytes(out)
