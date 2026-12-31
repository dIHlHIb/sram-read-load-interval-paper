"""Optional independent checks of the loaded column. Only the private build sees a card.
Run in a private writable directory with PACKAGES and CARD set. No pools or downloads.
"""
import hashlib, os, runpy, shlex, shutil, subprocess, sys, tempfile, time
from pathlib import Path

src = Path(os.environ["PACKAGES"]).resolve() / "sram-read-restore-cycle"
card = Path(os.environ["CARD"]).resolve()
if not __debug__:
    sys.exit("Enable assertions")
assert hashlib.sha256(card.read_bytes()).hexdigest() == "c9ed2e513523c57a76912a35b2860cb85e4aaa3402b69757d84efa9cc2fb8410"
params = runpy.run_path(str(src/"law/card.py"))["parameters"](card)
program = (src/"out.cpp").read_text()
def change(body, old, new, count=1):
    assert body.count(old) == count, old
    return body.replace(old, new)

# A tighter guard on the original unrounded z, and a second calculation
# that recomputes all charge floors and the initial floor for the larger shunt.
test = change(program, 'if(t>=425)require(z.lo>mv(810).hi,"valid");',
    'if(t>=420)require(z.lo>mv(810).hi,"early");\n'
    '   if(t>=425)require(z.lo>mv(980).hi,"reserve");')
wide = change(program, "3150,3200", "3100,3300")
wide = change(wide, "mv(3200)", "mv(3300)", 2)
wide = change(wide, 'mv(810).hi,"valid"', 'mv(817).hi,"valid"')
run = shlex.split(os.environ.get("RUNNER", ""))
started = time.monotonic()
def room():
    if shutil.disk_usage(".").free < 5 * 2**30:
        raise RuntimeError("disk space")
room()
with tempfile.TemporaryDirectory(dir=Path.cwd()) as tmp:
    base = Path(tmp)
    env = dict(os.environ, TMPDIR=tmp, CLANG_MODULE_CACHE_PATH=tmp+"/modules")
    (base/"params.inc").write_text(params)
    (base/"out.cpp").write_text(test)
    (base/"wide.cpp").write_text(wide)
    target = ("out", "wide", "cell", "acc", "ports")
    for tag in target:
        room()
        cpp = (base if tag in ("out","wide") else src)/(tag+".cpp")
        subprocess.run([os.getenv("CXX","c++"),"-std=c++17","-O3","-fno-fast-math",
                    "-ffp-contract=off","-I"+tmp,"-I"+str(src),"-I"+str(src/"law"),
                    cpp,"-o",base/tag], env=env,check=True)
    for t in range(80,-1,-5):
        for tag in target:
            room()
            output = subprocess.check_output([*run,base/tag],
                          env=dict(env,TL=str(t),TH=str(t+5)),text=True)
            if tag != "wide":
                assert output == (src/"evidence"/f"{tag}.{t}").read_text(), (tag,t)
            print(t,tag,output.splitlines()[-1],round(time.monotonic()-started,2),flush=True)
    print("PASS all original device receipts, early and reserve tests, direct wider-load rerun")
