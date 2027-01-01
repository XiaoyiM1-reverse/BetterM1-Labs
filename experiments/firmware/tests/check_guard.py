"""Inject corruption into each owned guard word before main and during execution."""
import struct, subprocess, sys
from pathlib import Path
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM
from unicorn.arm_const import UC_CPU_ARM_926, UC_ARM_REG_PC, UC_ARM_REG_CPSR
from check_elf import check

def run(path):
    image=path.read_bytes()
    check(image)
    sy={a[2]:int(a[0],16) for line in subprocess.check_output(['arm-none-eabi-nm',path],text=True).splitlines() if len(a:=line.split())==3}
    for live in (False,True):
        for i in range(8):
            cpu=Uc(UC_ARCH_ARM,UC_MODE_ARM)
            cpu.ctl_set_cpu_model(UC_CPU_ARM_926)
            cpu.mem_map(0,20480)
            cpu.reg_write(UC_ARM_REG_CPSR,0x13)
            for j in range(2):
                _,off,addr,_,size,_,_,_=struct.unpack_from('<8I',image,struct.unpack_from('<I',image,28)[0]+j*32)
                cpu.mem_write(addr,image[off:off+size])
            def get(k): return int.from_bytes(cpu.mem_read(sy[k],4),'little')
            cpu.emu_start(0,sy['main'],count=100000)
            assert cpu.reg_read(UC_ARM_REG_PC)==sy['main']
            if live:
                cpu.emu_start(sy['main'],sy['halt'],count=50000)
                assert get('boot_stage')==2 and get('main_heartbeat')>0
            cpu.mem_write(sy['__stack_guard']+4*i,bytes(4))
            cpu.emu_start(cpu.reg_read(UC_ARM_REG_PC),sy['halt'],count=10000)
            assert cpu.reg_read(UC_ARM_REG_PC)==sy['halt']
            assert get('boot_stage')==3 and get('boot_errors')==16 and not get('boot_marker')
            assert bool(get('main_heartbeat')) == live
    print('guard: 8 startup + 8 runtime faults detected, error=16, halt')

if __name__=='__main__':
    if not __debug__: raise SystemExit('enable assertions')
    run(Path(sys.argv[1]))
