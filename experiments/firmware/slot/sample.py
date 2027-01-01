"""python sample.py COMx  (pyserial, 3.2-f2 SLOT01 only)"""
import json, secrets, serial, struct, sys, zlib
from serial.tools.list_ports import comports

def decode(data,seq):
    if len(data)!=53 or data[:9]!=struct.pack('<2sBBHHB',b'YL',1,0xa0,seq,41,0) or zlib.crc32(data[:-4])!=int.from_bytes(data[-4:],'little'):
        raise ValueError('invalid or incomplete SLOT01 response')
    w=struct.unpack_from('<10I',data,9)
    expected=0x314d4244
    for _ in range(256): expected=(expected*1664525+1013904223)&0xffffffff
    result=dict(zip('boot_marker boot_stage boot_errors SCTLR TTBR DACR Heartbeat Digest fault_valid retention_status'.split(),w))
    result['pass']=w[:3]==(1,2,0) and w[3]&0x81==1 and w[6:]==(1,expected,0,0)
    return result

if __name__=='__main__':
    port,=sys.argv[1:]
    if port.upper() not in [p.device.upper() for p in comports() if (p.vid,p.pid)==(0xfffe,0x0cdc)]:
        sys.exit('expected SLOT01 CDC port FFFE:0CDC')
    seq=secrets.randbits(16)
    req=struct.pack('<2sBBHH4s',b'YL',1,0x20,seq,4,b'SLT1')
    with serial.Serial(port,115200,timeout=3,write_timeout=2) as dev:
        dev.write(req+struct.pack('<I',zlib.crc32(req)))
        result=decode(dev.read(53),seq)
    print(json.dumps(result,indent=2))
    sys.exit(0 if result['pass'] else 1)
