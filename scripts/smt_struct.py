import re, json
from collections import Counter
SMTP=r"C:\Users\vsantoro\AppData\Local\Autodesk\Autodesk Fusion 360\D6STQTYW4ULUKNCK\W.login\Sim\ed7648caa4139ea8c7ceb73036872e36\scalaris\b8478ea7-e1e3-54b9-9efe-3f17fe641aad.file.smt"
raw=open(SMTP,'rb').read().decode('latin1'); lines=raw.splitlines()
chunks=[];cur=[];depth=0
for ln in lines[3:]:
    cur.append(ln); depth+=ln.count('{')-ln.count('}')
    if depth<=0 and ln.rstrip().endswith('#'):
        chunks.append(' '.join(x.strip() for x in cur)); cur=[]; depth=0
TOK=re.compile(r'\S+')
R=[TOK.findall(c.replace('#','')) for c in chunks]
R=[t for t in R if t]
def kind(i): return R[i][0] if 0<=i<len(R) else 'OOB'
def refs(t): return [int(x[1:]) for x in t[1:] if x.startswith('$') and x[1:].isdigit()]

for typ in ['body','lump','shell','face','loop','coedge','edge','vertex','point']:
    ex=[t for t in R if t[0]==typ][:1]
    for t in ex:
        print(f"{typ:7s} {t[0]} refs -> {[(x,kind(x)) for x in refs(t)]}   toks={t[:14]}")

print("\n### loop per face (via loop's face ref)")
loops=[i for i,t in enumerate(R) if t[0]=='loop']
lpf=Counter()
for li in loops:
    fr=[x for x in refs(R[li]) if kind(x)=='face']
    lpf[fr[0] if fr else -1]+=1
dist=Counter(lpf.values())
print("distribuzione loop/faccia:",dict(sorted(dist.items())))
print("facce:",len([1 for t in R if t[0]=='face']),"loop:",len(loops))

print("\n### coedge per loop (via coedge's loop ref)")
co=[i for i,t in enumerate(R) if t[0]=='coedge']
cpl=Counter()
for ci in co:
    lr=[x for x in refs(R[ci]) if kind(x)=='loop']
    cpl[lr[0] if lr else -1]+=1
print("coedge totali:",len(co),"loop con coedge:",len(cpl))
vals=[v for k,v in cpl.items() if k!=-1]
print("coedge/loop: min",min(vals),"max",max(vals),"media",round(sum(vals)/len(vals),2))

print("\n### superficie per faccia")
s=Counter()
for t in R:
    if t[0]=='face':
        sf=[x for x in refs(t) if kind(x).endswith('-surface')]
        s[kind(sf[0]) if sf else 'NONE']+=1
print(dict(s))

print("\n### edge refs kinds (primi 3)")
for t in [x for x in R if x[0]=='edge'][:3]:
    print("  ", [(x,kind(x)) for x in refs(t)])

print("\n### vertex/point chain")
for t in [x for x in R if x[0]=='vertex'][:3]:
    print("  vertex", [(x,kind(x)) for x in refs(t)])
