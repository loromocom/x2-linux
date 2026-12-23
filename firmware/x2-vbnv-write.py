#!/usr/bin/env python3
# x2-vbnv-write.py backup FILE | rehearse | set-usb | try-a | stay-a [--dry-run]
#   backup FILE  save the whole flash (read twice, compared) to FILE
#   rehearse     append a copy of the current vboot settings record
#   set-usb      append a record with dev_boot_usb=1
#   try-a        firmware slot A for the next five starts; after them the
#                firmware goes back to B by itself, and at once if A fails
#   stay-a       run while A is in use, within those five: stay on A
#   --dry-run    show the record, write nothing
# Writes 16 bytes to the next empty slot of RW_NVRAM and reads them back.
# Tests, on a copy of the flash in a file (X2_FLASH): test_x2_vbnv_write.py.
# stay-a leaves the result at "unknown", as every other start here has it:
# "success" could let the firmware raise the version kept in the security chip
# and shut slot B out; "trying" with no tries left would send it back to B.
# Run as root on the tablet. The flash (/dev/mtd0) is read in 4 KB pieces:
# one large read times out in this kernel's qcom_qspi driver.
# See log.md, 20 Dec 2026, "Write protection without opening the tablet".
import os,sys,hashlib,struct,subprocess
OFF,SZ=0x408000,0x4000
RO,RW=[os.environ['X2_FLASH']]*2 if 'X2_FLASH' in os.environ else ['/dev/mtd0ro','/dev/mtd0']
MODES=('rehearse','set-usb','try-a','stay-a')
def rd(path,off,n):
    fd=os.open(path,os.O_RDONLY); out=b''
    try:
        while len(out)<n:
            c=os.pread(fd,min(4096,n-len(out)),off+len(out))
            if not c: break
            out+=c
    finally: os.close(fd)
    return out
def crc8(b):
    c=0
    for x in b:
        c^=x<<8
        for _ in range(8):
            if c&0x8000: c^=0x1070<<3
            c<<=1
    return (c>>8)&0xff
def record(mode,cur):
    # Byte 1: tries left in bits 0-3. Byte 7: result of this start in bits 0-1,
    # slot in use in bit 2, slot to start next in bit 3 (0 = A).
    # vboot: firmware/2lib/include/2nvstorage_fields.h
    b=bytearray(cur[:15]); in_a=not b[7]&4
    if mode=='set-usb': b[4]|=1
    elif mode=='try-a':
        if in_a: sys.exit('slot A is in use already, stop')
        b[1]=b[1]&0xf0|5; b[7]&=~8
    elif mode=='stay-a':
        if not in_a: sys.exit('slot A is not in use, stop')
        b[1]&=0xf0; b[7]&=~0xb
    return bytes(b)+bytes([crc8(b)])
args=sys.argv[1:]; mode=args[0] if args else ''
if not (mode=='backup' and len(args)==2 or mode in MODES and args[1:] in ([],['--dry-run'])):
    sys.exit('usage: x2-vbnv-write.py backup FILE | '+' | '.join(MODES)+' [--dry-run]')
if mode=='backup':
    dst=sys.argv[2]
    a=rd(RO,0,0x800000); b=rd(RO,0,0x800000)
    ha,hb=hashlib.sha256(a).hexdigest(),hashlib.sha256(b).hexdigest()
    print('read1',len(a),ha[:16]); print('read2',len(b),hb[:16])
    if ha!=hb or len(a)!=0x800000: sys.exit('READS DIFFER, nothing saved')
    fd=os.open(dst,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600); os.write(fd,a); os.close(fd)
    open(dst+'.sha256','w').write(ha+'\n'); print('saved',dst)
else:
    r=rd(RO,OFF,SZ); slots=[r[j:j+16] for j in range(0,SZ,16)]
    used=[j for j,s in enumerate(slots) if s!=b'\xff'*16]; last=used[-1]; nxt=last+1
    if used!=list(range(len(used))): sys.exit('slots not contiguous, stop')
    cur=slots[last]
    if crc8(cur[:15])!=cur[15]: sys.exit('current record crc bad, stop')
    if nxt>=len(slots) or slots[nxt]!=b'\xff'*16: sys.exit('next slot not blank, stop')
    rec=record(mode,cur)
    print('last slot',last,cur.hex(),'-> writing',rec.hex(),'to slot',nxt,'at',hex(OFF+nxt*16))
    if '--dry-run' in args: sys.exit(print('dry run: nothing written'))
    fd=os.open(RW,os.O_RDWR)
    try: n=os.pwrite(fd,rec,OFF+nxt*16)
    finally: os.close(fd)
    print('written bytes',n)
    r2=rd(RO,OFF,SZ)
    exp=r[:nxt*16]+rec+r[nxt*16+16:]
    print('slot now',r2[nxt*16:nxt*16+16].hex())
    print('READBACK OK: region equals expected' if r2==exp else 'READBACK MISMATCH')
