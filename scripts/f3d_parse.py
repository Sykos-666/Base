import os, struct, re, json

root = r"C:\Users\vsantoro\AppData\Local\Temp\f3d_decoded"
projects = [d for d in os.listdir(root) if os.path.isdir(os.path.join(root, d))]

def parse_lenprefixed_strings(data):
    """Walk bytes, emitting (offset, length, text, encoding) for printable runs and
    length-prefixed strings. Fallback-safe."""
    out = []
    # Detector for a length-prefixed string at pos: returns (text, nbytes, enc) or None
    n = len(data)
    pos = 0
    while pos + 4 <= n:
        L = struct.unpack_from('<I', data, pos)[0]
        if 1 <= L <= 4000 and pos + 4 + L <= n:
            # try ASCII
            chunk = data[pos+4:pos+4+L]
            if all(32 <= c <= 126 or c in (9,10,13) for c in chunk):
                out.append((pos, L, chunk.decode('latin1'), 'ascii'))
                pos += 4 + L
                continue
            # try UTF-16LE
            if pos + 4 + L*2 <= n:
                chunk2 = data[pos+4:pos+4+L*2]
                try:
                    t = chunk2.decode('utf-16-le')
                    if all(32 <= ord(c) <= 126 or c in '\r\n\t' for c in t):
                        out.append((pos, L, t, 'utf16le'))
                        pos += 4 + L*2
                        continue
                except Exception:
                    pass
        pos += 1
    return out

def extract_strings(data, minlen=4):
    """Extract printable ASCII and UTF-16LE runs."""
    res = []
    # ASCII runs
    cur = []
    for i, c in enumerate(data):
        if 32 <= c <= 126:
            cur.append(chr(c))
        else:
            if len(cur) >= minlen:
                res.append((''.join(cur), i - len(cur), 'a'))
            cur = []
    if len(cur) >= minlen:
        res.append((''.join(cur), len(data)-len(cur), 'a'))
    # UTF-16LE runs
    try:
        t = data.decode('utf-16-le', errors='ignore')
        cur = []
        start = 0
        for i, ch in enumerate(t):
            if 32 <= ord(ch) <= 126:
                if not cur:
                    start = i
                cur.append(ch)
            else:
                if len(cur) >= minlen:
                    res.append((''.join(cur), start*2, 'u'))
                cur = []
        if len(cur) >= minlen:
            res.append((''.join(cur), start*2, 'u'))
    except Exception:
        pass
    res.sort(key=lambda x: x[1])
    return res

for p in sorted(projects):
    pdir = os.path.join(root, p)
    print("=" * 78)
    print("PROGETTO:", p)
    # Manifest parse
    mpath = os.path.join(pdir, "Manifest.dat")
    if os.path.exists(mpath):
        with open(mpath, 'rb') as f:
            b = f.read()
        parsed = parse_lenprefixed_strings(b)
        print(f"\n[Manifest.dat radice] {len(b)} bytes, {len(parsed)} stringhe length-prefixed:")
        for off, L, t, enc in parsed[:60]:
            print(f"   @{off:5d} L={L:4d} [{enc}] {t!r}")
    # Properties
    ppath = os.path.join(pdir, "Properties.dat")
    if os.path.exists(ppath):
        with open(ppath, 'rb') as f:
            b = f.read()
        if len(b) >= 4:
            L = struct.unpack_from('<I', b, 0)[0]
            body = b[4:4+L]
            try:
                j = json.loads(body.decode('utf-8'))
                print(f"\n[Properties.dat] JSON: {json.dumps(j, indent=2)[:400]}")
            except Exception as e:
                print(f"\n[Properties.dat] raw: {b[:200]}")
    # Inner manifest
    inner = os.path.join(pdir, "FusionAssetName[Active]", "Manifest.dat")
    if os.path.exists(inner):
        with open(inner, 'rb') as f:
            b = f.read()
        parsed = parse_lenprefixed_strings(b)
        print(f"\n[FusionAssetName[Active]/Manifest.dat] {len(b)} bytes, stringhe:")
        for off, L, t, enc in parsed[:40]:
            print(f"   @{off:5d} L={L:4d} [{enc}] {t!r}")
    # Structure: list dirs and file counts/sizes
    print("\n[Struttura file estratti]")
    for dirpath, dirnames, filenames in os.walk(pdir):
        rel = os.path.relpath(dirpath, pdir)
        if filenames:
            total = sum(os.path.getsize(os.path.join(dirpath, fn)) for fn in filenames)
            exts = {}
            for fn in filenames:
                ext = os.path.splitext(fn)[1].lower()
                exts[ext] = exts.get(ext, 0) + 1
            print(f"   {rel}: {len(filenames)} files, {total/1024:.1f} KB, ext={exts}")
    print()
