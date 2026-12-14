"""Round-trip self-test for qrlib (run: python selftest.py).

Verifies: geometry/codeword budget, format bits, mask recovery, data codeword
round-trip, Reed-Solomon validity, and payload recovery.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import qrlib


def rs_is_valid(words, ec_len):
    for i in range(ec_len):
        a = qrlib._GF_EXP[i]
        acc = 0
        for w in words:
            acc = qrlib._mul(acc, a) ^ w
        if acc != 0:
            return False
    return True


def read_format(m):
    fb = 0
    for i in range(6):
        fb |= (m[i][8] & 1) << i
    fb |= (m[7][8] & 1) << 6
    fb |= (m[8][8] & 1) << 7
    fb |= (m[8][7] & 1) << 8
    for i in range(9, 15):
        fb |= (m[8][14 - i] & 1) << i
    return fb


def read_words(version, m, f, mask):
    n = len(m)
    bits = []
    inc = -1
    row = n - 1
    for col in range(n - 1, 0, -2):
        c = col - 1 if col <= 6 else col
        while True:
            for cc in (c, c - 1):
                if not f[row][cc]:
                    bits.append(m[row][cc] ^ (1 if qrlib._mask_bit(mask, row, cc) else 0))
            row += inc
            if row < 0 or row >= n:
                row -= inc
                inc = -inc
                break
    out = []
    for i in range(0, len(bits) - 7, 8):
        v = 0
        for b in bits[i:i + 8]:
            v = (v << 1) | b
        out.append(v)
    return out


def deinterleave(words, blocks):
    data_lens = [d for d, _ in blocks]
    ec_lens = [e for _, e in blocks]
    data_cols = [[] for _ in blocks]
    ec_cols = [[] for _ in blocks]
    idx = 0
    for i in range(max(data_lens)):
        for bi, d in enumerate(data_lens):
            if i < d:
                data_cols[bi].append(words[idx])
                idx += 1
    for i in range(max(ec_lens)):
        for bi, e in enumerate(ec_lens):
            if i < e:
                ec_cols[bi].append(words[idx])
                idx += 1
    return data_cols, ec_cols


def check(text):
    version, m = qrlib.encode(text)
    data5 = ((read_format(m) ^ 0x5412) >> 10) & 0x1F
    mask = data5 & 7
    if (data5 >> 3) != 0:
        raise AssertionError("expected EC level M")
    words = qrlib._codewords(text.encode("utf-8"), version)
    _m, f = qrlib._render(version, words, mask)
    got = read_words(version, m, f, mask)
    if got[:len(words)] != words:
        raise AssertionError("data codewords do not round-trip")

    blocks = qrlib._BLOCKS[version]
    data_cols, ec_cols = deinterleave(got[:len(words)], blocks)
    for bi, (d, e) in enumerate(blocks):
        if not rs_is_valid(data_cols[bi] + ec_cols[bi], e):
            raise AssertionError("block %d is not a valid RS codeword" % bi)

    stream = [w for col in data_cols for w in col]
    bits = []
    for w in stream:
        for i in range(7, -1, -1):
            bits.append((w >> i) & 1)
    if bits[0:4] != [0, 1, 0, 0]:
        raise AssertionError("not byte mode")
    ln = 0
    for b in bits[4:12]:
        ln = (ln << 1) | b
    out = bytearray()
    for k in range(ln):
        v = 0
        for b in bits[12 + k * 8:12 + k * 8 + 8]:
            v = (v << 1) | b
        out.append(v)
    if out.decode("utf-8") != text:
        raise AssertionError("payload mismatch")
    return version, len(m), mask


if __name__ == "__main__":
    qrlib.self_check()
    for t in ["https://sound.ndewolittleone.com/a",
              "https://sound.ndewolittleone.com/i-dot",
              "https://sound.ndewolittleone.com/n-dot",
              "https://ndewolittleone.com/sound/gw/",
              "x" * 60,
              "x" * 100]:
        print("%-46s -> %s" % (t[:46], check(t)))
    print("selftest OK")
