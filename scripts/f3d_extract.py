import sys, os, zipfile, json, io

srcDir = r"C:\Users\vsantoro\AppData\Local\Autodesk\Autodesk Fusion 360\D6STQTYW4ULUKNCK\W.login\F"
outRoot = r"C:\Users\vsantoro\AppData\Local\Temp\f3d_decoded"

files = [
    "_AirFryer - Primary Assembly.de4be469-4dcb-49fb-9e86-bade56f7d837.f3d",
    "_Generative Bottom Shaft Clamp.af698dcd-f82d-4ecd-8630-f994cbb20f93.f3d",
    "_Basket - Part.c54e007a-c71d-4126-8c7d-f3d7b26b8a6a.f3d",
    "_InternalPCB.04fc6ce1-65cd-49b9-a36b-46bee1e7a6e7.f3d",
]

os.makedirs(outRoot, exist_ok=True)

def try_text(b):
    # UTF-8
    try:
        t = b.decode('utf-8')
        printable = sum(1 for c in t if 32 <= ord(c) <= 126 or c in '\r\n\t')
        if len(t) and printable / len(t) >= 0.85:
            return ('utf8', t)
    except Exception:
        pass
    # UTF-16LE
    try:
        t = b.decode('utf-16-le')
        printable = sum(1 for c in t if 32 <= ord(c) <= 126 or c in '\r\n\t')
        if len(t) and printable / len(t) >= 0.7:
            return ('utf16le', t)
    except Exception:
        pass
    return (None, None)

for f in files:
    src = os.path.join(srcDir, f)
    if not os.path.exists(src):
        print(f"NOT FOUND: {f}")
        continue
    name = os.path.splitext(f)[0]
    outdir = os.path.join(outRoot, name)
    os.makedirs(outdir, exist_ok=True)
    print("=" * 70)
    print(f"FILE: {name}")
    try:
        zf = zipfile.ZipFile(src, 'r')
    except Exception as e:
        print(f"  cannot open zip: {e}")
        continue
    infos = zf.infolist()
    methods = {}
    for zi in infos:
        methods[zi.compress_type] = methods.get(zi.compress_type, 0) + 1
    print(f"  entries={len(infos)}  methods={methods}")
    # Extract all
    extract_ok = 0
    extract_fail = 0
    for zi in infos:
        if zi.is_dir() or zi.filename.endswith('/'):
            continue
        target = os.path.join(outdir, zi.filename.replace('/', os.sep))
        try:
            data = zf.read(zi)
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with open(target, 'wb') as fh:
                fh.write(data)
            extract_ok += 1
        except Exception as e:
            extract_fail += 1
            print(f"  FAIL {zi.filename}: {e}")
    print(f"  extracted {extract_ok} files, {extract_fail} failures")
    zf.close()

    # Inspect metadata
    for meta in ["Properties.dat", "ComponentReferenceData.json", "Manifest.dat"]:
        p = os.path.join(outdir, meta)
        if not os.path.exists(p):
            continue
        with open(p, 'rb') as fh:
            b = fh.read()
        print(f"  --- {meta} ({len(b)} bytes) ---")
        enc, t = try_text(b)
        if t is not None:
            print(f"    [{enc}] " + t[:600].replace('\r', '\\r'))
        else:
            print("    BIN: " + ' '.join(f'{x:02X}' for x in b[:64]))
        if meta.endswith('.dat'):
            # Also try JSON-ish
            pass
    # Inner manifest
    inner = os.path.join(outdir, "FusionAssetName[Active]", "Manifest.dat")
    if os.path.exists(inner):
        with open(inner, 'rb') as fh:
            b = fh.read()
        print(f"  --- FusionAssetName[Active]/Manifest.dat ({len(b)} bytes) ---")
        enc, t = try_text(b)
        if t is not None:
            print(f"    [{enc}] " + t[:600].replace('\r', '\\r'))
        else:
            print("    BIN: " + ' '.join(f'{x:02X}' for x in b[:64]))

print("\nDONE. Output root:", outRoot)
