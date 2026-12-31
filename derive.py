"""Exact reduction of archived data. Python 3.10+, no dependencies."""
import ast
import contextlib
import csv
import hashlib
import io
import json
import os
import re
import runpy
import sys
from decimal import Decimal
from fractions import Fraction as Q
from pathlib import Path

if not __debug__:
    raise SystemExit("Run with assertions enabled")
sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
root = Path(os.environ["PACKAGES"]).resolve()
names = """switched-circuit-charge-comparison voltage-time-comparator-certificate sram-hold-charge-certificate sram-voltage-temperature-read-window sram-read-to-logic-latch sram-read-restore-cycle sram-write-cycle-device-margins path-delay-prover certified-path-delay""".split()
paths = {k: root / v for k, v in zip('NCHVLRWPQ',names,strict=True)}
rows, seen, data = [], set(), {}
key = None

def fmt(v):
    if isinstance(v,Q):
        s = format(Decimal(v.numerator)/Decimal(v.denominator), 'f')
        assert Q(s) == v
        return s
    assert isinstance(v,(str,int))
    return str(v)

def put(pkg, file, name, *values):
    for v in map(fmt,values):
        Q(v)
        row = (v, paths[pkg].name, f"python3 -B derive.py {key}", file)
        if row not in seen:
            seen.add(row)
            rows.append(row)
            print(f"{key}\t{v}\t{name}\t{paths[pkg].name}\t{file}")

def source(pkg,file):
    return (paths[pkg]/file).read_text()

def given(pkg,file,anchor,values):
    """Validate input constants against specific protocol or source lines."""
    lines = [s for s in source(pkg,file).splitlines() if anchor in s]
    assert lines, (file,anchor)
    raw = set(Q(v) for v in re.findall(r'(?<![\d.])(?:\d+\.\d+|\.\d+|\d+)', ' '.join(lines).translate(str.maketrans('⁻¹²³','-123'))))
    for s in values.split():
        assert abs(Q(s)) in raw,(anchor,s)
    put(pkg,file,anchor,*values.split())

@contextlib.contextmanager
def local(pkg,sub=""):
    d = paths[pkg]/sub
    old = Path.cwd()
    sys.path.insert(0,str(d))
    try:
        os.chdir(d)
        yield d
    finally:
        os.chdir(old)
        sys.path.pop(0)

def audit():
    p = paths['R']
    for line in source('R','SHA256SUMS').splitlines():
        digest,file = line.split('  ')
        if file.startswith('evidence/') or file in {'audit.py','bounds.txt','PROOF.md','Chain.lean'} or file.endswith(('.cpp','.hpp','.h')):
            assert hashlib.sha256((p/file).read_bytes()).hexdigest()==digest,file
    mod = runpy.run_path(str(p/'audit.py'))
    mod['bounds']()
    mod['receipts']()
    mod['check']()
    return mod

def controls():
    m = audit()
    m['rejects']()
    for txt,values in [
        ('Storage node s in','64 2'), ('| Same |','1 9'),
        ('Each inverter has','30 0 85 0.2 90 110 3.15 3.20 1'),
        ('Each finger is','45 1'), ('KCL is on','10 0.05 0.10 0.25 7'),
        ('Let V be','0.950 1.050 0.002 0.0255 530'),
        ('High means','0.8 0.2 1000 425 530'),
        ('Launch conditions for iteration','0.050 0.040 1.070 -1.85 -1.22'),
        ('The zero ceiling persists','654 734 774 824 19 5 2 0.175 0.075 0.040'),
        ('Use this rectangle','-0.245 0.190 -0.100 0.260'),
        ('Storage voltages used','1 10 12'), 
    ]:
        given('R','PROOF.md',txt,values)
    for txt,values in [('charge option','1 0'),('The absolute bounds','8 6.5'),]:
        given('R','PROOF.md',txt,values)
    proof = source('R','PROOF.md')
    fig = []
    for signal in ('Selected word W','Output reset R','Pilot P','Main bank M'):
        s = next(l for l in proof.splitlines() if l.startswith('| '+signal))
        _,_,level,start,rise,fall,_ = [v.strip() for v in s.split('|')]
        if '−' in level:
            put('R','PROOF.md',signal,Q(level.split('−')[1])*1000)
        line = [int(start),*map(int,rise.split('–')),*map(int,fall.split('–'))]
        put('R','PROOF.md',signal,*line)
        fig.append(line)
    data['clock'] = fig
    # Read multiplicities from the per-side netlist.
    net = proof.split('| Per instance')[1].split('\n\n')[0].splitlines()[2:]
    mult = [int(l.split('|')[2]) for l in net]
    size = int(re.search(r'each of (\d+) cells',net[0])[1])
    data['net']=[size,mult[4]]
    count = 2*(size*sum(mult[:3])+sum(mult[3:]))
    assert count==536 and mult==[2,1,1,1,9,1,1]
    put('R','PROOF.md','fingers per cell, total, idle rows',2*sum(mult[:3]),count,size-1)
    put('R','PROOF.md','logic percentages',80,20)
    vals=m['CLAIM']
    put('R','audit.py','slew, swing in mV units',Q(vals['slew'])*1000,Q(vals['swing'])*1000)
    put('R','audit.py','line and cell noise rates',Q(vals['noise']),Q('.05')/10)
    given('R','bounds.txt','mainbox.xlo','250 265')
    given('R','bounds.txt','kick','1050')
    given('R','PROOF.md','a(Δb','3 1.05')
    for t in map(str,range(0,85,5)):
        a = source('R','evidence/cell.'+t).splitlines()[0].split()
        assert list(map(int,a[14:18]))[0]>-250 and int(a[17])<265
    put('R','PROOF.md','restart band in mV',-50,40,1070)
    given('R','PROOF.md','From 881','881 0.830 0.100 0.010 0.225')
    given('R','PROOF.md','Use the line box','-0.070 1.190')
    given('R','PROOF.md','**Exterior and reset.**','-0.300 1.350')

def descent():
    audit()
    proof=source('R','PROOF.md')
    table = proof.split('| Time ps |')[1].split('\n\n')[0].splitlines()[2:]
    history = []
    h0,previous = Q('-.066'),24
    for line in table:
        times,*a = [s.strip() for s in line.split('|')[1:-1]]
        start,end = map(int,times.split('–'))
        h,ref,floor,ready,cap,raw,net=map(Q,a)
        assert start==previous and ref==Q('.950')-h and floor==ref-Q('.038')
        assert 110+63*ready+Q('12.5')+3<cap
        assert f'{{{int(floor*1000)},{int(raw*1000)}}}' in source('R','cell.cpp')
        assert net==raw-Q('.014')
        delta=h-h0
        cost=delta*cap+(Q('12.75') if start==24 else 0)
        credit=net*(end-start)
        assert credit>cost
        put('R','PROOF.md','stage inputs',start,end,h,floor,cap,raw,net)
        put('R','PROOF.md','duration, drop increment, charge cost, credit, spare',end-start,delta,cost,credit,credit-cost)
        put('R','PROOF.md','floor and target in mV',floor*1000,h*1000)
        history.append([end,int(1000*h),int(1000*floor),int(cap),fmt(net),fmt(cost),fmt(credit-cost)])
        h0,previous=h,end
    assert len(history)==6 and previous==423
    data['stages']=history
    put('R','PROOF.md','stages',len(history))
    checks=source('R','audit.py')
    for s in ['.014','.038','143','5.43','12.75','.066','0.474','0.140','0.019','0.0331','125','0.95','0.76','0.21','201','3.55','881','0.389','1.25','137','0.01','0.04','0.03','0.35','0.32','0.325','0.225','0.4','0.021']:
        if Q(s) in {Q(i) for i in re.findall(r'\d+(?:\.\d+)?',checks)}:
            put('R','audit.py','charge comparison constant',s)
    given('R','PROOF.md','I − .32','0.32 0.68')
    given('R','PROOF.md','From 423','0.662 0.388 0.474')
    given('R','PROOF.md','The pilot gives','0.400')
    given('R','PROOF.md','φ(z) =','0.325 0.225 0.490')
    given('R','PROOF.md','S_A=Q_A','0.116')
    given('R','PROOF.md','At d ≥','0.040 0.030 0.437 0.389')
    given('R','PROOF.md','net above 1.06','0.850 0.830 881')
    given('R','PROOF.md','From 738','0.650 804 0.600')
    split=h0-Q('.14')-Q('.019')-125*Q('.0331')/143
    assert split>Q('.474') and Q('.950')-h0+split>Q('.76')
    put('R','PROOF.md','line limits mV',(Q('1.05')-h0)*1000,760,split*1000//1)
    period=int(audit()['CLAIM']['period'])
    avail=(period-881)*Q('.389')
    need=201*Q('.21')+Q('3.55')
    assert avail>need
    put('R','audit.py','adverse recharge time and cost',period-881,avail,need,avail-need,137*Q('.01'))
    # Evaluate the package's six stage conditions again with a shorter final step.
    assert (421-382)*Q('.236')<Q('.05')*190
    put('R','audit.py','failed discharge deadline',421)
    given('R','PROOF.md','A cannot reach','0.040 0.070')

def reserve():
    m=audit()
    log=source('R','out.cpp')
    for line,vals in [('for(int d=0','0 1350 10'),('for(int t=344','344 530'),
                      ('t%20==0','425'),('mv(810)','810'),('mv(1850)','1850 3200 1050')]:
        given('R','out.cpp',line,vals)
    assert 'require(best.lo>=z.lo' in log
    assert 'B q=-mv(3200)*mv(d)+n.qd-r.qd;' in log
    # Six significant digits near unity. Reserve more than one ULP of printed output.
    # Explicit unrounded checks are also made by device.py.
    points={}
    for t in range(0,85,5):
        f='evidence/out.'+str(t)
        bytime={int(x):y for x,y in re.findall(r'^(\d+) g\d+ \[([-\d.]+),',source('R',f),re.M)}
        assert sorted(bytime)==[360,380,400,420,425,440,460,480,500,520]
        for x in (400,420,425,440):
            points.setdefault(x,[]).append(bytime[x])
            put('R',f,f'printed grid lower value at {x} ps',bytime[x])
    put('R','evidence/out.*','temperature band starts in deg C',*range(0,85,5))
    top=-(-max(map(Q,points[420]+points[425]))*100//1)/Q(100)
    assert top==Q('1.10')
    put('R','evidence/out.*','upper plot tick in fC',top)
    data['z']=points
    for x,level in [(420,'.810'),(425,'.980')]:
        vals=points[x]
        assert all(Q(v)-Q('0.00001')>Q(level) for v in vals)
        i=min(range(len(vals)),key=lambda i:Q(vals[i]))
        put('R',f'evidence/out.{5*i}','grid time, printed minimum and safe level',x,vals[i],level)
    assert min(map(Q,points[400]))<Q('.81')
    put('R','out.cpp','printed allowance, ticks, trial span, old ceiling',Q('0.00001'),530-344,Q(1350,1000),Q('3.20'))
    put('R','out.cpp','receipt checkpoints',*points.keys())
    # Check every coefficient that depends on load. The two original
    # hardcoded output levels must be recomputed when the shunt changes.
    def test(lo,hi):
        # Include all old external and reset checks by replaying their AST.
        changes=dict(m['CLAIM'],loadlo=fmt(lo),loadhi=fmt(hi))
        tests=[n.value for n in ast.walk(ast.parse(source('R','audit.py'))) if isinstance(n,ast.Constant)
               and isinstance(n.value,str) and 'load' in n.value and ('<' in n.value or '>' in n.value)]
        # Only the two logic tests are replaced below.
        assert len(tests)==7,tests
        for s in tests:
            if s.startswith(('-0.718','1.340-')): continue
            assert m['value'](s,changes),s
        assert Q('.01')*hi-Q('1.29') < Q('-1.22')
        penalty=Q('1.35')*max(0,hi-Q('3.20'))
        y=Q('.01')*hi-Q('.750')+65*Q('.00232')+65*Q('.00312')+60*Q('.00412')
        low=Q('.19')*lo-Q('.700')
        high=Q('1.34')-Q('.169')*lo
        assert y<low and high<Q('.980')-penalty
        return penalty,y,low,high
    lo,hi=Q('3.10'),Q('3.30')
    penalty,y,low,high=test(lo,hi)
    orig=test(Q('3.15'),Q('3.20'))
    assert orig[3]<Q('.810')
    for a,b in [('3.0','3.3'),('3.1','3.5')]:
        try: test(Q(a),Q(b))
        except AssertionError: pass
        else: raise AssertionError('negative control passed')
    put('R','audit.py','tested shunts, rejected controls','3.10','3.30','3.0','3.5')
    put('R','audit.py','new and original interval widths, ratio',hi-lo,Q('.05'),(hi-lo)/Q('.05'))
    put('R','out.cpp','extra load, shifted initial and uniform losses',hi-Q('3.2'),Q('1.05')*(hi-Q('3.2')),penalty)
    z=Q('.980')-penalty
    put('R','out.cpp','transported bound, high threshold and margin',z,high,z-high)
    put('R','audit.py','low bounds, new and original margins',y,low,low-y,orig[2]-orig[1],Q('.01')*hi-Q('.750'))
    put('R','audit.py','reset comparison',Q('1.05')*hi+Q('1.85')+Q('.7'),27*Q('.225'))
    for s in ('.01 65 .00232 .00312 60 .00412 .19 .700 1.340 .169 1.05 1.85 27 .225 31 .0174 .80 .20 .95 .0255 194 .00007 1.75 .30 .99 1.83 .10 .70').split():
        assert Q(s) in {Q(i) for i in re.findall(r'\d+(?:\.\d+)?',source('R','audit.py'))}
        put('R','audit.py','readout and reset constants',s)
    given('R','bounds.txt','low output to','405 470 530')
    given('R','PROOF.md','With weak input','0.750')
    given('R','PROOF.md','Below −.010','-0.010 1.050 0.000070 194')
    given('R','PROOF.md','From 423','0.632')
    given('R','PROOF.md','For each integer t','0.030')
    given('R','PROOF.md','At launch g','1.290 1.22')
    given('R','PROOF.md','If X ≤','0.840')
    put('R','out.cpp','test threshold for direct replay',Q(817,1000))

def expense():
    mod=audit()
    checks=next(f for f in ast.parse(source('R','audit.py')).body if getattr(f,'name','')=='check')
    n=sum(len(n.args) for n in ast.walk(checks) if isinstance(n,ast.Call) and getattr(n.func,'id','')=='verify')
    put('R','audit.py','rational comparisons and program text checks',n,mod['bounds']())
    counts=[]
    for prog in ('cell','acc','ports','out'):
        vals=[]
        for t in range(0,85,5):
            p=f'evidence/{prog}.{t}'
            vals.append(int(source('R',p).splitlines()[-1].split()[-1]))
        counts.append(sum(vals))
        put('R','evidence/'+prog+'.*','interval device evaluations',counts[-1])
    put('R','evidence/*','all evaluations, temperature bands, band width, programs, receipts',sum(counts),len(vals),5,len(counts),len(counts)*len(vals))
    data['counts']=counts
    sim = [list(map(Q,l.split())) for l in source('R','evidence/read.txt').splitlines()]
    sim = [l for l in sim if l[2:6]==[2,340,1,Q('.0625')]]
    assert len(sim)==5 and all(l[-1]==l[13]+l[14] or abs(l[-1]-l[13]-l[14])<=Q('.000001') for l in sim)
    put('R','evidence/read.txt','illustrative cases, step, latest grid validity in ps',len(sim),sim[0][5],max(l[7] for l in sim))
    put('R','evidence/read.txt','sample total energy in pJ, rounded out',min(l[-1] for l in sim)//10*Q('.01'),-((-max(l[-1] for l in sim))//10)*Q('.01'))


def stress():
    """Regenerate the paired experiment when CARD is set. Otherwise reduce
    the included numerical observations made with the same simulator."""
    f='second/trace.cpp'
    src=source('R',f)
    assert all(s in src for s in ['dn[xo]-=P->outNoise*f','dn[yo]+=P->outNoise*f',
                 'inj(h/10)','u>=425-1e-9&&u<=P->rst1+1e-9','up(z.mY,.2*V-x[yo],0)'])
    import noise
    assert all(s in noise.harness for s in ['t.tc=27','{1,63}','{0.,1.}',
        't.p.kn=0','CL[1]=100','CO[1]=3.15','{1.0,0.5}','{0.0,0.1}'])
    def reduce(log):
        pairs=list(csv.reader(io.StringIO(log),delimiter='\t'))
        assert pairs[0]==['max_step_ps','output_fC_per_10ps','min_X_V','max_Y_V']
        pairs=[tuple(map(Q,row)) for row in pairs[1:]]
        assert [(h,j) for h,j,_,_ in pairs]==[(h,j) for h in (1,Q('.5')) for j in (0,Q('.1'))]
        assert all(x>Q('.8') and (y>Q('.2') if j else y<Q('.2')) for h,j,x,y in pairs)
        return [round(y*1000) for h,j,x,y in pairs]
    peaks=reduce((here/'noise.tsv').read_text())
    if 'CARD' in os.environ:
        assert peaks==reduce(noise.run())
    assert peaks[0]==peaks[2] and peaks[1]==peaks[3]
    put('R',f,'paired simulator, supply, temperature, identical idle rows, shunts',1,27,63,100,'3.15')
    put('R',f,'output doses, window, validity endpoints, maximum steps',0,'0.10',10,425,530,1,'0.5')
    put('R',f,'constant output drive magnitude in microamps',Q('0.1')*1000/10)
    put('R',f,'paired sampled Y maxima in mV, nearest integer',*peaks[:2])
    put('R',f,'low limit in mV',200)

def nor():
    with local('N') as d:
        result = runpy.run_path(str(d/'replay.py'))
        net,faces=[json.loads(source('N',k+'/fast.json')) for k in ('cases','results')]
        buf=io.StringIO()
        with contextlib.redirect_stdout(buf):
            steps,levels=result['verify'](net,faces)
        n=net['nodes']['out']
        f='cases/fast.json'
        put('N',f,'fixed load, initial voltage, disturbance',*n['load'][:2],*n['initial'],n['budget'],net['window'])
        assert {a[-1] for a in net['devices']}=={30}
        put('N',f,'nominal rail, offsets in mV',net['supply'],net['devices'][0][-1])
        for tag,(pulse,pre) in net['cases'].items():
            assert pre['jump']==pulse['jump'] and pre['pins']=='idle'
            levels0,levels1=net['idle']['a'],pulse['pins']['pre']
            put('N',f,'ideal pin levels',*levels0,*levels1)
            put('N',f,'cycle times and allowed jump',*pulse['observe'],pre['duration'],pulse['duration']+pre['duration'],pulse['jump']['out'])
            put('N','results/fast.json','retained voltage range '+tag,*levels[tag,0,'out'])
        nums=list(map(int,re.findall(r'\d+',buf.getvalue().splitlines()[0])))
        assert steps==nums[0] and nums[1]>nums[2]>0
        put('N','results/fast.json','steps, boxes, retained',*nums)
        given('N','README.md','One precharge','1 27 45')
        assert 'positive collar' in source('N','PAPER.md')

def hold():
    line = next(s for s in source('H','check.sh').splitlines() if s.startswith('row  560'))
    v,off,b=line.split()[1:4]
    given('H','README.md','0.2 fF','0.2')
    given('H','PROOF.md','Six transistors','27 1 45')
    given('H','PROOF.md','half-width','0.25')
    given('H','PROOF.md','|u_i|','10')
    put('H','check.sh','supply, offset and hold budget',Q(v)/1000,off,b)
    # Independent certificate for this setting, with integer face rechecking.
    with local('N') as d:
        a=runpy.run_path(str(d/'hold_audit.py'))
        a['audit'](b)
        f='results/'+b+'.counts'
        active,faces,below,flow,linked,*_=map(int,source('N',f).split())
        assert active*faces==below+flow+linked
        put('N',f,'retained tiles, faces, link decisions',active,faces,linked)

def race():
    for anchor,values in [('Applied inputs','600 750 300'),('Gate shifts','30 1'),
                          ('Grounded loads','9.5 10.5'),('Initial drain','0.99 1'),
                          ('Falling thresholds','0.48 0.52'),('Devices |','27 45 1'),
                          ('Required behavior','2')]:
        given('C','README.md',anchor,values)
    # Cross-check both aggregate ledgers. The two use identical physical units.
    text=source('C','Checked.lean')
    body=text.split('def table : List Band := [')[1].split('def witness')[0]
    refs={}
    for line in body.strip().splitlines():
        vals=list(map(int,re.findall(r'\d+',line)))
        if not vals: continue
        assert len(vals)%9==3
        for i in range(3,len(vals),9):
            a,b,clock,n,e,cut,m,mass,den=vals[i:i+9]
            assert m==den
            refs[tuple(vals[:3]+[a,b])]=(clock,n,m,cut,e,mass)
    good,bad=json.loads(source('N','results/race.json'))
    assert len(refs)==len(good)
    x,y=683950,9500000
    for l,r,g,a,b,t,n,m,cut,end,slack,e,f in sorted(good):
        cut+=n
        assert refs.pop((l,r,g,a,b))==(t,n,m,cut,e,f)
        assert l==x<r and a==y<b and g==min(666050,r-167900)
        if a==9500000: edge=r
        assert edge==r
        x,y=(r,9500000) if b==10500000 else (l,b)
        assert 10**10*10**6+e+n*10**6<=cut*10**6
        assert cut*m+f+m*m<480000000000*m and end<480000000000 and slack>=0
    assert (x,y)==(930000,9500000) and not refs
    (l,r,g,a,b,t,n,m,cut,end,_,e,f),=bad
    cut-=n
    witness=list(map(int,re.findall(r'\d+',text.split('def witness : Limit :=')[1].split('⟩')[0])))
    assert witness==[a,b,t,n,e,cut,m,f,25000]
    assert cut*10**6+n*10**6<=10**16+e and (480000000000+m)*25000<=cut*25000+f
    assert l==r==833915 and g==666085 and end>=480000000000
    deadline=max(row[5] for row in good)
    positive=Q(167900+2*30000,1000)
    negative=Q(l-g+60000,1000)
    put('C','Checked.lean','guaranteed edge deadline ps rounded up',Q(-(-deadline//10**9),1000))
    put('C','Checked.lean','positive input difference mV, adverse tail time ps',positive,Q(2*m,25000))
    put('N','results/race.json','adverse input difference, unresolved width in mV',negative,positive-negative)
    put('N','results/race.json','effective gates in mV',Q(l,1000),Q(g,1000))
    given('C','METHOD.md','For failure fix','750 227.83')
    given('C','README.md','share one 1 fF','1')
    put('C','Checked.lean','gate and load strips',len(good))
    put('N','results/race.json','rate increments',sum(row[6]+row[7] for row in good))

def window():
    with local('V') as d:
        v=runpy.run_path(str(d/'verify.py'))
        cells,limits=v['audit'](d/'data')
        v['limits'](limits)
        for k in range(1,9):
            assert min(v['slacks'](limits,k,10,Q(0),sense=150,precharge=50).values())>0
        put('V','data/*.txt','number of parameter rectangles',len(cells))
    given('V','README.md','| 1–8 |','1 8 10 150 50')
    given('V','README.md','only to selected highs','30 70')
    given('V','README.md','two-branch clamp','60 90 110 20 10 4')
    given('V','README.md','**Scope.**','30 0.25 3 10 0.05 0.10')
    given('V','paper.tex','Choose any supply','0.950 1.050 0 85')
    given('V','paper.tex','only selected highs','0.030 0.070')
    given('V','paper.tex','instantaneous clamp','64')
    given('V','paper.tex','p(d)=','6 0.060')
    given('V','paper.tex','(M-0.060)(d','0.11 0.04')
    put('V','paper.tex','minimum differential at single row, reference margin',70-30,(70-30)//2)
    with local('L') as d:
        mod=runpy.run_path(str(d/'audit.py'))
        mod['domain']()
        forwards=[mod['stage'](i) for i in range(85)]
        reverse=[mod['stage'](85)]
        for start in (39000,37500,37000,-36250):
            times=mod['clock'](reverse if start<0 else forwards,start)
            dt=Q(sum(a[-1] for a in times),1000)
            file='results/reverse' if start<0 else 'results/f*'
            put('L',file,'arm displacement mV, integration time ps',Q(abs(start),1000),dt)
            if start>0:
                put('L',file,'ideal delay from release, arm error',dt+150,40-Q(start,1000))
            else:
                put('L',file,'adverse differential in mV',-Q(start,500))
    given('L','paper.md','**Latch.**','9.5 10.5 30')
    given('L','paper.md','**Theorem 1','0.8 0.2')
    given('L','paper.md','**Theorem 2','1.05 85 10 30')
    given('L','paper.md','**Ideal amplifying','0.25 2 4')

def write():
    given('W','write/PROOF.md','Use the 1 V','1 27 0.2 0.030')
    given('W','write/PROOF.md','Storage starts','0.25 0.05 10')
    given('W','write/PROOF.md','chosen word line','0.98 1')
    given('W','write/PROOF.md','Keep all word lines','0.95 1.05')
    given('W','write/PROOF.md','**Weak drive','30 10 4')
    given('W','write/config.py',"'high':",'950 1050')
    with local('W','write') as d:
        m=runpy.run_path(str(d/'audit.py'))
        for tag in ('write','trap'):
            seq,_,v=m['receipt'](d/'evidence',tag)
            f='write/evidence/'+tag+'.ledger'
            line=list(map(int,source('W',f).splitlines()[0].split()))
            put('W',f,'driven low mV and plateau duration',*line[-2:])
            put('W',f,'storage voltage bounds mV',*v['end' if tag=='write' else 'trap'])
    with local('W','margins') as d:
        m=runpy.run_path(str(d/'margins.py'))
        a=m['Data'](m['load'](),'end')
        items={r[0]:r for r in [m['record'](*x) for x in m['lumped'](a)]}
        f='margins/results/margins.csv'
        for row in csv.reader(source('W',f).splitlines()):
            if row[0] in ('L8','D8'):
                assert row==items[row[0]] and row[3]=='open'
                p=100*Q(row[-1])
                put('W',f,'open limit, percent rounded to nearest millionth',Q(round(10**6*p),10**6))
                put('W',f,'operating point',*re.findall(r'[\d.]+',row[1]))

def delay():
    net=source('P','lean/Decoded.lean')
    for signal in ('ramp','point'):
        k=signal.capitalize()
        f=f'lean/{k}Delay.lean'
        proof=source('P',f)
        n=net.split('def '+('inRamp' if signal=='ramp' else signal)+' : Net :=')[1].split('true')[0]
        vals=list(map(int,re.findall(r'(?<!\w)-?\d+',n)))
        grid=vals[-1]
        ticks=list(map(int,re.search(r'upper \w+ (\d+)\) = \((\d+),(\d+)\)',proof).groups()))
        a,b=map(int,re.search(r'lower \w+ (\d+),upper \w+ (\d+)',proof).groups())
        dom=source('P',f'lean/{k}Table.lean')
        slabs=int(re.search(signal+r'Rows.rows.length = (\d+)',dom)[1])
        assert f'{signal}Table' in dom and f'win ' in dom and str(b) in dom
        assert f'Decoded.{signal}Circuit' in source('P','lean/AXIOMS.txt')
        # Independent evaluation of the physical clock on each endpoint.
        def clock(t,T):
            tau=Q(t,100000*grid)
            return Q(T,1000)*(tau-5)/10 if tau<=10 else Q(T,2000)+tau-10
        lo=min(clock(a,t) for t in vals[:2])
        hi=max(clock(b,t) for t in vals[:2])
        assert [lo,hi]==[Q(v,10**9*grid) for v in ticks[1:]]
        put('P',f,'delay in ps',lo,hi)
        put('P',f'lean/{k}Table.lean','decoded slabs',slabs)
        put('P','lean/Decoded.lean','ramp ps and model constants',Q(vals[0],1000),Q(vals[1],1000),*vals[2:])
    given('P','README.md','threshold magnitude','350')
    given('P','README.md','One input switches','250 1 0')
    given('P','README.md','1 V square-law','1')
    given('P','DETAILS.md','uniform integer duration','35 30 90')
    with local('P') as d:
        pop=runpy.run_path(str(d/'benchmark.py'))['population']
        shapes={tag:s for tag,_,s in pop() if tag.startswith('r')}
    wr={r['path']:r for r in csv.DictReader(source('P','witnesses.csv').splitlines())}
    f='comparison.csv'
    margins={}
    for line in csv.DictReader(source('P',f).splitlines()):
        k=line['path']
        assert k not in margins and len(shapes[k])==8
        assert len(wr[k]['slow_bits'])==1+sum(3 if g[0]=='INV' else 5 for g in shapes[k])
        s,u=map(Q,[line['slow_lower_ps'],line['corner_upper_ps']])
        diff=s-u
        assert max(diff,0)==Q(line['corner_margin_ps'])
        margins[k]=diff
        put('P',f,k+' signed margin ps',diff)
        if k=='r29':
            assert wr[k]['changed_from_SS']=='5.oppose'
            put('P',f,'single change endpoints',s,u)
            put('P','witnesses.csv','changed stage',5)
    put('P','benchmark.py','stage count',len(shapes['r01']))
    assert set(shapes)==set(margins)==set(wr)
    wins={k:d for k,d in margins.items() if d>0}
    assert set(margins)-set(wins)=={'r27'}
    assert set(wr['r27']['slow_bits'])=={'1'} and wr['r27']['changed_from_SS']=='none'
    put('P',f,'paths, strict misses, unresolved index',len(margins),len(wins),27)
    put('P',f,'path indices',*[int(k[1:]) for k in margins])
    put('P',f,'extreme positive separations ps',min(wins.values()),max(wins.values()))
    put('P',f,'tick marks in fs',*range(0,int(1000*max(wins.values()))+1,10))
    data['gaps']={k:fmt(v) for k,v in margins.items()}

def coupled():
    def parse(f):
        return {k:(Q(a),Q(b)) for k,a,b in (s.split() for s in source('Q',f).splitlines()[1:])}
    f='square/delays.txt'
    r=parse(f)
    for tag in ['naiveS','slow','fine']:
        put('Q',f,tag,*r[tag])
    assert r['slow'][0]>r['naiveS'][1]
    put('Q',f,'certified excess ps',r['slow'][0]-r['naiveS'][1])
    f='smooth/delays.txt'
    b=parse(f)
    put('Q',f,'mixed EKV delay ps',*b['long'])
    given('Q','README.md','Each output has **1 fF total','1')
    given('Q','README.md','At 0.10 fF','0.10')
    given('Q','README.md','The 1 V input','1 10 0.5 0.32 0.38 5')
    given('Q','README.md','EKV-based mixed path |','20')
    given('Q','README.md','Each output has **1 fF external','1')
    given('Q','README.md','mixed path is inverter','0.25')
    put('Q','README.md','path length',8)

groups = dict(R=controls,D=descent,X=reserve,E=expense,S=stress,N=nor,H=hold,C=race,V=window,W=write,P=delay,Q=coupled)
def main():
    global key
    select=sys.argv[1:] or ['all']
    if select==['all']:
        select=list(groups)
    for key in select:
        groups[key]()
    if select==list(groups):
        with (here/'NUMBERS.tsv').open('w',newline='') as f:
            w=csv.writer(f,delimiter='\t',lineterminator='\n')
            w.writerow(['number','package','command','file'])
            w.writerows(rows)
        from figures import draw
        draw(data,here)
if __name__=='__main__':
    main()
