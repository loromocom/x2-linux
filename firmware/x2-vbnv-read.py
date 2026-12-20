#!/usr/bin/env python3
# x2-vbnv-read.py: read the firmware flash map, the vboot settings (RW_NVRAM)
# and the GBB flags. Reads only.
# Run as root on the tablet. The flash (/dev/mtd0) is read in 4 KB pieces:
# one large read times out in this kernel's qcom_qspi driver.
# See log.md, 20 Dec 2026, "Write protection without opening the tablet".
import struct,sys
f=open('/dev/mtd0ro','rb',buffering=0)
d=b''
while True:
    c=f.read(4096)
    if not c: break
    d+=c
i=-1
while True:
    i=d.find(b'__FMAP__',i+1)
    if i<0: sys.exit('no fmap')
    if d[i+8]==1 and struct.unpack('<I',d[i+18:i+22])[0]==len(d): break
ver=d[i+8:i+10]; base,size=struct.unpack('<QI',d[i+10:i+22]); name=d[i+22:i+54].split(b'\0')[0]; n=struct.unpack('<H',d[i+54:i+56])[0]
print('flash bytes',len(d),'fmap at',hex(i),name.decode(),'areas',n)
areas={}
for k in range(n):
    o=i+56+k*42
    off,sz=struct.unpack('<II',d[o:o+8]); nm=d[o+8:o+40].split(b'\0')[0].decode(); fl=struct.unpack('<H',d[o+40:o+42])[0]
    areas[nm]=(off,sz)
    if nm in('WP_RO','RO_SECTION','GBB','RW_NVRAM','RW_VPD','RW_SECTION_A','RW_ELOG','RW_SHARED','RW_LEGACY'): print('%-14s off 0x%06x size 0x%06x flags %x'%(nm,off,sz,fl))
off,sz=areas['RW_NVRAM']; r=d[off:off+sz]
slots=[r[j:j+16] for j in range(0,sz,16)]
used=[j for j,s in enumerate(slots) if s!=b'\xff'*16]
print('nvram slots',len(slots),'used',len(used),'last',used[-1] if used else None)
def crc8(b):
    c=0
    for x in b:
        c^=x<<8
        for _ in range(8):
            if c&0x8000: c^=0x1070<<3
            c<<=1
    return (c>>8)&0xff
for j in used[-3:]:
    s=slots[j]; print(j,s.hex(),'crc ok' if crc8(s[:15])==s[15] else 'crc BAD')
s=slots[used[-1]]
print('header 0x%02x dev byte 0x%02x: dev_boot_usb=%d legacy=%d signed_only=%d'%(s[0],s[4],s[4]&1,(s[4]>>1)&1,(s[4]>>2)&1))
g=areas['GBB'][0]
if d[g:g+4]==b'$GBB': print('GBB flags 0x%08x'%struct.unpack('<I',d[g+12:g+16])[0])
