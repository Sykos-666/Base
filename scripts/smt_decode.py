import re, math, json
from collections import Counter, defaultdict

path = r"C:\Users\vsantoro\AppData\Local\Autodesk\Autodesk Fusion 360\D6STQTYW4ULUKNCK\W.login\Sim\ed7648caa4139ea8c7ceb73036872e36\scalaris\b8478ea7-e1e3-54b9-9efe-3f17fe641aad.file.smt"
raw = open(path,'rb').read().decode('latin1')
lines = raw.splitlines()

chunks=[];cur=[];depth=0
for ln in lines[3:]:
    cur.append(ln); depth += ln.count('{')-ln.count('}')
    if depth<=0 and ln.rstrip().endswith('#'):
        chunks.append(' '.join(x.strip() for x in cur)); cur=[]; depth=0
if cur: chunks.append(' '.join(cur))

TOK=re.compile(r'\S+')
R=[]
for i,ch in enumerate(chunks):
    t=[x for x in TOK.findall(ch) if x!='#']
    if not t: continue
    R.append({'i':i,'type':t[0],'toks':t})

def refs(r):
    return [int(x[1:]) for x in r['toks'][1:] if x.startswith('$') and x[1:].isdigit()]

def nums(r):
    out=[]
    for x in r['toks'][1:]:
        if x.startswith('$'): continue
        try: out.append(float(x))
        except: out.append(x)
    return out

print("records:", len(R))

# ---- point coords: point record is 'point $id attrib x y z' -> take last 3 floats before '#'
pts={}
for r in R:
    if r['type']=='point':
        fl=[]
        for x in r['toks'][1:]:
            try: fl.append(float(x))
            except: pass
        # skip leading -1 sentinels: coordinates are last three real floats
        pts[r['i']]=tuple(fl[-3:]) if len(fl)>=3 else None

nonnull=[p for p in pts.values() if p]
xs=[p[0] for p in nonnull]; ys=[p[1] for p in nonnull]; zs=[p[2] for p in nonnull]
print(f"\n### POINT: {len(pts)} totali, coordinate valide {len(nonnull)}")
print(f"   X [{min(xs):.3f}, {max(xs):.3f}]  span {max(xs)-min(xs):.3f}")
print(f"   Y [{min(ys):.3f}, {max(ys):.3f}]  span {max(ys)-min(ys):.3f}")
print(f"   Z [{min(zs):.3f}, {max(zs):.3f}]  span {max(zs)-min(zs):.3f}")

# ---- topology via chunk refs
def kind(i):
    return R[i]['type'] if 0 <= i < len(R) else None

bodies=[r for r in R if r['type']=='body']
print("\n### BODY DECODE")
for b in bodies:
    rr=refs(b)
    lump_idx=[x for x in rr if kind(x)=='lump']
    print(f" body @{b['i']} refs={[(x,kind(x)) for x in rr]}")
    for li in lump_idx:
        lr=refs(R[li])
        shell_idx=[x for x in lr if kind(x)=='shell']
        print(f"   lump @{li} refs={[(x,kind(x)) for x in lr]}")
        for si in shell_idx:
            sr=refs(R[si])
            f0=[x for x in sr if kind(x)=='face'][0] if [x for x in sr if kind(x)=='face'] else None
            print(f"     shell @{si} refs={[(x,kind(x)) for x in sr]}")
            # walk face chain
            faces=[]; seen=set(); fi=f0
            while fi is not None and fi not in seen:
                seen.add(fi); faces.append(fi)
                fr=refs(R[fi])
                # next face = first ref that is a face
                nxt=None
                for x in fr:
                    if kind(x)=='face': nxt=x; break
                fi=nxt
            print(f"     -> catena facce: {len(faces)}")
            # per-face surface + loops
            stype=Counter(); loopc=Counter(); bad=0
            total_loops=0; total_coedges=0
            for f in faces:
                fr=refs(R[f])
                surfs=[x for x in fr if kind(x) and kind(x).endswith('-surface')]
                stype[kind(surfs[0]) if surfs else 'NONE']+=1
                loops=[x for x in fr if kind(x)=='loop']
                if not loops:
                    # face refs point to first loop via chain? ensure loop detect
                    pass
                loopc[len(loops)]+=1
                for lp in loops:
                    total_loops+=1
                    lr2=refs(R[lp])
                    ce=[x for x in lr2 if kind(x)=='coedge']
                    # coedge chain
                    seen2=set(); ci=ce[0] if ce else None; cnt=0
                    while ci is not None and ci not in seen2:
                        seen2.add(ci); cnt+=1
                        cr=refs(R[ci])
                        nxt=[x for x in cr if kind(x)=='coedge' and x!=ci]
                        # next coedge is typically first ref in ring; pick one not visited
                        cand=[x for x in nxt if x not in seen2]
                        ci=cand[0] if cand else None
                    total_coedges+=cnt
            print(f"     superfici: {dict(stype)}")
            print(f"     loop/face (per face ref count): {dict(loopc)}  total loop={total_loops} coedge(ring)={total_coedges}")

# ---- surface parameter decode samples
print("\n### SUPERFICI — parametri (campioni)")
surf_defs={
 'plane-surface': ['origin(3)','normal(3)','u_dir(3)','sense'],
 'cone-surface': ['center(3)','axis(3)','major(3)','ratio','sine','cosine','...'],
 'sphere-surface': ['center(3)','axis(3)','radius','...'],
 'torus-surface': ['center(3)','axis(3)','major_radius','minor_radius','...'],
}
for st in ['plane-surface','cone-surface','sphere-surface','torus-surface','spline-surface']:
    ss=[r for r in R if r['type']==st][:2]
    for r in ss:
        vals=[x for x in r['toks'][1:] if x!='-1']
        print(f"  {st}: {' '.join(vals[:22])}")

print("\n### CURVE — parametri (campioni)")
for ct in ['straight-curve','ellipse-curve','intcurve-curve']:
    ss=[r for r in R if r['type']==ct][:3]
    for r in ss:
        vals=[x for x in r['toks'][1:] if x!='-1']
        print(f"  {ct}: {' '.join(vals[:16])}")

# ---- SCALARIS tags mapping on faces
print("\n### ATTRIB_SCALARIS_TAG per faccia (esempi)")
cnt=0
for r in R:
    if 'ATTRIB_SCALARIS_TAG' in r['toks']:
        k=r['toks'].index('ATTRIB_SCALARIS_TAG')
        print("  @%d -> %s" % (r['i'], ' '.join(r['toks'][k:k+6])))
        cnt+=1
        if cnt>=12: break

# ---- materials
print("\n### MATERIALI")
mats=set()
for r in R:
    if 'NEUTRON_Material_attrib_def' in r['toks']:
        k=r['toks'].index('NEUTRON_Material_attrib_def')
        mats.add(' '.join(r['toks'][k:k+4]))
print("  ", mats)

# ---- edge lengths from straight-curve endpoints
lengths=[]
for r in R:
    if r['type']=='straight-curve':
        fl=[]
        for x in r['toks'][1:]:
            try: fl.append(float(x))
            except: pass
        if len(fl)>=6:
            a=fl[-6:-3]; b=fl[-3:]
            lengths.append(math.dist(a,b))
print(f"\n### EDGE rettilinei: {len(lengths)}  lunghezza tot={sum(lengths):.3f}  min={min(lengths):.4f} max={max(lengths):.4f}")

json.dump({'points':len(pts),'nonnull':len(nonnull),'bbox':[min(xs),max(xs),min(ys),max(ys),min(zs),max(zs)],
 'types':dict(Counter(r['type'] for r in R))}, open(r"C:\Users\vsantoro\AppData\Local\Temp\smt_decode.json",'w'), indent=1)
print("\n[salvato smt_decode.json]")
