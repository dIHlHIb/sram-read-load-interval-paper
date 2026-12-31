"""Cross-check the paper, tables and figure labels against the numerical index."""
from pathlib import Path
from fractions import Fraction as Q
from collections import defaultdict
import csv
import hashlib
import subprocess
import os
from fnmatch import fnmatchcase
import re
import sys

base=Path(__file__).resolve().parent
if not __debug__:
    sys.exit("Enable assertions")
with (base/'NUMBERS.tsv').open() as f:
    r=csv.DictReader(f,delimiter='\t')
    assert r.fieldnames==['number','package','command','file']
    rows=list(r)
assert len({r['package'] for r in rows})==9
files={}
for line in (base/'INPUTS.sha256').read_text().splitlines():
    sig,name=line.split('  ',1)
    assert re.fullmatch('[0-9a-f]{64}',sig)
    assert not Path(name).is_absolute() and '..' not in Path(name).parts and name not in files
    files[name]=sig
if sys.argv[1:] in (['--inputs'],['--replay']):
    root=Path(os.environ['PACKAGES']).resolve()
    for name,sig in files.items():
        assert hashlib.sha256((root/name).read_bytes()).hexdigest()==sig,name
    print('PASS',len(files),'package input digests')
elif sys.argv[1:]:
    sys.exit('Usage: python3 -B verify.py [--inputs | --replay]')
values=defaultdict(set)
for row in rows:
    k=re.fullmatch(r'python3 -B derive.py ([A-Z])',row['command'])[1]
    assert not row['file'].startswith('/') and '..' not in row['file']
    name=row['package']+'/'+row['file']
    assert name in files or any(fnmatchcase(f,name) for f in files),name
    values[k].add(abs(Q(row['number'])))
if sys.argv[1:]==['--replay']:
    for k in values:
        cmd=f'python3 -B derive.py {k}'
        output=subprocess.check_output([sys.executable,'-B','derive.py',k],cwd=base,text=True)
        actual=[]
        for line in output.splitlines():
            if not line.startswith(k+'\t'):
                continue
            _,v,description,pkg,f=line.split('\t')
            actual.append((v,pkg,cmd,f))
        expected=[tuple(row.values()) for row in rows if row['command']==cmd]
        assert actual==expected, (k,set(actual)^set(expected))
        print('PASS',cmd,len(expected),'rows',flush=True)
text=(base/'paper.tex').read_text()
assert 'produced by AI and has not been reviewed by humans' in text
assert len(set(re.findall(r'\\paperref\{\d+\}\{(https://[^{}]+)\}',text)))==10
body=text.split(r'\begin{document}')[1].split(r'\sub{References}')[0]
assert text.count(r'\end{document}')==1 and text.rstrip().endswith(r'\end{document}')
pages=body.split(r'\page{')
assert 8<=len(pages)<=12
total=0
for i,page in enumerate(pages,1):
    keys=set(re.findall('[A-Z]', ''.join(re.findall(r'\\tagg\{([^}]+)\}',page))))
    assert keys<=set(values)
    known={Q(0),Q(1),Q(2)} # identities, signs, subscripts and dimensionless math
    for k in keys:
        known.update(values[k])
    for var in re.findall(r'\\input\{(\w+).tex\}',page):
        page+='\n'+(base/(var+'.tex')).read_text()
    # Count printed picture labels only. Drawing coordinates and type sizes are layout.
    for var in re.findall(r'\\fig\{(\w+)\}',page):
        pic=(base/(var+'.tex')).read_text()
        for label in re.findall(r'\\makebox.*?\\color\{[a-z]+\}(.+)\}\}',pic):
            page+='\n'+label
    page=re.sub(r'\\liter\{[^}]+\}|\\fig\{\w+\}\{\d+\}|Table \d+|Theorem \d+|\\fontsize\{.*?\}\{.*?\}|[\d.]+pt|BSIM4|binary64','',page)
    page=re.sub(r'(?<=\d),(?=\d{3}(?!\d))','',page)
    numerals=re.findall(r'\d+\.\d+|(?<![\d.])\.\d+|\d+',page)
    wrong={x for x in numerals if abs(Q(x)) not in known}
    assert not wrong, (i,keys,wrong)
    total+=len(numerals)
print('PASS quantitative token coverage,',len(rows),'index rows and',len(pages),'source pages')
print('Membership checks catch missing values. They do not verify signs, units or reasoning.')
