"""SLOT: paired, fixed, hosted 3.2-f2 image. No run-time ELF parser."""
import os, struct, subprocess, hashlib, zipfile, shutil
from pathlib import Path

here=Path(__file__).resolve().parent
fw=here.parent
out=fw/'build/slot'
out.mkdir(parents=True,exist_ok=True)
os.chdir(out)
os.environ.update(TEMP=str(out),TMP=str(out),TMPDIR=str(out))
sdk=fw.parents[2]/'BetterM1-SDK'
yl=fw.parents[2]/'YILoader'
labs=fw.parents[1]/'modules'
tiny=sdk/'third_party/tinyusb/src'
phy=sdk/'middleware/tinyusb/physical'
board=sdk/'bsp/usb/board/physical'
wire=yl/'transport/online'
frame=yl/'monitor/transport'
debug=labs/'debug02'
usb=labs/'usb_sdk'
incs=[sdk/x for x in ('bsp/include','core/include','services/trace/include','bsp/usb/board/include','bsp/usb/fotg210/include')]+[phy/'include',board/'include',wire,frame,yl/'loader/online',debug,out]
def run(tool,*args,save=None):
    with (open(save,'wb') if save else open(os.devnull,'wb')) as f:
        subprocess.run(['arm-none-eabi-'+tool,*args],stdout=f if save else None,check=True)
def link(name,script,src):
    elf=name+'.elf'
    run('gcc','-mcpu=arm926ej-s','-marm','-mfloat-abi=soft','-mno-unaligned-access','-std=c11','-Os','-ffreestanding','-fno-builtin','-fno-unwind-tables','-fno-asynchronous-unwind-tables','-ffunction-sections','-fdata-sections','-fno-common','-Wall','-Wextra','-Werror','-DBM_SLOT','-DYL_SINGLE_SLOT=1','-DCDC_PHYSICAL_VID=0xfffe','-DCDC_PHYSICAL_PID=0x0cdc',*['-I'+str(x) for x in incs],'-isystem',tiny,*src,'-nostartfiles','--specs=nano.specs','-static','-T',here/script,'-Wl,-z,max-page-size=4,-z,noexecstack,--gc-sections,--build-id=none,--no-undefined','-Wl,-Map,'+name+'.map','-o',elf)
    run('readelf','-hlSW',elf,save=name+'.readelf.txt')
    run('objdump','-d',elf,save=name+'.lst')
    run('nm','-n',elf,save=name+'.sym')
    run('size','-A',elf)
    return {a[2]:int(a[0],16) for line in Path(name+'.sym').read_text().splitlines() if len(a:=line.split())==3}
def require(ok):
    if not ok: raise ValueError('SLOT contract')
s=link('Firmware','slot.ld',[fw/'startup/reset.S',fw/'app/main.c',fw/'app/telemetry.c',sdk/'services/trace/src/trace.c',sdk/'bsp/timer/m1_timer.c'])
b=Path('Firmware.elf').read_bytes()
base=0x015de000
slot=bytearray(20480)
require(struct.unpack_from('<I',b,24)[0]==base==s['_start'] and struct.unpack_from('<HH',b,42)==(32,2))
for i,(va,off,limit,flags) in enumerate([(base,0,8192,5),(0x415e0000,8192,20480,6)]):
    t,pos,v,p,n,m,f,a=struct.unpack_from('<8I',b,struct.unpack_from('<I',b,28)[0]+32*i)
    require(t==1 and v==va and p==base+off and f==flags and 0<n<=m<=limit-off and pos+n<=len(b))
    slot[off:off+n]=b[pos:pos+n]
require(s['retained']+32==v+m and s['__stack_guard']+4128==s['retained'])
Path('slot.bin').write_bytes(slot)
fields=[s[x] for x in ('boot_marker','boot_stage','boot_errors')]+[s['boot_cp15']+4*i for i in range(3)]+[s[x] for x in ('main_heartbeat','main_digest','fault_record','retention_status')]
require(all(v<=x<v+m and x%4==0 for x in fields))
Path('fields.h').write_text('static volatile const uint32_t *const fields[]={'+','.join('(volatile const uint32_t*)'+hex(x) for x in fields)+'};\n')
src=[yl/'platform/hosted_f2/boot02_entry.S',labs/'single03/host.c',here/'fixed.S',here/'report.c',labs/'p1a_logger/f2.c',debug/'session.c',wire/'stream.c',frame/'yl_frame.c',usb/'board_adapter.c',usb/'report.c',board/'m1_usb_physical.c',sdk/'bsp/usb/fotg210/src/dcd_fotg210.c',phy/'m1_cdc.c',phy/'descriptors.c']
src.append(sdk/'services/trace/src/trace.c')
h=link('YILoader','host.ld',src+[tiny/x for x in ('tusb.c','common/tusb_fifo.c','device/usbd.c','class/cdc/cdc_device.c')])
run('objcopy','-O','binary','YILoader.elf','raw.bin')
raw=Path('raw.bin').read_bytes()
require(h['slot_entry']==base and h['_start']==0x015da020 and len(raw)==0x1a000 and raw[0x3fe0:0x8fe0]==slot)
w=[0x4c50314d,1,len(raw)+32,0xc15da000,0xc15da020,0,0x32662d32,0]
w[5]=(-sum(w)-sum(struct.unpack('<26624I',raw)))&0xffffffff
image=struct.pack('<8I',*w)+raw
require(sum(struct.unpack('<26632I',image))%2**32==0)
Path('M1PLUS.BIN').write_bytes(image)
shutil.copy(here/'sample.py',out)
files=['M1PLUS.BIN','sample.py']+[name+'.'+ext for name in ('Firmware','YILoader') for ext in ('elf','map','readelf.txt','lst','sym')]
checks=''.join(hashlib.sha256(Path(x).read_bytes()).hexdigest()+'  '+x+'\n' for x in files)
Path('SHA256SUMS').write_text(checks,encoding='ascii')
print(checks)
with zipfile.ZipFile('SLOT01.zip','w',zipfile.ZIP_DEFLATED) as z:
    for x in files+['SHA256SUMS']: z.write(x)
