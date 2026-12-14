"""f3d_class_map.py -- rigenera la mappatura classe per classe dei BulkStream.

Produce in <out>:
    class_layouts.json   una scheda per (segmento, typeId)
    class_families.json  raggruppamento per firma strutturale
    class_graph.csv      archi classe -> classe (ref = (objId<<8)|kind)

Uso:
    python f3d_class_map.py <cartella_estratta_dei_f3d> <cartella_output>

La cartella di input deve contenere, per ogni documento, il percorso
    <doc>/FusionAssetName[Active]/<segmento>/BulkStream.dat
"""
import os
import struct
import sys
import json
from collections import Counter, defaultdict

HEADER = 15


def scan_records(data):
    n = len(data)
    hits = []
    pos = 0
    while pos + HEADER <= n:
        if struct.unpack_from('<I', data, pos)[0] == 3 and data[pos + 4:pos + 7].isdigit():
            oid = struct.unpack_from('<Q', data, pos + 7)[0]
            if oid < 5_000_000:
                hits.append((pos, data[pos + 4:pos + 7].decode(), oid))
                pos += HEADER
                continue
        pos += 1
    out = []
    last = -1
    for off, tag, oid in hits:
        if oid >= last and oid <= last + 500_000:
            out.append((off, tag, oid))
            last = max(last, oid)
    return out


def load(root):
    streams = {}
    for proj in sorted(os.listdir(root)):
        base = os.path.join(root, proj, "FusionAssetName[Active]")
        if not os.path.isdir(base):
            continue
        for seg in sorted(os.listdir(base)):
            fp = os.path.join(base, seg, "BulkStream.dat")
            if not os.path.exists(fp):
                continue
            data = open(fp, 'rb').read()
            rs = scan_records(data)
            recs = []
            for i, (off, tag, oid) in enumerate(rs):
                end = rs[i + 1][0] if i + 1 < len(rs) else len(data)
                recs.append((tag, oid, data[off + HEADER:end]))
            streams[(proj, seg)] = recs
    return streams


# --- tokenizzatore (identico a f3d_tokenize) -------------------------------
def _printable(bs):
    return all(32 <= c <= 126 for c in bs)


def _candidates(b, pos, ids):
    n = len(b)
    c = []
    if pos + 4 <= n:
        L = struct.unpack_from('<I', b, pos)[0]
        if 0 <= L <= 400 and pos + 4 + L <= n and (L == 0 or _printable(b[pos + 4:pos + 4 + L])):
            c.append((10 if L == 0 else 9, 'str', 4 + L,
                      '' if L == 0 else b[pos + 4:pos + 4 + L].decode('latin1')))
        if 1 <= L <= 200 and pos + 4 + 2 * L <= n:
            bs = b[pos + 4:pos + 4 + 2 * L]
            if all(bs[i] == 0 for i in range(1, len(bs), 2)) and _printable(bs[0::2]):
                c.append((11, 'str16', 4 + 2 * L, bs[0::2].decode('latin1')))
    if pos + 8 <= n:
        v = struct.unpack_from('<Q', b, pos)[0]
        if v >= 256 and (v >> 8) in ids and (v & 0xFF) <= 8:
            c.append((12, 'ref', 8, v))
        d = struct.unpack_from('<d', b, pos)[0]
        if d == d and abs(d) != float('inf') and (d == 0.0 or 1e-9 < abs(d) < 1e9):
            c.append((6 if v >= 1 << 24 else 2, 'f64', 8, d))
        if v < (1 << 40):
            c.append((5, 'u64', 8, v))
    if pos + 4 <= n:
        w = struct.unpack_from('<I', b, pos)[0]
        if w < (1 << 24):
            c.append((7, 'u32', 4, w))
    if pos < n:
        c.append((1, 'u8', 1, b[pos]))
    return c


def tokenize(b, ids):
    n = len(b)
    pos = 0
    out = []
    while pos < n:
        best = None
        for sc, kind, size, val in _candidates(b, pos, ids):
            score = sc * 10
            if pos + size < n:
                nxt = _candidates(b, pos + size, ids)
                if nxt:
                    score += max(x[0] for x in nxt)
            if kind == 'u8':
                score -= 12
            if best is None or score > best[0]:
                best = (score, kind, size, val)
        _, kind, size, val = best
        out.append((kind, val))
        pos += size
    return out


def skeleton(tokens):
    m = {'str': 'S', 'str16': 'W', 'ref': 'R', 'f64': 'F', 'u32': 'I', 'u64': 'I'}
    rle = []
    for k, _ in tokens:
        s = m.get(k, 'B')
        if rle and rle[-1][0] == s:
            rle[-1][1] += 1
        else:
            rle.append([s, 1])
    return ' '.join(f"{k}*{n}" if n > 1 else k for k, n in rle)


SEGCODE = {'FusionDesignSegmentType1': 'D', 'FusionACTSegmentType1': 'A',
           'FusionBrowserSegmentType1': 'B'}


def main(root, out):
    S = load(root)
    prof = defaultdict(lambda: {'instances': 0, 'lengths': Counter(), 'skels': Counter(),
                                'strings': Counter(), 'projects': set()})
    graph = Counter()
    for (proj, seg), recs in S.items():
        oid2type = {oid: tag for tag, oid, _ in recs}
        ids = set(oid2type)
        for tag, oid, p in recs:
            d = prof[(seg, tag)]
            d['instances'] += 1
            d['lengths'][len(p)] += 1
            d['projects'].add(proj.split('.de')[0])
            t = tokenize(p, ids)
            d['skels'][skeleton(t)] += 1
            for k, v in t:
                if k in ('str', 'str16') and v:
                    d['strings'][v] += 1
                elif k == 'ref':
                    dst = oid2type.get(v >> 8)
                    if dst is not None and dst != tag:
                        graph[(seg, tag, dst)] += 1

    layouts = []
    for (seg, tag), d in sorted(prof.items(), key=lambda kv: (kv[0][0], int(kv[0][1]))):
        modal = d['lengths'].most_common(1)[0]
        top = d['skels'].most_common(1)[0]
        layouts.append({
            'segment': seg, 'type_id': int(tag), 'instances': d['instances'],
            'projects': sorted(d['projects']),
            'payload_len_modal': modal[0], 'payload_len_modal_count': modal[1],
            'payload_len_distinct': len(d['lengths']),
            'payload_len_range': [min(d['lengths']), max(d['lengths'])],
            'skeleton': top[0], 'skeleton_share': round(top[1] / d['instances'], 3),
            'key_strings': [s for s, _ in d['strings'].most_common(6)],
        })
    json.dump(layouts, open(os.path.join(out, "class_layouts.json"), 'w', encoding='utf-8'), indent=1)

    # famiglie
    fam = defaultdict(list)
    for x in layouts:
        fam[(x['segment'], x['skeleton'])].append(x)
    families = []
    counter = defaultdict(int)
    for (seg, sk), v in sorted(fam.items(), key=lambda kv: -sum(y['instances'] for y in kv[1])):
        counter[seg] += 1
        lens = Counter()
        for y in v:
            lens[y['payload_len_modal']] += y['payload_len_modal_count']
        strs = []
        for y in v:
            for s in y['key_strings']:
                if s not in strs:
                    strs.append(s)
        families.append({
            'family': f"{SEGCODE.get(seg, 'X')}{counter[seg]:02d}",
            'segment': seg, 'skeleton': sk,
            'type_ids': sorted(y['type_id'] for y in v),
            'classes': len(v), 'records': sum(y['instances'] for y in v),
            'payload_len_modes': dict(lens.most_common(4)),
            'sample_strings': strs[:5],
        })
    json.dump(families, open(os.path.join(out, "class_families.json"), 'w', encoding='utf-8'), indent=1)

    with open(os.path.join(out, "class_graph.csv"), 'w', newline='', encoding='utf-8') as f:
        f.write("segment,src_type_id,dst_type_id,edges\n")
        for (seg, s, t), n in sorted(graph.items(), key=lambda kv: -kv[1]):
            f.write(f"{seg},{s},{t},{n}\n")

    print(f"classi={len(layouts)}  famiglie={len(families)}  archi={len(graph)}")


if __name__ == '__main__':
    if len(sys.argv) < 3:
        print(__doc__)
        raise SystemExit(1)
    main(sys.argv[1], sys.argv[2])
