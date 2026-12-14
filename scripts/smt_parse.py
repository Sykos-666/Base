import re, sys, os, json
from collections import Counter, defaultdict

path = r"C:\Users\vsantoro\AppData\Local\Autodesk\Autodesk Fusion 360\D6STQTYW4ULUKNCK\W.login\Sim\ed7648caa4139ea8c7ceb73036872e36\scalaris\b8478ea7-e1e3-54b9-9efe-3f17fe641aad.file.smt"

raw = open(path, 'rb').read()
txt = raw.decode('latin1')

lines = txt.splitlines()
print("### HEADER")
for l in lines[:3]:
    print("   ", l.strip())
print("   totale righe:", len(lines), " bytes:", len(raw))

# Split records: a record ends at '#' that is the last non-space char of a line (brace depth 0)
chunks = []
cur = []
depth = 0
for ln in lines[3:]:
    cur.append(ln)
    # count braces to handle pcurve/spline blocks
    depth += ln.count('{') - ln.count('}')
    s = ln.rstrip()
    if depth <= 0 and s.endswith('#'):
        chunks.append('\n'.join(cur))
        cur = []
        depth = 0
if cur:
    chunks.append('\n'.join(cur))

print("\n### RECORD SPLIT:", len(chunks), "record")

TOK = re.compile(r'\S+')
records = []
for i, ch in enumerate(chunks):
    toks = TOK.findall(ch.replace('\n', ' ').replace('\t', ' '))
    if not toks:
        continue
    typ = toks[0]
    own = toks[1] if len(toks) > 1 else '-1'
    oid = None
    if own.startswith('$') and own[1:].isdigit():
        oid = int(own[1:])
    records.append({'i': i, 'type': typ, 'oid': oid, 'toks': toks, 'raw': ch})

cnt = Counter(r['type'] for r in records)
print("\n### TIPI ENTITA (top 60)")
for t, c in cnt.most_common(60):
    print(f"   {t:38s} {c}")

byid = {}
for r in records:
    if r['oid'] is not None:
        byid[r['oid']] = r

def refs(r):
    out = []
    for t in r['toks'][2:]:
        if t.startswith('$') and t[1:].isdigit():
            out.append(int(t[1:]))
    return out

def rtype(r):
    return r['type']

# topology walk
topo = ['body', 'lump', 'shell', 'face', 'loop', 'coedge', 'edge', 'vertex', 'point']
print("\n### CONTEGGI TOPOLOGICI")
for t in topo:
    print(f"   {t:10s} {cnt.get(t,0)}")

# attributes
attrs = defaultdict(int)
for r in records:
    if r['type'].endswith('-attrib'):
        attrs[r['type']] += 1
print("\n### ATTRIBUTI")
for t, c in sorted(attrs.items(), key=lambda x: -x[1]):
    print(f"   {t:46s} {c}")

# named attribs values
print("\n### ATTRIB_CUSTOM / string attrib campioni")
n = 0
for r in records:
    if r['type'] == 'ATTRIB_CUSTOM-attrib' and n < 10:
        print("   ", ' '.join(r['toks'][:24]))
        n += 1

names = []
for r in records:
    if 'ATTRIB_XACIS_NAME' in r['toks']:
        k = r['toks'].index('ATTRIB_XACIS_NAME')
        names.append(' '.join(r['toks'][k+1:k+8]).strip('#'))
print("\n### XACIS NAMES (primi 20 di %d)" % len(names))
for nm in names[:20]:
    print("   ", nm)

# bounding box from point entities
xs, ys, zs = [], [], []
for r in records:
    if r['type'] == 'point':
        vals = [t for t in r['toks'][2:] if not t.startswith('$') and t not in ('#',)]
        try:
            f = [float(v) for v in vals[:3]]
            if len(f) == 3:
                xs.append(f[0]); ys.append(f[1]); zs.append(f[2])
        except Exception:
            pass
print("\n### BBOX da 'point':", len(xs), "punti")
if xs:
    print(f"   X [{min(xs):.4f}, {max(xs):.4f}]")
    print(f"   Y [{min(ys):.4f}, {max(ys):.4f}]")
    print(f"   Z [{min(zs):.4f}, {max(zs):.4f}]")
    print(f"   dims {max(xs)-min(xs):.4f} x {max(ys)-min(ys):.4f} x {max(zs)-min(zs):.4f}")

print("\n### SURFACE TYPES")
for t, c in sorted(((t,c) for t,c in cnt.items() if t.endswith('-surface')), key=lambda x:-x[1]):
    print(f"   {t:30s} {c}")
print("\n### CURVE TYPES")
for t, c in sorted(((t,c) for t,c in cnt.items() if t.endswith('-curve') or t in ('straight-curve','ellipse-curve','intcurve-curve','pcurve','tcoedge-coedge')), key=lambda x:-x[1]):
    print(f"   {t:30s} {c}")

# Body -> lump -> shell -> face counts
print("\n### ALBERO BODY")
for r in records:
    if r['type'] == 'body':
        rs = refs(r)
        lumps = [byid[x] for x in rs if x in byid and byid[x]['type']=='lump']
        nfaces = 0
        for lp in lumps:
            for x in refs(lp):
                if x in byid and byid[x]['type']=='shell':
                    for y in refs(byid[x]):
                        if y in byid and byid[y]['type']=='face':
                            nfaces += 1
        nm = ''
        for x in refs(r):
            if x in byid and 'ATTRIB_XACIS_NAME' in byid[x]['toks']:
                k = byid[x]['toks'].index('ATTRIB_XACIS_NAME')
                nm = ' '.join(byid[x]['toks'][k+1:k+9])
        print(f"   body oid={r['oid']} lumps={len(lumps)} faces={nfaces} name={nm!r}")

# unique GUIDs
guids = set(re.findall(r'[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}', txt))
print("\n### GUID univoci:", len(guids))
for g in sorted(guids)[:10]:
    print("   ", g)

# SCALARIS tags
scal = re.findall(r'ATTRIB_SCALARIS_TAG @38 (\S+)', txt)
print("\n### SCALARIS TAG refs:", len(scal), "univoci:", len(set(scal)))
print("   esempio:", scal[:3])

# save compact type histogram json
out = {
  'bytes': len(raw),
  'records': len(records),
  'types': dict(cnt),
  'guids': sorted(guids),
}
open(r"C:\Users\vsantoro\AppData\Local\Temp\smt_summary.json", 'w', encoding='utf-8').write(json.dumps(out, indent=1))
print("\n[salvato smt_summary.json]")
