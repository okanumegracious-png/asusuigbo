"""Minimal QR Code encoder - byte mode, error-correction level M, versions 1-6.

Standard library only (no pip, no network). Supports payloads up to 106 bytes.
"""

_GF_EXP = [0] * 512
_GF_LOG = [0] * 256
_x = 1
for _i in range(255):
    _GF_EXP[_i] = _x
    _GF_LOG[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x11D
for _i in range(255, 512):
    _GF_EXP[_i] = _GF_EXP[_i - 255]

# (data codewords, ec codewords) per block, error-correction level M
_BLOCKS = {
    1: [(16, 10)],
    2: [(28, 16)],
    3: [(44, 26)],
    4: [(32, 18), (32, 18)],
    5: [(43, 24), (43, 24)],
    6: [(54, 32), (54, 32)],
}


def _mul(a, b):
    if a == 0 or b == 0:
        return 0
    return _GF_EXP[_GF_LOG[a] + _GF_LOG[b]]


def _rs_gen(n):
    g = [1]
    for i in range(n):
        nxt = g + [0]
        for j in range(len(g)):
            nxt[j + 1] ^= _mul(g[j], _GF_EXP[i])
        g = nxt
    return g


def _rs_rem(data, n):
    gen = _rs_gen(n)
    res = [0] * n
    for b in data:
        factor = b ^ res[0]
        res = res[1:] + [0]
        if factor:
            for i in range(n):
                res[i] ^= _mul(gen[i + 1], factor)
    return res


def size_for(version):
    return 17 + 4 * version


def _mask_bit(pat, r, c):
    if pat == 0:
        return (r + c) % 2 == 0
    if pat == 1:
        return r % 2 == 0
    if pat == 2:
        return c % 3 == 0
    if pat == 3:
        return (r + c) % 3 == 0
    if pat == 4:
        return ((r // 2) + (c // 3)) % 2 == 0
    if pat == 5:
        return ((r * c) % 2) + ((r * c) % 3) == 0
    if pat == 6:
        return (((r * c) % 2) + ((r * c) % 3)) % 2 == 0
    return (((r + c) % 2) + ((r * c) % 3)) % 2 == 0


def _format(mask):
    data = (0 << 3) | mask  # level M = 0b00
    rem = data
    for _ in range(10):
        rem = (rem << 1) ^ ((rem >> 9) * 0x537)
    return ((data << 10) | (rem & 0x3FF)) ^ 0x5412


def _codewords(payload, version):
    blocks = _BLOCKS[version]
    data_cap = sum(d for d, _ in blocks)
    bits = []

    def put(v, n):
        for i in range(n - 1, -1, -1):
            bits.append((v >> i) & 1)

    put(0b0100, 4)
    put(len(payload), 8)
    for b in payload:
        put(b, 8)
    if len(bits) > data_cap * 8:
        raise ValueError("payload does not fit version %d" % version)
    for _ in range(min(4, data_cap * 8 - len(bits))):
        bits.append(0)
    while len(bits) % 8:
        bits.append(0)
    data = []
    for i in range(0, len(bits), 8):
        v = 0
        for b in bits[i:i + 8]:
            v = (v << 1) | b
        data.append(v)
    pad = (0xEC, 0x11)
    k = 0
    while len(data) < data_cap:
        data.append(pad[k & 1])
        k += 1

    chunks = []
    pos = 0
    for d, ec in blocks:
        blk = data[pos:pos + d]
        pos += d
        chunks.append((blk, _rs_rem(blk, ec)))

    out = []
    for i in range(max(len(c[0]) for c in chunks)):
        for blk, _ in chunks:
            if i < len(blk):
                out.append(blk[i])
    for i in range(max(len(c[1]) for c in chunks)):
        for _, ecc in chunks:
            if i < len(ecc):
                out.append(ecc[i])
    return out


def _render(version, words, mask):
    n = size_for(version)
    m = [[0] * n for _ in range(n)]
    f = [[False] * n for _ in range(n)]

    def setf(x, y, dark):
        if 0 <= x < n and 0 <= y < n:
            m[y][x] = 1 if dark else 0
            f[y][x] = True

    for cx, cy in ((3, 3), (n - 4, 3), (3, n - 4)):
        for dy in range(-4, 5):
            for dx in range(-4, 5):
                d = max(abs(dx), abs(dy))
                setf(cx + dx, cy + dy, (d != 2) if d <= 3 else False)

    for i in range(8, n - 8):
        setf(i, 6, i % 2 == 0)
        setf(6, i, i % 2 == 0)

    if version >= 2:
        c = n - 7
        for dy in range(-2, 3):
            for dx in range(-2, 3):
                setf(c + dx, c + dy, max(abs(dx), abs(dy)) != 1)

    setf(8, 4 * version + 9, True)

    for i in range(6):
        setf(8, i, False)
    setf(8, 7, False)
    setf(8, 8, False)
    setf(7, 8, False)
    for i in range(6):
        setf(i, 8, False)
    for i in range(8):
        setf(n - 1 - i, 8, False)
    for i in range(8, 15):
        setf(8, n - 15 + i, False)

    bit = 0
    total = len(words) * 8
    inc = -1
    row = n - 1
    for col in range(n - 1, 0, -2):
        c = col - 1 if col <= 6 else col
        while True:
            for cc in (c, c - 1):
                if not f[row][cc]:
                    v = 0
                    if bit < total:
                        v = (words[bit >> 3] >> (7 - (bit & 7))) & 1
                    if _mask_bit(mask, row, cc):
                        v ^= 1
                    m[row][cc] = v
                    bit += 1
            row += inc
            if row < 0 or row >= n:
                row -= inc
                inc = -inc
                break

    fb = _format(mask)
    for i in range(6):
        m[i][8] = (fb >> i) & 1
    m[7][8] = (fb >> 6) & 1
    m[8][8] = (fb >> 7) & 1
    m[8][7] = (fb >> 8) & 1
    for i in range(9, 15):
        m[8][14 - i] = (fb >> i) & 1
    for i in range(8):
        m[8][n - 1 - i] = (fb >> i) & 1
    for i in range(8, 15):
        m[n - 15 + i][8] = (fb >> i) & 1
    return m, f


def _penalty(m, n):
    score = 0
    for r in range(n):
        run = 1
        for c in range(1, n):
            if m[r][c] == m[r][c - 1]:
                run += 1
            else:
                if run >= 5:
                    score += run - 2
                run = 1
        if run >= 5:
            score += run - 2
    for c in range(n):
        run = 1
        for r in range(1, n):
            if m[r][c] == m[r - 1][c]:
                run += 1
            else:
                if run >= 5:
                    score += run - 2
                run = 1
        if run >= 5:
            score += run - 2
    for r in range(n - 1):
        for c in range(n - 1):
            v = m[r][c]
            if v == m[r][c + 1] == m[r + 1][c] == m[r + 1][c + 1]:
                score += 3
    pat1 = [1, 0, 1, 1, 1, 0, 1, 0, 0, 0, 0]
    pat2 = [0, 0, 0, 0, 1, 0, 1, 1, 1, 0, 1]
    for r in range(n):
        for c in range(n - 10):
            seg = m[r][c:c + 11]
            if seg == pat1 or seg == pat2:
                score += 40
    for c in range(n):
        for r in range(n - 10):
            seg = [m[r + k][c] for k in range(11)]
            if seg == pat1 or seg == pat2:
                score += 40
    dark = sum(sum(r) for r in m)
    pct = dark * 100.0 / (n * n)
    score += int(abs(pct - 50) / 5) * 10
    return score


def encode(text):
    payload = text.encode("utf-8")
    version = None
    for v in sorted(_BLOCKS):
        if len(payload) <= sum(d for d, _ in _BLOCKS[v]) - 2:
            version = v
            break
    if version is None:
        raise ValueError("payload of %d bytes is too long for this encoder" % len(payload))
    words = _codewords(payload, version)
    best = None
    for mask in range(8):
        m, _f = _render(version, words, mask)
        p = _penalty(m, len(m))
        if best is None or p < best[0]:
            best = (p, m)
    return version, best[1]


def self_check():
    """Geometric cross-check: free modules must equal the codeword budget."""
    for v, blocks in sorted(_BLOCKS.items()):
        n = size_for(v)
        m, f = _render(v, _codewords(b"x" * 1, v), 0)
        free = sum(1 for r in range(n) for c in range(n) if not f[r][c])
        total = free // 8
        want = sum(d + e for d, e in blocks)
        if total != want:
            raise AssertionError("v%d: geometry says %d codewords, table says %d" % (v, total, want))
        if free % 8 != n and free % 8 > 7:
            raise AssertionError("v%d: leftover bits out of range" % v)
    return True


def to_svg(matrix, border=4, size_mm=25, label=""):
    n = len(matrix)
    dim = n + 2 * border
    parts = []
    for r in range(n):
        c = 0
        while c < n:
            if matrix[r][c]:
                start = c
                while c < n and matrix[r][c]:
                    c += 1
                w = c - start
                parts.append("M%d %dh%dv1h-%dz" % (start + border, r + border, w, w))
            else:
                c += 1
    esc = label.replace("&", "&amp;").replace("<", "&lt;").replace('"', "&quot;")
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="%dmm" height="%dmm" '
        'viewBox="0 0 %d %d" shape-rendering="crispEdges" role="img" '
        'aria-label="%s">'
        '<rect width="%d" height="%d" fill="#FFFFFF"/>'
        '<path d="%s" fill="#000000"/>'
        '</svg>'
    ) % (size_mm, size_mm, dim, dim, esc, dim, dim, "".join(parts))
