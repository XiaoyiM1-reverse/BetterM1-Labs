"""Offline model output and verified profile manifest, no board parameters."""
from pathlib import Path
import hashlib, json, shutil, subprocess, sys, zipfile, zlib

src = Path(sys.argv[1]).resolve()
out = src.parent
tests = Path(__file__).resolve().parent
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def run(*cmd):
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    print(r.stdout.decode(errors='replace'), flush=True)
    r.check_returncode()
    return r.stdout.decode()

manifest = out/'manifest.json'
manifest.write_text('{"profile":"OFFLINE","status":"PENDING","release_allowed":false}')
paths = []
for old,new in [('ELF','elf'),('map','map'),('lst','lst'),('sym','sym'),('readelf.txt','readelf.txt')]:
    dest = out/('Firmware.'+new)
    shutil.copyfile(src.with_suffix('.'+old),dest)
    paths.append(dest)
elf = paths[0]
logs = []
for name in ('test_layout','check_vectors','check_guard','check_restart','run_main'):
    logs.append(run(sys.executable,'-B',tests/(name+'.py'),elf))
import run_main
trace = out/'trace.json'
run_main.run(elf,output=trace)
layout = json.loads(run(sys.executable,'-B',tests/'chain_layout.py',elf))
symbols = {a[2]:int(a[0],16) for line in paths[3].read_text().splitlines() if len(a:=line.split())==3}
end = symbols['__image_end']
if (end>20480 or end!=symbols['__retained_end'] or symbols['__retained_start']!=symbols['__stack_top']
        or end-symbols['__stack_top']!=32 or layout['entry']!=symbols['__vectors_start']):
    raise ValueError('model layout conflict')
layout['ram'].update(limit_bytes=20480,remaining_bytes=20480-end)
layout.update(profile='OFFLINE',status='PASS',release_allowed=False,artifact=elf.name,
              external={'B06':'EXTERNAL_BLOCKED','B07':'EXTERNAL_BLOCKED'},
              retention='software re-entry only, no ELF reload',
              sha256=sha(elf),crc32=f'{zlib.crc32(elf.read_bytes()):08x}',symbols=symbols,
              board='BLOCKED',mode='NON_RETURNING',failure='HALT',stack_alignment=8,
              board_only_blockers=[f'B0{i}' for i in range(1,8)])
manifest.write_text(json.dumps(layout,indent=2),encoding='utf8')
log = out/'model.log'
log.write_text('\n'.join(logs),encoding='utf8')
paths.extend([manifest,trace,log])
sums = out/'SHA256SUMS'
sums.write_text(''.join(f'{sha(p)}  {p.name}\n' for p in paths),encoding='ascii')
with zipfile.ZipFile(out/'Firmware-offline.zip','w',zipfile.ZIP_DEFLATED) as z:
    for p in paths+[sums]:z.write(p,p.name)
for p in paths+[sums]: print(p.name,p.stat().st_size,sha(p))
