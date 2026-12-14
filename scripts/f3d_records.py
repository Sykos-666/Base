import os, struct, re

root = r"C:\Users\vsantoro\AppData\Local\Temp\f3d_decoded"
proj = "_Basket - Part.c54e007a-c71d-4126-8c7d-f3d7b26b8a6a"
base = os.path.join(root, proj, "FusionAssetName[Active]")

GUID_RE = re.compile(r'[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}')

def find_lenpref_strings(data, start, end):
    """Yield (pos, enc, text) for length-prefixed strings within [start,end)."""
    pos = start
    out = []
    n = end
    while pos + 4 <= n:
        L = struct.unpack_from('<I', data, pos)[0]
        if 1 <= L <= 4000 and pos + 4 + L <= n:
            chunk = data[pos+4:pos+4+L]
            if all(32 <= c <= 126 for c in chunk):
                out.append((pos, 'A', chunk.decode('latin1')))
                pos += 4 + L
                continue
        if 1 <= L <= 4000 and pos + 4 + L*2 <= n:
            chunk = data[pos+4:pos+4+L*2]
            try:
                t = chunk.decode('utf-16-le')
                if all(32 <= ord(c) <= 126 or c in '\r\n\t' for c in t):
                    out.append((pos, 'U', t))
                    pos += 4 + L*2
                    continue
            except Exception:
                pass
        pos += 1
    return out

def parse_bulk(data):
    n = len(data)
    # find record starts: length-prefixed ASCII 3-digit string followed by small u64
    recs = []
    pos = 0
    while pos + 4 + 3 + 8 <= n:
        L = struct.unpack_from('<I', data, pos)[0]
        if L == 3:
            s = data[pos+4:pos+7]
            if all(48 <= c <= 57 for c in s):
                oid = struct.unpack_from('<Q', data, pos+7)[0]
                # plausible id: small-ish
                if oid < 10_000_000:
                    recs.append((pos, s.decode('ascii'), oid))
                    pos += 7 + 8
                    continue
        pos += 1
    # dedupe consecutive
    out = []
    last = None
    for r in recs:
        if last is None or r[1] != last[1] or r[2] != last[2]:
            out.append(r)
        last = r
    return out

def summarize_bulk(name, data, show=25):
    recs = parse_bulk(data)
    print("=" * 78)
    print(f"### {name} BulkStream ({len(data)} bytes) -> {len(recs)} record typeId/objId")
    from collections import Counter
    c = Counter(t for _, t, _ in recs)
    print("  Histogram typeId:", dict(sorted(c.items(), key=lambda x: -x[1])[:20]))
    for i, (off, tid, oid) in enumerate(recs[:show]):
        end = recs[i+1][0] if i+1 < len(recs) else len(data)
        payload = data[off+15:end]
        strs = find_lenpref_strings(data, off+15, end)
        # collect guids from both encodings
        guids = set()
        for enc in ('latin1', 'utf-16-le'):
            try:
                txt = payload.decode(enc, errors='ignore')
            except Exception:
                continue
            for m in GUID_RE.findall(txt):
                guids.add(m)
        # doubles in payload
        doubles = []
        p = 0
        while p + 8 <= len(payload) and len(doubles) < 4:
            d = struct.unpack_from('<d', payload, p)[0]
            if 1e-6 < abs(d) < 1e6:
                doubles.append(round(d, 5))
                p += 8
            else:
                p += 1
        pruned = [(e, t) for (_, e, t) in strs if not GUID_RE.fullmatch(t) and len(t) < 120]
        print(f"\n  rec[{i}] typeId={tid} objId={oid}  payloadLen={len(payload)}")
        if pruned[:8]:
            print("     strings:", [f"{e}:{t!r}" for e, t in pruned[:8]])
        if guids:
            print("     guids:", list(guids)[:5])
        if doubles:
            print("     doubles:", doubles)

def summarize_meta(name, data, show=40):
    print("=" * 78)
    print(f"### {name} MetaStream ({len(data)} bytes)")
    strs = find_lenpref_strings(data, 0, len(data))
    # build token list
    edges = []
    i = 0
    # collect guids in order from string tokens + raw
    seq = []
    for off, enc, t in strs:
        seq.append(t)
    # find 'Fusion' tags followed by two GUIDs => edge
    tags = Counter()
    for k in range(len(seq) - 2):
        a, b, c = seq[k], seq[k+1], seq[k+2]
        if GUID_RE.fullmatch(b) and GUID_RE.fullmatch(c):
            # relation tag is previous token a
            edges.append((a, b, c))
            tags[a] += 1
    print(f"  {len(strs)} string tokens; {len(edges)} GUID->GUID edges")
    print("  relation tag histogram:", dict(tags.most_common(15)))
    for a, b, c in edges[:show]:
        print(f"   [{a}]  {b}  ->  {c}")

from collections import Counter

for seg in ["FusionBrowserSegmentType1", "FusionACTSegmentType1", "FusionDesignSegmentType1"]:
    d = os.path.join(base, seg)
    if not os.path.isdir(d):
        continue
    bs = os.path.join(d, "BulkStream.dat")
    ms = os.path.join(d, "MetaStream.dat")
    if os.path.exists(bs):
        summarize_bulk(seg, open(bs, 'rb').read(), show=18)
    if os.path.exists(ms):
        summarize_meta(seg, open(ms, 'rb').read(), show=25)
    print()
