import os, re, glob, json
from collections import Counter, defaultdict

root = r"C:\Users\vsantoro\AppData\Local\Autodesk\webdeploy\production\39e8a3d5e919c70b05ef3ebfe9c6bfc8d9ee001e"
dlls = sorted(glob.glob(os.path.join(root,"Ns*10.dll")))
print("moduli Ns:", [os.path.basename(d) for d in dlls])

CLS = re.compile(rb'Ns::([A-Za-z0-9_]+)::([A-Za-z_][A-Za-z0-9_]*)\x00')
catalog = defaultdict(set)
perfile = {}
for p in dlls:
    b=open(p,'rb').read()
    found=set()
    for m in CLS.finditer(b):
        ns=m.group(1).decode(); cls=m.group(2).decode()
        if len(cls)>=3 and not cls.startswith(('_','~','operator')):
            found.add((ns,cls)); catalog[ns].add(cls)
    perfile[os.path.basename(p)]=found
    print(f"  {os.path.basename(p):24s} {len(found):5d} classi (ns::cls)")

allcls=sorted({c for s in catalog.values() for c in s})
print("\nclassi uniche (nome semplice):", len(allcls))
print("namespace:", {k:len(v) for k,v in sorted(catalog.items(), key=lambda x:-len(x[1]))})

print("\n### esempi per namespace")
for ns in ['CommonData','Comp','ACT','Browser','Sketch','Body','Geometry','Design','Types','DataModel','Scene','PIM']:
    if ns in catalog:
        print(f"  {ns}: {sorted(catalog[ns])[:18]}")

# interesting names
for key in ['AssetSettings','ProteinAssetManager','ComponentsRoot','PersistBrowserRoot','ACTTable','EntityGenesis','BodiesRoot','SketchesRoot','VisualAnalyses','UnitSystem','BrowserRoot','Root']:
    hits=sorted({c for c in allcls if key.lower() in c.lower()})
    print(f"\n  ~{key}: {hits[:12]}")

out={ns:sorted(v) for ns,v in catalog.items()}
open(r"C:\Users\vsantoro\AppData\Local\Temp\ns_class_catalog.json","w",encoding='utf-8').write(json.dumps(out,indent=1))
print("\n[salvato ns_class_catalog.json]")
