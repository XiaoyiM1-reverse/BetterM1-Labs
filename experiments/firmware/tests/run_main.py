"""Offline ARM926 smoke test. Requires Unicorn 2.x and GNU Arm nm."""
import struct
import json
import hashlib
import subprocess
import sys
from pathlib import Path
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_PROT_READ, UC_PROT_EXEC
from unicorn.arm_const import UC_CPU_ARM_926, UC_ARM_REG_SP, UC_ARM_REG_PC, UC_ARM_REG_CPSR
from check_elf import check

def run(path, loader=None, output=None, disk=None):
    data = path.read_bytes()
    check(data)
    records=[]
    slot = None
    if loader:
        import zlib
        crc = zlib.crc32(data)
        source = disk or path
        rejected = subprocess.run([loader,source,f'{crc^1:08x}'],capture_output=True)
        assert rejected.returncode==5 and not rejected.stdout and b'stage=' in rejected.stderr
        slot = subprocess.check_output([loader,source,f'{crc:08x}'])
        assert len(slot)==20480
        print('YILoader: rejected bad CRC; staged',len(slot),'bytes; CRC32',hex(crc))
    lines = subprocess.check_output(['arm-none-eabi-nm', '--defined-only', path], text=True)
    sy = {a[2]: int(a[0],16) for line in lines.splitlines() if len(a:=line.split()) == 3}
    for fault in (0, 1, 4, 5):
        cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
        cpu.ctl_set_cpu_model(UC_CPU_ARM_926)
        cpu.mem_map(0, len(slot) if slot else (sy['__stack_top']+4095)&~4095)
        if slot: cpu.mem_write(0,slot)
        for i in range(2):
            _,off,addr,_,size,mem,_,_ = struct.unpack_from('<8I',data,struct.unpack_from('<I',data,28)[0]+32*i)
            expected=data[off:off+size]+bytes(mem-size)
            if slot: assert slot[addr:addr+mem]==expected
            else: cpu.mem_write(addr,expected)
        if fault & 4: cpu.mem_write(sy['firmware_version'],b'?')
        cpu.mem_protect(0,addr,UC_PROT_READ|UC_PROT_EXEC)
        if not slot: cpu.mem_write(sy['__bss_start'],b'\xa5'*(sy['__bss_end']-sy['__bss_start']))
        assert sy['__stack_guard']+32 == sy['__stack_bottom'] == sy['__stack_top']-4096
        cpu.mem_write(sy['__stack_guard'],b'\x55'*32)
        if fault & 1: cpu.mem_write(sy['data_cookie'],bytes(4))
        cpu.reg_write(UC_ARM_REG_CPSR,0x13)
        def word(key): return int.from_bytes(cpu.mem_read(sy[key],4),'little')
        last = 0
        state = 0x314d4244
        events = [(0,1,0,0 if fault & 1 else state),(0,2,int(bool(fault)),fault)]
        def trace():
            raw=cpu.mem_read(sy['main_trace'],1560)
            idx,count,lost=struct.unpack_from('<III',raw,1548)
            assert (idx,count,lost)==(len(events)%128,min(128,len(events)),max(0,len(events)-128))
            actual=[struct.unpack_from('<IHHI',raw,12*((idx-count+k)%128)) for k in range(count)]
            assert actual==events[-128:]
            assert struct.unpack_from('<IHHI',raw,1536)==(events[1] if fault else (0,0,0,0))
            records.append(dict(injected=fault,stage=word('boot_stage'),heartbeat=word('main_heartbeat'),events=actual))
        for i in range(10):
            cpu.emu_start(cpu.reg_read(UC_ARM_REG_PC),sy['halt'],count=100000)
            assert cpu.reg_read(UC_ARM_REG_CPSR)&255 == 0xd3
            assert sy['__stack_bottom'] <= cpu.reg_read(UC_ARM_REG_SP) <= sy['__stack_top']
            assert cpu.mem_read(sy['__stack_guard'],32)==b'\xa6'*32
            assert not any(cpu.mem_read(sy['fault_record'],16))
            if fault:
                assert cpu.reg_read(UC_ARM_REG_PC)==sy['halt'] and word('boot_errors')==fault
                assert word('boot_stage')==3 and not word('boot_marker') and not word('main_heartbeat')
                trace()
                print(f'self-test: halt, errors={fault}, heartbeat=0');break
            assert word('boot_stage')==2 and word('boot_marker')==1 and not word('boot_errors')
            seq=word('main_seq')
            if seq & 1:
                for _ in range(512):
                    cpu.emu_start(cpu.reg_read(UC_ARM_REG_PC),sy['halt'],count=1)
                    seq=word('main_seq')
                    if not seq & 1: break
                assert not seq & 1, 'publication did not complete'
            n = word('main_heartbeat')
            assert seq == 2*n and last < n <= (i+1)*100000
            for epoch in range(last+1,n+1):
                for _ in range(256): state=(1664525*state+1013904223)&0xffffffff
                if epoch==1 or not epoch%16: events.append((epoch,3,0,state))
            assert word('main_digest') == state and word('main_seq') == seq
            last=n
            trace()
        if not fault:
            assert last and i==9 and cpu.reg_read(UC_ARM_REG_PC)!=sy['halt']
            print('10 windows, 1000000 instructions; last verified epoch:',last,'digest:',hex(state))
    if output:
        Path(output).write_text(json.dumps(dict(model='ARM926 Unicorn',staged=bool(loader),
            sha256=hashlib.sha256(data).hexdigest(),samples=records),indent=2),encoding='utf8')

if __name__=='__main__':
    if not __debug__: raise SystemExit('enable assertions')
    run(Path(sys.argv[1]),Path(sys.argv[2]).resolve() if len(sys.argv)>2 else None,
        sys.argv[3] if len(sys.argv)>3 else None)
