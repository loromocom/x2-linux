#!/usr/bin/env python3
# x2-vbnv-write.py backup FILE | rehearse | set-usb
#   backup FILE  save the whole flash (read twice, compared) to FILE
#   rehearse     append a copy of the current vboot settings record
#   set-usb      append a record with dev_boot_usb=1
# Writes 16 bytes to the next empty slot of RW_NVRAM and reads them back.
# Run as root on the tablet. The flash (/dev/mtd0) is read in 4 KB pieces:
# one large read times out in this kernel's qcom_qspi driver.
# See log.md, 20 Dec 2026, "Write protection without opening the tablet".
import os,sys,hashlib,struct,subprocess
OFF,SZ=0x408000,0x4000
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
mode=sys.argv[1]
if mode=='backup':
    dst=sys.argv[2]
    a=rd('/dev/mtd0ro',0,0x800000); b=rd('/dev/mtd0ro',0,0x800000)
    ha,hb=hashlib.sha256(a).hexdigest(),hashlib.sha256(b).hexdigest()
    print('read1',len(a),ha[:16]); print('read2',len(b),hb[:16])
    if ha!=hb or len(a)!=0x800000: sys.exit('READS DIFFER, nothing saved')
    fd=os.open(dst,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600); os.write(fd,a); os.close(fd)
    open(dst+'.sha256','w').write(ha+'\n'); print('saved',dst)
elif mode in('rehearse','set-usb'):
    r=rd('/dev/mtd0ro',OFF,SZ); slots=[r[j:j+16] for j in range(0,SZ,16)]
    used=[j for j,s in enumerate(slots) if s!=b'\xff'*16]; last=used[-1]; nxt=last+1
    if used!=list(range(len(used))): sys.exit('slots not contiguous, stop')
    cur=slots[last]
    if crc8(cur[:15])!=cur[15]: sys.exit('current record crc bad, stop')
    if nxt>=len(slots) or slots[nxt]!=b'\xff'*16: sys.exit('next slot not blank, stop')
    rec=cur
    if mode=='set-usb':
        b=bytearray(cur[:15]); b[4]|=1; rec=bytes(b)+bytes([crc8(b)])
    print('last slot',last,cur.hex(),'-> writing',rec.hex(),'to slot',nxt,'at',hex(OFF+nxt*16))
    fd=os.open('/dev/mtd0',os.O_RDWR)
    try: n=os.pwrite(fd,rec,OFF+nxt*16)
    finally: os.close(fd)
    print('written bytes',n)
    r2=rd('/dev/mtd0ro',OFF,SZ)
    exp=r[:nxt*16]+rec+r[nxt*16+16:]
    print('slot now',r2[nxt*16:nxt*16+16].hex())
    print('READBACK OK: region equals expected' if r2==exp else 'READBACK MISMATCH')
