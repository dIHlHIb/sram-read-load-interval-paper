"""Regenerate just the two common vertices and the stored mixed point per path."""
import csv
import os
from pathlib import Path
import shlex
import shutil
import sys
import tempfile

if not __debug__:
    raise SystemExit("Enable assertions")
sys.dont_write_bytecode = True
src = Path(os.environ['PACKAGES']).resolve()/'path-delay-prover'
sys.path.insert(0,str(src))
import run
import benchmark

def main():
    runner=shlex.split(os.environ.get('RUNNER',''))
    original=run.call
    def gated(*args,**kwargs):
        if shutil.disk_usage('.').free < 5*2**30:
            raise RuntimeError("disk space")
        return original(*runner,*args,**kwargs)
    with (src/'witnesses.csv').open() as f:
        keys=[r['path'] for r in csv.DictReader(f)]
    assert len(keys)==len(set(keys))==30
    selected=sys.argv[1:] or keys
    assert set(selected)<=set(keys)
    with tempfile.TemporaryDirectory(dir=Path.cwd()) as tmp:
        os.environ.update(TMPDIR=tmp,CLANG_MODULE_CACHE_PATH=tmp+'/modules')
        d=Path(tmp)
        run.build(d,['check','propose'])
        run.call=gated
        for k in selected:
            print(k,flush=True)
            benchmark.compare_one(d,k)
    print('PASS',len(selected),'paths')

if __name__=='__main__':
    main()
