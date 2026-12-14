import os, struct

root = r"C:\Users\vsantoro\AppData\Local\Temp\f3d_decoded"
proj = "_Basket - Part.c54e007a-c71d-4126-8c7d-f3d7b26b8a6a"
base = os.path.join(root, proj, "FusionAssetName[Active]")

def is_print_ascii(b):
    return all(32 <= c <= 126 for c in b)

def tokenize(data, max_tokens=80):
    n = len(data)
    pos = 0
    gap_start = 0
    toks = []
    def flush_gap(end):
        if end > gap_start:
            g = data[gap_start:end]
            toks.append(('BIN', gap_start, len(g), g))
    while pos + 4 <= n and len(toks) < max_tokens:
        L = struct.unpack_from('<I', data, pos)[0]
        # ASCII string
        if 1 <= L <= 4000 and pos + 4 + L <= n and is_print_ascii(data[pos+4:pos+4+L]):
            flush_gap(pos)
            toks.append(('STRa', pos, L, data[pos+4:pos+4+L]))
            pos += 4 + L
            gap_start = pos
            continue
        # UTF-16LE string
        if 1 <= L <= 4000 and pos + 4 + L*2 <= n:
            chunk = data[pos+4:pos+4+L*2]
            try:
                t = chunk.decode('utf-16-le')
                if all(32 <= ord(c) <= 126 or c in '\r\n\t' for c in t):
                    flush_gap(pos)
                    toks.append(('STRu', pos, L, t))
                    pos += 4 + L*2
                    gap_start = pos
                    continue
            except Exception:
                pass
        pos += 1
    flush_gap(min(pos, n))
    return toks

def fmt_bin(b):
    n = len(b)
    parts = []
    if n >= 4:
        parts.append(f"u32={struct.unpack_from('<I',b,0)[0]}")
    if n >= 8:
        parts.append(f"u64={struct.unpack_from('<Q',b,0)[0]}")
        d = struct.unpack_from('<d',b,0)[0]
        if abs(d) < 1e9:
            parts.append(f"f64={d:.6g}")
    hexs = ' '.join(f'{x:02X}' for x in b[:24])
    return f"BIN[{n}] {hexs}" + (f" | {', '.join(parts)}" if parts else "")

for seg in ["FusionBrowserSegmentType1", "FusionACTSegmentType1", "FusionDesignSegmentType1"]:
    d = os.path.join(base, seg)
    if not os.path.isdir(d):
        continue
    for fn in ["BulkStream.dat", "MetaStream.dat"]:
        fp = os.path.join(d, fn)
        if not os.path.exists(fp):
            continue
        data = open(fp, 'rb').read()
        print("=" * 80)
        print(f"### {seg}/{fn}  ({len(data)} bytes)")
        toks = tokenize(data, max_tokens=60)
        for kind, off, ln, val in toks:
            if kind == 'BIN':
                print(f"  @{off:6d}  {fmt_bin(val)}")
            else:
                enc = 'A' if kind == 'STRa' else 'U'
                sval = val if isinstance(val, str) else val.decode('latin1')
                print(f"  @{off:6d}  S{enc} L={ln:<4d} {sval!r}")
        print()
