"""f3d_tokenize.py -- tokenizzatore degli stream BulkStream di Fusion 360.

Uso come modulo:
    import f3d_tokenize as F
    recs = F.read_stream(path)        # [(type_id, obj_id, payload), ...]
    toks = F.tokenize(payload, ids)   # [('str'|'str16'|'ref'|'f64'|'u32'|'u64'|'u8', valore), ...]

Uso da riga di comando:
    python f3d_tokenize.py <BulkStream.dat> <typeId> [n_token]
"""
import struct
import sys
from collections import Counter

HEADER = 15  # [u32 LE = 3][3 cifre ASCII][u64 LE objId]


def scan_records(data):
    """Individua i record per scansione di ancore: u32==3 + 3 cifre ASCII + u64 plausibile."""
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
    for off, tag, oid in hits:           # objId monotono non decrescente
        if oid >= last and oid <= last + 500_000:
            out.append((off, tag, oid))
            last = max(last, oid)
    return out


def read_stream(path):
    data = open(path, 'rb').read()
    rs = scan_records(data)
    recs = []
    for i, (off, tag, oid) in enumerate(rs):
        end = rs[i + 1][0] if i + 1 < len(rs) else len(data)
        recs.append((tag, oid, data[off + HEADER:end]))
    return recs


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
        # riferimento oggetto: u64 = (objId << 8) | kind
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
    """Tokenizza un payload. `ids` = set of objId validi nel segmento."""
    n = len(b)
    pos = 0
    out = []
    while pos < n:
        best = None
        for sc, kind, size, val in _candidates(b, pos, ids):
            score = sc * 10
            if pos + size < n:                      # lookahead: premia il taglio che resta leggibile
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
    """Firma strutturale: S=stringa ASCII, W=UTF-16, R=rif, F=f64, I=intero, B=byte."""
    m = {'str': 'S', 'str16': 'W', 'ref': 'R', 'f64': 'F', 'u32': 'I', 'u64': 'I'}
    rle = []
    for k, _ in tokens:
        s = m.get(k, 'B')
        if rle and rle[-1][0] == s:
            rle[-1][1] += 1
        else:
            rle.append([s, 1])
    return ' '.join(f"{k}*{n}" if n > 1 else k for k, n in rle)


def _main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 1
    recs = read_stream(argv[1])
    ids = {oid for _, oid, _ in recs}
    tag = argv[2]
    ntok = int(argv[3]) if len(argv) > 3 else 80
    sel = [r for r in recs if r[0] == tag]
    print(f"record totali={len(recs)}  typeId={tag}  istanze={len(sel)}")
    for t, oid, p in sel[:2]:
        print(f"\n-- objId={oid} len={len(p)}")
        for k, v in tokenize(p, ids)[:ntok]:
            if k == 'ref':
                print(f"   ref    objId={v >> 8} kind={v & 0xFF}")
            elif k in ('str', 'str16'):
                print(f"   {k:5s}  {v!r}")
            else:
                print(f"   {k:5s}  {v}")
    return 0


if __name__ == '__main__':
    raise SystemExit(_main(sys.argv))
