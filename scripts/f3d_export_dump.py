import os, re, json, csv, struct, zipfile, math
from collections import Counter, defaultdict

TMP   = r"C:\Users\vsantoro\AppData\Local\Temp"
ROOT  = os.path.join(TMP, "f3d_decoded")
OUT   = os.path.join(TMP, "f3d_dump")
os.makedirs(OUT, exist_ok=True)
GUID_RE = re.compile(r'[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}')

def scan_records(data):
    n=len(data); recs=[]; pos=0
    while pos+15<=n:
        L=struct.unpack_from('<I',data,pos)[0]
        if L==3:
            s=data[pos+4:pos+7]
            if s.isdigit():
                oid=struct.unpack_from('<Q',data,pos+7)[0]
                if oid<5_000_000:
                    recs.append((pos,s.decode(),oid)); pos+=15; continue
        pos+=1
    out=[]; last=-1
    for off,tag,oid in recs:
        if oid>=last and oid<=last+500000:
            out.append((off,tag,oid)); last=max(last,oid)
    return out

def lenpref_strings(payload, limit=200, maxchars=400):
    res=[]; pos=0; n=len(payload)
    while pos+4<=n and len(res)<limit:
        L=struct.unpack_from('<I',payload,pos)[0]
        if 1<=L<=maxchars and pos+4+L<=n:
            ch=payload[pos+4:pos+4+L]
            if all(32<=c<=126 for c in ch):
                res.append(ch.decode('latin1')); pos+=4+L; continue
        pos+=1
    return res

def plausible_doubles(payload, limit=4):
    out=[]; p=0
    while p+8<=len(payload) and len(out)<limit:
        d=struct.unpack_from('<d',payload,p)[0]
        if 1e-9 < abs(d) < 1e9 and d==d:
            out.append(round(d,6)); p+=8
        else: p+=1
    return out

# ---------------- 1) BulkStream records -> JSONL + profile ----------------
jsonl=open(os.path.join(OUT,"bulk_records.jsonl"),"w",encoding="utf-8")
prof=defaultdict(lambda: {"count":0,"strs":Counter(),"lens":[],"guid":0})
nrec=0
for proj in sorted(os.listdir(ROOT)):
    pdir=os.path.join(ROOT,proj)
    base=os.path.join(pdir,"FusionAssetName[Active]")
    if not os.path.isdir(base): continue
    for seg in sorted(os.listdir(base)):
        fp=os.path.join(base,seg,"BulkStream.dat")
        if not os.path.exists(fp): continue
        data=open(fp,'rb').read(); recs=scan_records(data)
        for i,(off,tag,oid) in enumerate(recs):
            end=recs[i+1][0] if i+1<len(recs) else len(data)
            payload=data[off+15:end]
            ss=lenpref_strings(payload)
            guids=sorted(set(GUID_RE.findall(payload.decode('latin1','ignore')))|set(GUID_RE.findall(payload.decode('utf-16-le','ignore'))))
            row={"project":proj,"segment":seg,"offset":off,"type_id":int(tag),"obj_id":oid,
                 "payload_len":len(payload),"strings":ss[:12],"guids":guids[:6],
                 "doubles":plausible_doubles(payload),
                 "head_hex":payload[:8].hex()}
            jsonl.write(json.dumps(row,ensure_ascii=False)+"\n")
            k=(seg,tag); p=prof[k]; p["count"]+=1; p["lens"].append(len(payload))
            for s in ss[:3]:
                if not GUID_RE.fullmatch(s): p["strs"][s]+=1
            p["guid"]+=len(guids)
            nrec+=1
jsonl.close()
print("Record esportati:",nrec)

with open(os.path.join(OUT,"typeid_profile.csv"),"w",newline="",encoding="utf-8") as f:
    w=csv.writer(f); w.writerow(["segment","type_id","records","avg_payload","min_payload","max_payload","guid_refs","top_payload_strings"])
    for (seg,tag),p in sorted(prof.items(), key=lambda x:(-x[1]["count"])):
        top=" | ".join(f"{s}({c})" for s,c in p["strs"].most_common(4))
        w.writerow([seg,tag,p["count"],round(sum(p["lens"])/len(p["lens"]),1),min(p["lens"]),max(p["lens"]),p["guid"],top])
print("typeid_profile.csv:",len(prof),"profili")

# ---------------- 2) .smt -> facce + vertici + superfici ----------------
SMTP=r"C:\Users\vsantoro\AppData\Local\Autodesk\Autodesk Fusion 360\D6STQTYW4ULUKNCK\W.login\Sim\ed7648caa4139ea8c7ceb73036872e36\scalaris\b8478ea7-e1e3-54b9-9efe-3f17fe641aad.file.smt"
raw=open(SMTP,'rb').read().decode('latin1'); lines=raw.splitlines()
chunks=[];cur=[];depth=0
for ln in lines[3:]:
    cur.append(ln); depth+=ln.count('{')-ln.count('}')
    if depth<=0 and ln.rstrip().endswith('#'):
        chunks.append(' '.join(x.strip() for x in cur)); cur=[]; depth=0
if cur: chunks.append(' '.join(cur))
TOK=re.compile(r'\S+')
R=[TOK.findall(c.replace('#','')) for c in chunks]
R=[t for t in R if t]
def kind(i): return R[i][0] if 0<=i<len(R) else None
def refs(t): return [int(x[1:]) for x in t[1:] if x.startswith('$') and x[1:].isdigit()]

faces=[i for i,t in enumerate(R) if t[0]=='face']
with open(os.path.join(OUT,"smt_faces.csv"),"w",newline="",encoding="utf-8") as f:
    w=csv.writer(f); w.writerow(["face_record","face_id","surface_record","surface_type","loop_record","coedges","scalaris_tag","sense"])
    for fi in faces:
        t=R[fi]; rr=refs(t)
        surfs=[x for x in rr if kind(x) and kind(x).endswith('-surface')]
        loops=[x for x in rr if kind(x)=='loop']
        # coedge ring length
        nco=0
        if loops:
            seen=set(); ci=None
            lt=R[loops[0]]
            ces=[x for x in refs(lt) if kind(x)=='coedge']
            ci=ces[0] if ces else None
            while ci is not None and ci not in seen:
                seen.add(ci); nco+=1
                cr=[x for x in refs(R[ci]) if kind(x)=='coedge' and x not in seen]
                # follow ring: prefer ref that points back to same loop
                nxt=None
                for x in cr:
                    if loops[0] in refs(R[x]): nxt=x; break
                ci=nxt if nxt is not None else (cr[0] if cr else None)
        tag=""
        for x in rr:
            if kind(x)=='string_attrib-name_attrib-gen-attrib' and 'ATTRIB_SCALARIS_TAG' in R[x]:
                k=R[x].index('ATTRIB_SCALARIS_TAG'); tag=R[x][k+2] if k+2<len(R[x]) else ''
        sense=t[-3] if len(t)>3 else ''
        w.writerow([fi, t[1].lstrip('$'), surfs[0] if surfs else '', kind(surfs[0]) if surfs else '',
                    loops[0] if loops else '', nco, tag, sense])

# vertices + points to csv
pts={}
for i,t in enumerate(R):
    if t[0]=='point':
        fl=[]
        for x in t[1:]:
            try: fl.append(float(x))
            except: pass
        if len(fl)>=3: pts[i]=fl[-3:]
with open(os.path.join(OUT,"smt_vertices.csv"),"w",newline="",encoding="utf-8") as f:
    w=csv.writer(f); w.writerow(["record","x","y","z"])
    for i,t in enumerate(R):
        if t[0]=='point' and i in pts:
            x,y,z=pts[i]; w.writerow([i,x,y,z])
print("smt_faces.csv:",len(faces),"facce; smt_vertices.csv:",len(pts))

# ---------------- 3) protein -> material aspects ----------------
mat=[]
for proj in sorted(os.listdir(ROOT)):
    pp=os.path.join(ROOT,proj,"FusionAssetName[Active]","ProteinAssets.BlobParts")
    if not os.path.isdir(pp): continue
    for fn in os.listdir(pp):
        fp=os.path.join(pp,fn)
        try: z=zipfile.ZipFile(fp)
        except Exception: continue
        names=z.namelist()
        for n in names:
            if n.endswith("InstanceProperties.bin"):
                b=z.read(n)
                ss=lenpref_strings(b, limit=500, maxchars=300)
                cur={"protein":fn,"schema":None,"aspect_guid":None,"aspect_name":None,"fields":[]}
                aspects=[]; a=cur
                for s in ss:
                    if s.endswith("Schema") and len(s)<40:
                        if a["schema"] is not None: aspects.append(a)
                        a={"protein":fn,"schema":s,"aspect_guid":None,"aspect_name":None,"fields":[]}
                    elif GUID_RE.fullmatch(s) and a["aspect_guid"] is None and a is not aspects[-1] if aspects else True:
                        if a["aspect_guid"] is None: a["aspect_guid"]=s
                        else: a["fields"].append(s)
                    else:
                        if a["aspect_name"] is None and len(s)<80 and not s.startswith(('0','1','2','3','4','5','6','7','8','9')):
                            a["aspect_name"]=s
                        else:
                            a["fields"].append(s)
                if a["schema"] is not None: aspects.append(a)
                mat.append({"project":proj,"protein":fn,"aspects":aspects})
        z.close()
json.dump(mat, open(os.path.join(OUT,"protein_props.json"),"w",encoding="utf-8"), indent=1)
print("protein_props.json:",len(mat),"protein")

# ---------------- 4) copia catalogo classi ----------------
cat=os.path.join(TMP,"ns_class_catalog.json")
if os.path.exists(cat):
    json.dump(json.load(open(cat,encoding="utf-8")), open(os.path.join(OUT,"ns_class_catalog.json"),"w",encoding="utf-8"), indent=1)

print("\nFILE PRODOTTI in",OUT)
for f in sorted(os.listdir(OUT)):
    print(f"   {f:28s} {os.path.getsize(os.path.join(OUT,f))/1024:8.1f} KB")
