import os, zipfile
root=r"C:\Users\vsantoro\AppData\Local\Temp\f3d_decoded"
proj="_Basket - Part.c54e007a-c71d-4126-8c7d-f3d7b26b8a6a"
pdir=os.path.join(root,proj,"FusionAssetName[Active]","ProteinAssets.BlobParts")
z=zipfile.ZipFile(os.path.join(pdir,sorted(os.listdir(pdir))[0]))
prefix="036C1000-9292-6102-589F-0F39CFFBDFE7/Schemas/"
for n in ["PhysMatSchema.xml","StructuralMetalSchema.xml","ThermalSolidSchema.xml","PrismMetalSchema.xml","PrismCommonSchema.xml","GenericSchema.xml","CommonSchema.xml","RenderMaterialSchema.xml"]:
    x=z.read(prefix+n).decode('utf-8',errors='replace')
    print("="*80)
    print("FILE:",n,f"({len(x)} chars)")
    print(x)
