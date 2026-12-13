"""Diagnostic ABI; exact bytes, fresh snapshot, state published last.
Not safe to publish from a running production client. The native fingerprint
is a stale-data detector (FNV-1a), not cryptographic authentication.
"""
import struct
from .candidate_waiting import inspect_mon,QueueError
from .candidate_waiting_witness import Sample,canonical,sha
from dataclasses import replace
from pathlib import Path
import re
# Exact original species-to-national mapping, same table used by owned_families.c.
DEX=(0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44, 45, 46, 47, 48, 49, 50, 51, 52, 53, 54, 55, 56, 57, 58, 59, 60, 61, 62, 63, 64, 65, 66, 67, 68, 69, 70, 71, 72, 73, 74, 75, 76, 77, 78, 79, 80, 81, 82, 83, 84, 85, 86, 87, 88, 89, 90, 91, 92, 93, 94, 95, 96, 97, 98, 99, 100, 101, 102, 103, 104, 105, 106, 107, 108, 109, 110, 111, 112, 113, 114, 115, 116, 117, 118, 119, 120, 121, 122, 123, 124, 125, 126, 127, 128, 129, 130, 131, 132, 133, 134, 135, 136, 137, 138, 139, 140, 141, 142, 143, 144, 145, 146, 147, 148, 149, 150, 151, 152, 153, 154, 155, 156, 157, 158, 159, 160, 161, 162, 163, 164, 165, 166, 167, 168, 169, 170, 171, 172, 173, 174, 175, 176, 177, 178, 179, 180, 181, 182, 183, 184, 185, 186, 187, 188, 189, 190, 191, 192, 193, 194, 195, 196, 197, 198, 199, 200, 201, 202, 203, 204, 205, 206, 207, 208, 209, 210, 211, 212, 213, 214, 215, 216, 217, 218, 219, 220, 221, 222, 223, 224, 225, 226, 227, 228, 229, 230, 231, 232, 233, 234, 235, 236, 237, 238, 239, 240, 241, 242, 243, 244, 245, 246, 247, 248, 249, 250, 251, 277, 278, 279, 280, 281, 282, 283, 284, 285, 286, 287, 288, 289, 290, 291, 292, 293, 294, 295, 296, 297, 298, 299, 300, 304, 305, 309, 310, 392, 393, 394, 311, 312, 306, 307, 364, 365, 366, 301, 302, 303, 370, 371, 372, 335, 336, 350, 320, 315, 316, 322, 355, 382, 383, 384, 356, 357, 337, 338, 353, 354, 386, 387, 363, 367, 368, 330, 331, 313, 314, 339, 340, 321, 351, 352, 308, 332, 333, 334, 344, 345, 358, 359, 380, 379, 348, 349, 323, 324, 326, 327, 318, 319, 388, 389, 390, 391, 328, 329, 385, 317, 377, 378, 361, 362, 369, 411, 376, 360, 346, 347, 341, 342, 343, 373, 374, 375, 381, 325, 395, 396, 397, 398, 399, 400, 401, 402, 403, 407, 408, 404, 405, 406, 409, 410)
assert len(DEX)==387 and len(set(DEX))==387
from .candidate_waiting_storage import plan
RAM=0x0201be00
MAGIC=0x3151574e

def fnv(data,h=2166136261):
 for b in data:h=((h^b)*16777619)&0xffffffff
 return h

def fingerprint(s):
 return fnv(s.party+s.pc+s.sb1[0x290:0x8bc]+s.sb2[:14]+s.sb2[0x2c:0x94]+s.sb1[0x3168:0x31a8]+s.sb2[0xf2c:0xf30]+s.sb1[0x31d0:0x32ec]+s.sb1[0x3d18:0x3da4]+s.sb1[0x3de8:0x3e00]+bytes([s.count]))

def request(s,mon):
 info=inspect_mon(mon)
 if info['held']>=450 or info['egg'] or not 1<=info['level']<=100 or s.mailbox!=bytes(6) or s.overworld!=1:raise QueueError('not an eligible isolated release')
 dest=plan(s.party,s.count,s.pc,incoming=mon)
 if dest.kind=='full':raise QueueError('no free slot')
 # Native additionally checks all three daycare identities.
 for off in (0x31d0,0x325c,0x3d18):
  b=s.sb1[off:off+80]
  if b[19]&7 and inspect_mon(b+bytes(20))['pid_ot']==info['pid_ot']:raise QueueError('already in daycare')
 kind=1 if dest.kind=='party' else 2
 body=struct.pack('<IIHBBBBHI',MAGIC,s.generation,s.index,s.count,kind,255 if kind==1 else dest.box,dest.slot,0,fingerprint(s))+mon
 assert len(body)==120
 return bytes(4)+body+struct.pack('<I',fnv(body)),dest

def project(s,mon):
 _,d=request(s,mon);party=s.party;pc=s.pc;count=s.count;sb=bytearray(s.sb1)
 if d.kind=='party':
  at=d.slot*100;party=party[:at]+mon+party[at+100:];count+=1
 else:
  at=4+80*(d.box*30+d.slot);pc=pc[:at]+mon[:80]+pc[at+80:]
 sb[0x34]=count;sb[0x38:0x290]=party
 # Native call on pinned seed (no reward table entries): set both bitfields.
 sb2=bytearray(s.sb2);national=DEX.index(inspect_mon(mon)['species']);i,bit=divmod(national-1,8)
 for off in (0x2c,0x60):sb2[off+i]|=1<<bit
 return replace(s,party=party,pc=pc,count=count,sb1=bytes(sb),sb2=bytes(sb2)),d
