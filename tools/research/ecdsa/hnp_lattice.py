"""Hidden-Number-Problem lattice attack on ECDSA with biased nonces -- a real, executable verifier.

This is the test that was a stub in guess_engine.py: the chain
    biased / partially-leaked nonce  ->  hidden number problem  ->  private key recovery.
It is the mechanism behind Minerva, LadderLeak and TPM-FAIL. Here it runs on a SYNTHETIC secp256k1
instance whose key and nonce bias we generate ourselves, and success is checked against the public key
(d*G == Q). It recovers a key only when the nonces are biased/leaked; it does NOT break the ECDLP.

Method (Boneh-Venkatesan / Nguyen-Shparlinski): for signatures (r_i, s_i, h_i) with nonce k_i,
    k_i = (u_i + t_i * d) mod n,   t_i = s_i^-1 r_i,  u_i = s_i^-1 h_i.
If the nonces are biased small (0 <= k_i < 2^B, i.e. the top (256-B) bits are known to be 0), the vector of
nonces is an unusually short vector of a lattice, and LLL finds it. We then read a nonce off the reduced
basis and solve the signing equation for d, confirming d*G == Q.

Self-contained: exact-integer secp256k1 arithmetic and an exact-rational LLL (no external lattice library).
"""
from __future__ import annotations

import secrets
from fractions import Fraction as F

# ---- secp256k1 (exact integer arithmetic) --------------------------------------------------------------
P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
GX = 0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798
GY = 0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8


def _inv(a, m):
    return pow(a % m, -1, m)


def _add(p, q):
    if p is None:
        return q
    if q is None:
        return p
    x1, y1 = p
    x2, y2 = q
    if x1 == x2 and (y1 + y2) % P == 0:
        return None
    lam = ((3 * x1 * x1) * _inv(2 * y1, P) if p == q else (y2 - y1) * _inv(x2 - x1, P)) % P
    x3 = (lam * lam - x1 - x2) % P
    return (x3, (lam * (x1 - x3) - y1) % P)


def scalar_mul(k, pt=(GX, GY)):
    r, a, k = None, pt, k % N
    while k:
        if k & 1:
            r = _add(r, a)
        a = _add(a, a)
        k >>= 1
    return r


# ---- exact-rational LLL (incremental GS; recompute only on swaps) --------------------------------------
def lll(basis, delta=F(99, 100)):
    B = [[F(x) for x in row] for row in basis]
    n = len(B)

    def dot(u, v):
        return sum(x * y for x, y in zip(u, v))

    def gram_schmidt():
        mu = [[F(0)] * n for _ in range(n)]
        Bs, norm = [], []
        for i in range(n):
            bi = list(B[i])
            for j in range(i):
                mu[i][j] = dot(B[i], Bs[j]) / norm[j]
                bi = [x - mu[i][j] * y for x, y in zip(bi, Bs[j])]
            Bs.append(bi)
            norm.append(dot(bi, bi))
        return mu, norm

    def rnd(fr):
        if fr >= 0:
            return (fr.numerator + fr.denominator // 2) // fr.denominator
        g = -fr
        return -((g.numerator + g.denominator // 2) // g.denominator)

    mu, norm = gram_schmidt()
    k = 1
    while k < n:
        for j in range(k - 1, -1, -1):
            if abs(mu[k][j]) > F(1, 2):
                q = rnd(mu[k][j])
                B[k] = [x - q * y for x, y in zip(B[k], B[j])]
                for i in range(j):
                    mu[k][i] -= q * mu[j][i]
                mu[k][j] -= q
        if norm[k] >= (delta - mu[k][k - 1] ** 2) * norm[k - 1]:
            k += 1
        else:
            B[k], B[k - 1] = B[k - 1], B[k]
            mu, norm = gram_schmidt()
            k = max(k - 1, 1)
    return [[int(x) for x in row] for row in B]


# ---- synthetic biased-nonce instance + the attack ------------------------------------------------------
def reduce_lattice(M, *, bkz_block=0):
    """Reduce a basis. Uses fpylll (LLL, optionally BKZ) when available -- which scales to the few-leaked-bit
    regime -- and falls back to the self-contained exact-rational LLL otherwise."""
    try:
        from fpylll import IntegerMatrix, LLL, BKZ
    except Exception:
        return lll(M), "pure-python-exact-LLL"
    A = IntegerMatrix.from_matrix([[int(x) for x in row] for row in M])
    LLL.reduction(A)
    method = "fpylll-LLL"
    if bkz_block and bkz_block > 2:
        BKZ.reduction(A, BKZ.Param(block_size=bkz_block))
        method = f"fpylll-BKZ(block={bkz_block})"
    return [[A[i, j] for j in range(A.ncols)] for i in range(A.nrows)], method


def make_biased_instance(d, m, nonce_bits):
    """m ECDSA signatures over distinct messages whose nonces are biased small (k_i < 2**nonce_bits)."""
    sigs = []
    for _ in range(m):
        k = 1 + secrets.randbelow((1 << nonce_bits) - 1)
        r = scalar_mul(k)[0] % N
        h = 1 + secrets.randbelow(N - 1)
        s = _inv(k, N) * (h + r * d) % N
        sigs.append(dict(r=r, s=s, h=h))
    return sigs


def _build_lattice(sigs, nonce_bits, *, center=True):
    """Boneh-Venkatesan lattice, square (m+2)x(m+2), whole lattice scaled by N to stay integer.

    With center=True the nonce bound is recentered: since 0 <= k_i < B we write k_i = c + k_i' with
    c = B/2 and |k_i'| <= B/2, which halves the target vector length (worth ~1 extra leaked bit). The
    shift folds into u_i' = (u_i - c) mod N and the bound coordinate becomes c instead of B."""
    m = len(sigs)
    B = 1 << nonce_bits
    c = B // 2 if center else 0
    bound = (B // 2) if center else B
    t = [_inv(s["s"], N) * s["r"] % N for s in sigs]
    u = [(_inv(s["s"], N) * s["h"] - c) % N for s in sigs]
    M = [[0] * (m + 2) for _ in range(m + 2)]
    for i in range(m):
        M[i][i] = N * N
    for i in range(m):
        M[m][i] = N * t[i]
    M[m][m] = bound
    for i in range(m):
        M[m + 1][i] = N * u[i]
    M[m + 1][m + 1] = N * bound
    return M, c


def _extract(red, sigs, Q, offset=0):
    """Read nonce candidates off every reduced row/column, solve for d, return d if d*G == Q else None.
    `offset` (= B/2 under recentering) maps a reduced coordinate k_i' back to the true nonce k_i."""
    m = len(sigs)
    r0, s0, h0 = sigs[0]["r"], sigs[0]["s"], sigs[0]["h"]
    r0inv = _inv(r0, N)
    cands = set()
    for row in red:
        for col in range(m):
            base = row[col] // N
            # try both signs of the (possibly negated) short vector, +-1 rounding, and the center shift
            for k0 in (base + offset, offset - base,
                       base + offset + 1, base + offset - 1,
                       offset - base + 1, offset - base - 1):
                cands.add((s0 * (k0 % N) - h0) * r0inv % N)
    for d in cands:
        if scalar_mul(d) == Q:
            return d
    return None


def _result(d, method, m, nonce_bits):
    ok = d is not None
    return dict(recovered_d=(hex(d) if ok else None), curve_check=ok, verified=ok, reducer=method,
                signatures=m, nonce_bits=nonce_bits, leaked_msbs=256 - nonce_bits)


def recover_from_bias(sigs, nonce_bits, Q, *, bkz_block=0, center=True):
    """GUESS->TEST->VERIFY: recover d from biased-nonce signatures via the HNP lattice; check d*G == Q."""
    M, offset = _build_lattice(sigs, nonce_bits, center=center)
    red, method = reduce_lattice(M, bkz_block=bkz_block)
    return _result(_extract(red, sigs, Q, offset), method, len(sigs), nonce_bits)


def recover_progressive(sigs, nonce_bits, Q, *, blocks=(0, 20, 30, 40), deadline=None, center=True):
    """Progressive reduction for the hard few-bit regime: LLL, then BKZ with increasing block sizes,
    re-extracting the key after each stage so a success at a smaller block returns early. `blocks` is a
    list of BKZ block sizes to try in order (0 means the initial LLL-only stage). `deadline` is an absolute
    time.monotonic() value past which no further (more expensive) block is attempted. Without fpylll this
    degrades to a single pure-Python LLL pass. Returns a result dict with an extra `stages` trail."""
    import time as _time
    m = len(sigs)
    M, offset = _build_lattice(sigs, nonce_bits, center=center)
    stages = []
    try:
        from fpylll import IntegerMatrix, LLL, BKZ
        have_fpylll = True
    except Exception:
        have_fpylll = False
    if not have_fpylll:
        red, method = reduce_lattice(M)
        d = _extract(red, sigs, Q, offset)
        res = _result(d, method, m, nonce_bits)
        res["stages"] = [dict(block=0, method=method, verified=d is not None)]
        return res
    A = IntegerMatrix.from_matrix([[int(x) for x in row] for row in M])
    for blk in blocks:
        if deadline is not None and _time.monotonic() >= deadline:
            stages.append(dict(block=blk, method="skipped", verified=False, reason="deadline"))
            break
        t0 = _time.monotonic()
        if blk and blk > 2:
            BKZ.reduction(A, BKZ.Param(block_size=blk))
            method = f"fpylll-BKZ(block={blk})"
        else:
            LLL.reduction(A)
            method = "fpylll-LLL"
        red = [[A[i, j] for j in range(A.ncols)] for i in range(A.nrows)]
        d = _extract(red, sigs, Q, offset)
        stages.append(dict(block=blk, method=method, verified=d is not None,
                           seconds=round(_time.monotonic() - t0, 2)))
        if d is not None:
            res = _result(d, method, m, nonce_bits)
            res["stages"] = stages
            return res
    res = _result(None, (stages[-1]["method"] if stages else "none"), m, nonce_bits)
    res["stages"] = stages
    return res


if __name__ == "__main__":
    import json
    import sys
    from pathlib import Path

    d = 1 + secrets.randbelow(N - 1)
    Q = scalar_mul(d)
    cases = [(3, 100), (4, 110), (5, 120)]
    out = []
    print("HNP lattice attack on synthetic biased-nonce secp256k1 (recover d, verify d*G == Q)")
    print("=" * 84)
    for m, nb in cases:
        sigs = make_biased_instance(d, m, nb)
        res = recover_from_bias(sigs, nb, Q)
        res["recovered_matches_true_d"] = (res["recovered_d"] == hex(d))
        out.append(res)
        print(f"  m={m:2} nonce<2^{nb} (leak {256 - nb:3} MSBs): "
              f"verified={res['verified']}  exact={res['recovered_matches_true_d']}")
    print("=" * 84)
    print("Recovery is REAL but conditional on a nonce bias/leak; it does not break the ECDLP.")
    receipt = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("hnp-lattice.json")
    receipt.write_text(json.dumps(dict(schema="hnp-lattice-v1", claim_status="UNVERIFIED_HYPOTHESIS",
                                       index_write=False, curve="secp256k1", cases=out), indent=2))
    print(f"Receipt: {receipt}")
