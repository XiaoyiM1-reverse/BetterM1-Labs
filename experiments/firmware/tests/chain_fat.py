"""CHAIN-01D: model only. Never mount or access a physical drive."""
import hashlib, json, os, re, subprocess, sys, tempfile
from pathlib import Path
import run_main
root=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root/'sdk/tests/storage'))
import make_fat32 as fat

def test(elf,loader,out):
    data=elf.read_bytes()
    assert hashlib.sha256(data).hexdigest()=='c5f97ba1f5cdeb54c8641b40eb69594389793e1cbe082069a32a7eb52071877c'
    out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        disk=Path(tmp)/'model.img'
        fat.create_image(disk,data)
        with disk.open('r+b') as f:
            f.seek(fat.DATA*512+32)
            assert f.read(11)==b'MAIN    ELF'
            f.seek(-11,1);f.write(b'FIRMWAREELF')
        digest=lambda:hashlib.sha256(disk.read_bytes()).hexdigest()
        before=digest()
        cmd=[loader,disk,'dae80944']
        trial=subprocess.run(cmd,check=True,capture_output=True)
        assert len(trial.stdout)==20480
        count=int(re.search(rb'stage=0 reads=(\d+) writes=0',trial.stderr)[1])
        assert count>0
        for i in range(1,count+1):
            bad=subprocess.run(cmd,env=dict(os.environ,CHAIN_FAIL_READ=str(i)),capture_output=True)
            assert bad.returncode in (4,5,6) and not bad.stdout, i
        run_main.run(elf,loader,out/'trace.json',disk)
        assert before==digest()
        report=dict(model='host FatFs + yl_stage + Unicorn',reads=count,failed_reads_rejected=count,
                    image_unchanged=True,slot_sha256=hashlib.sha256(trial.stdout).hexdigest(),board='BLOCKED')
        (out/'storage.json').write_text(json.dumps(report,indent=2),encoding='utf8')
        print(report)

if __name__=='__main__':
    if not __debug__: raise SystemExit('assertions required')
    test(*(Path(p).resolve() for p in sys.argv[1:]))
