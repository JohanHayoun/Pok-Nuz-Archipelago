"""Copy a Gen3 FRLG save and set its continue-game warp (disposable test fixture)."""
import struct,sys
src,dst,group,num,x,y=sys.argv[1],sys.argv[2],*map(int,sys.argv[3:7])
b=bytearray(open(src,'rb').read());assert len(b) in (131072,131088)
SEC=0x1000
def csum(d):
    s=sum(struct.unpack('<%dI'%(len(d)//4),d))&0xffffffff
    return ((s>>16)+(s&0xffff))&0xffff
def slot_counter(k):return struct.unpack_from('<I',b,k*14*SEC+0xffc)[0]
k=max((0,1),key=lambda k:(struct.unpack_from('<I',b,k*14*SEC+0xff8)[0]==0x08012025,slot_counter(k)))
def sector(sid):
    for i in range(14):
        off=(k*14+i)*SEC
        if struct.unpack_from('<H',b,off+0xff4)[0]==sid:return off
    raise SystemExit('sector %d missing'%sid)
def size(off):
    stored=struct.unpack_from('<H',b,off+0xff6)[0]
    for n in range(4,0xf84,4):
        if csum(bytes(b[off:off+n]))==stored and all(v==0 for v in b[off+n:off+0xf80]) or (n==0xf80 and csum(bytes(b[off:off+n]))==stored):return n
    raise SystemExit('size?')
o1=sector(1);n1=size(o1);o0=sector(0);n0=size(o0)
print('slot',k,'sb1 loc',struct.unpack_from('<HHBB',b,o1),'sizes',hex(n0),hex(n1))
struct.pack_into('<BBbBhh',b,o1+12,group,num,-1,0,x,y);struct.pack_into('<H',b,o1+0xff6,csum(bytes(b[o1:o1+n1])))
b[o0+9]|=1;struct.pack_into('<H',b,o0+0xff6,csum(bytes(b[o0:o0+n0])))
money_key=None
open(dst,'wb').write(b);print('written',dst)
