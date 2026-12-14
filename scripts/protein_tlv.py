import os, zipfile, struct, re, json

root=r"C:\Users\vsantoro\AppData\Local\Temp\f3d_decoded"
proj="_Basket - Part.c54e007a-c71d-4126-8c7d-f3d7b26b8a6a"
pdir=os.path.join(root,proj,"FusionAssetName[Active]","ProteinAssets.BlobParts")
z=zipfile.ZipFile(os.path.join(pdir,sorted(os.listdir(pdir))[0]))
prefix="036C1000-9292-6102-589F-0F39CFFBDFE7/"

def printable(ch):
    return all(32<=c<=126 for c in ch)

def tlv(b):
    toks=[];pos=0;n=len(b)
    while pos+4<=n:
        v=struct.unpack_from('<I',b,pos)[0]
        # string?
        if 1<=v<=400 and pos+4+v<=n and printable(b[pos+4:pos+4+v]):
            toks.append((pos,'STR',b[pos+4:pos+4+v].decode('latin1'),v)); pos+=4+v; continue
        if 1<=v<=400 and pos+4+v*2<=n:
            try:
                t=b[pos+4:pos+4+v*2].decode('utf-16-le')
                if all(32<=ord(c)<=126 or c in '\r\n\t' for c in t):
                    toks.append((pos,'STRU',t,v)); pos+=4+v*2; continue
            except: pass
        # guid 16 bytes raw?
        if v==0xFFFFFFFF:
            toks.append((pos,'U32',v,4)); pos+=4; continue
        if v<100000:
            toks.append((pos,'U32',v,4)); pos+=4; continue
        toks.append((pos,'U32?',v,4)); pos+=4
    return toks

for name in ["DefinitionIteratorProperties.bin","InstanceProperties.bin","AssetTableOfContents.bin","StreamVersionTable"]:
    b=z.read(prefix+"AssetData/"+name)
    print("="*76)
    print(name, len(b),"bytes")
    t=tlv(b)
    for off,k,val,l in t[:180]:
        if k.startswith('STR'):
            print(f"  @{off:5d} {k:4s} L={l:<4d} {val!r}")
        else:
            print(f"  @{off:5d} {k:4s} {val}")
    print()

# ---- schemas ----
print("#"*76)
print("# SCHEMA XML — classi e proprietà")
for n in sorted(x for x in z.namelist() if '/Schemas/' in x and x.endswith('.xml')):
    x=z.read(n).decode('utf-8',errors='replace')
    print("\n"+"="*76)
    print(n.split('/')[-1], len(x),"chars")
    # extract element decls
    els=re.findall(r'<(?:xs:)?element[^>]*>',x)
    for e in els[:10]: print("   ",e[:160])
    # property names pattern like name="..." type="..."
    props=re.findall(r'name="([^"]+)"\s+type="([^"]+)"',x)
    print("   props:",props[:25])
