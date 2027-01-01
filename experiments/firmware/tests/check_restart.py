"""Exercise firmware code in a single ARM926 RAM image. No hardware reset."""
import struct, subprocess, sys
from pathlib import Path
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM
from unicorn.arm_const import UC_CPU_ARM_926, UC_ARM_REG_PC, UC_ARM_REG_CPSR, UC_ARM_REG_SPSR, UC_ARM_REG_LR

def run(path):
    data=path.read_bytes()
    sy={v[2]:int(v[0],16) for line in subprocess.check_output(['arm-none-eabi-nm',path],text=True).splitlines() if len(v:=line.split())==3}
    cpu=Uc(UC_ARCH_ARM,UC_MODE_ARM)
    cpu.ctl_set_cpu_model(UC_CPU_ARM_926)
    cpu.mem_map(0,20480)
    for i in range(2):
        _,off,a,_,n,m,_,_=struct.unpack_from('<8I',data,struct.unpack_from('<I',data,28)[0]+32*i)
        cpu.mem_write(a,data[off:off+n]+bytes(m-n))
    def words(k,n=1):return struct.unpack('<%dI'%n,cpu.mem_read(sy[k],4*n))
    def start():
        cpu.reg_write(UC_ARM_REG_CPSR,0x13)
        cpu.ctl_flush_tb()
        cpu.emu_start(0,sy['boot_diagnostics'],count=100000)
        assert cpu.reg_read(UC_ARM_REG_PC)==sy['boot_diagnostics']
    def boot():
        start();cpu.emu_start(sy['boot_diagnostics'],sy['main'],count=10000)
        assert cpu.reg_read(UC_ARM_REG_PC)==sy['main']
    def fault():
        cpu.reg_write(UC_ARM_REG_CPSR,0x97)
        cpu.reg_write(UC_ARM_REG_LR,0x12345678)
        cpu.reg_write(UC_ARM_REG_SPSR,0xd3)
        cpu.emu_start(16,sy['halt'],count=100)
        assert cpu.reg_read(UC_ARM_REG_PC)==sy['halt']
        assert words('retained')[0]==0x52455431
    boot();print('CP15 MRC:',[hex(x) for x in words('boot_cp15',3)])
    assert words('retention_status')==(0,)
    boot();assert words('previous_fault',4)==(0,0,0,0)
    fault();saved=bytes(cpu.mem_read(sy['retained'],32));boot()
    assert words('previous_fault',4)==(1,4,0x12345678,0xd3) and words('retention_status')==(1,)
    boot();assert not words('previous_fault')[0]
    cpu.mem_write(sy['retained']+12,saved[12:]);cpu.mem_write(sy['retained'],saved[:4]);boot()
    assert words('retention_status')==(2,) and not words('previous_fault')[0]
    for index in range(8):
        fault();addr=sy['retained']+4*index
        cpu.mem_write(addr,bytes(4) if not index else bytes([cpu.mem_read(addr,1)[0]^1]))
        boot();assert words('retention_status')==(2,) and not words('previous_fault')[0]
    print('software re-entry: clean, fault, consumed, stale, interrupted commit and 7 word corruptions PASS')
    for bit in (0,2,7,12,13):
        start()
        # Synthetic snapshot at the boundary after MRC; do not alter emulator mappings.
        cpu.mem_write(sy['boot_cp15'],struct.pack('<III',1<<bit,0x12340000,0x55555555))
        cpu.emu_start(sy['boot_diagnostics'],sy['halt'],count=10000)
        assert cpu.reg_read(UC_ARM_REG_PC)==sy['halt'] and words('boot_errors')==(32,)
        assert words('boot_stage')==(3,) and not words('main_heartbeat')[0]
    print('CP15 injected snapshot: 5 incompatible profiles stopped before heartbeat')

if __name__=='__main__':
    if not __debug__:raise SystemExit('assertions required')
    run(Path(sys.argv[1]))
