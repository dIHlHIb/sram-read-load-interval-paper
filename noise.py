"""Paired numerical stress test. This program never writes model parameters."""
import hashlib
import os
import subprocess
import tempfile
from pathlib import Path

harness=r"""
#include "trace.cpp"
int main(){
    Sim sim{};
    for(double step : {1.0,0.5}) for(double j : {0.0,0.1}){
        Trace t{};
        t.tc=27;
        t.rail={{0.,1.},{1000.,1.}};
        t.sel={0};
        // Same bit throughout. Zero-initialized offsets and noise signs.
        for(int count : {1,63}){
            Cell c{}; c.bit=1; c.mult=count; t.c.push_back(c);
        }
        t.p.kn=0;
        t.p.CL[0]=t.p.CL[1]=100;
        t.p.CO[0]=t.p.CO[1]=3.15;
        t.p.outNoise=j;
        Res z=sim.run(t,step);
        if(!(z.ok && isfinite(z.mX) && isfinite(z.mY)))return 2;
        printf("%.1f\t%.2f\t%.9f\t%.9f\n",step,j,0.8+z.mX,0.2-z.mY);
    }
}
"""

def run():
    card=Path(os.environ['CARD']).resolve()
    if hashlib.sha256(card.read_bytes()).hexdigest()!='c9ed2e513523c57a76912a35b2860cb85e4aaa3402b69757d84efa9cc2fb8410':
        raise ValueError('Wrong model input')
    pkg=Path(os.environ['PACKAGES']).resolve()/'sram-read-restore-cycle'/'second'
    with tempfile.TemporaryDirectory(dir=Path.cwd()) as tmp:
        d=Path(tmp)
        env=dict(os.environ,TMPDIR=tmp,CLANG_MODULE_CACHE_PATH=tmp+'/modules',CARD=str(card))
        (d/'noise.cpp').write_text(harness)
        subprocess.run([os.getenv('CXX','c++'),'-std=c++17','-O3','-ffp-contract=off',
            '-fno-fast-math','-I'+str(pkg),d/'noise.cpp','-o',d/'noise'],check=True,env=env)
        result=subprocess.check_output([d/'noise'],text=True,cwd=d,env=env)
        return 'max_step_ps\toutput_fC_per_10ps\tmin_X_V\tmax_Y_V\n'+result

if __name__=='__main__':
    print(run(),end='')
