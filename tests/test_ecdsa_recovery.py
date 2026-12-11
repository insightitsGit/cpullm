"""Regression tests for the ECDSA close-guess recovery + reasoning stack.

Covers the deterministic pieces that need neither Postgres nor the encoder:
  - dynamic_logic.combine_dynamic : the gated, conflict-free node combination
  - hnp_lattice                   : exact secp256k1 arithmetic + HNP lattice recovery (reuse of nonce bias)
  - dfa                           : differential fault analysis recovery
The grounded-panel / guess-engine integration is exercised by the drivers (they need the Appliance), so it
is not unit-tested here.
"""
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "research"))
sys.path.insert(0, str(ROOT / "tools" / "research" / "ecdsa"))

import dynamic_logic as DL        # noqa: E402
import hnp_lattice as H           # noqa: E402
import hnp_bootstrap as HB        # noqa: E402
import dfa as DFA                 # noqa: E402


# ----------------------------- dynamic logic (gated combination) -----------------------------
def _nodes(**over):
    base = dict(deductive=1.0, evidential=1.0, abductive=1.0, argumentation=1.0, nonmonotonic=1.0,
                causal=0.9, compositional=0.9, inductive=0.9, analogical=0.9, fuzzy=0.9,
                probabilistic=0.9, possibilistic=0.9, modal=0.5, counterfactual=0.3)
    base.update(over)
    return base


def test_supported_when_grounded_and_undefeated():
    out = DL.combine_dynamic(_nodes(), chain_present=True)
    assert out["verdict"] == "supported"
    assert out["conflict"] is False


def test_against_when_defeater_fires():
    out = DL.combine_dynamic(_nodes(argumentation=0.0, nonmonotonic=0.0), chain_present=True)
    assert out["verdict"] == "against"
    assert out["conflict"] is False


def test_against_when_no_chain():
    out = DL.combine_dynamic(_nodes(), chain_present=False)
    assert out["verdict"] == "against"


def test_contested_distinct_from_supported_and_against():
    out = DL.combine_dynamic(_nodes(), chain_present=True, contested=True)
    assert out["verdict"] == "contested"
    assert out["conflict"] is False


def test_conflict_flag_never_set():
    # even with a wide spread of readings, the gated combiner never reports conflict
    out = DL.combine_dynamic(_nodes(fuzzy=0.95, causal=0.05), chain_present=True)
    assert out["conflict"] is False


# ----------------------------- secp256k1 primitives -----------------------------
def test_scalar_mul_matches_known_generator_double():
    # 2G via scalar_mul must equal G+G via point add
    g = (H.GX, H.GY)
    assert H.scalar_mul(2) == H._add(g, g)


def test_scalar_mul_identity_and_order():
    assert H.scalar_mul(H.N) is None          # n*G is the point at infinity
    assert H.scalar_mul(1) == (H.GX, H.GY)


# ----------------------------- HNP lattice recovery (biased nonces) -----------------------------
def test_hnp_recovers_key_exactly():
    d = 1 + secrets.randbelow(H.N - 1)
    Q = H.scalar_mul(d)
    sigs = H.make_biased_instance(d, 4, 110)   # top 146 nonce bits known-zero
    res = H.recover_from_bias(sigs, 110, Q)
    assert res["verified"] is True
    assert res["recovered_d"] == hex(d)
    assert res["curve_check"] is True


def test_hnp_fails_without_bias():
    # full-entropy nonces (no bias) must NOT be recovered by the lattice -> honest negative control
    d = 1 + secrets.randbelow(H.N - 1)
    Q = H.scalar_mul(d)
    sigs = H.make_biased_instance(d, 4, 256)   # nonce_bits = 256 => no bias at all
    res = H.recover_from_bias(sigs, 256, Q)
    assert res["verified"] is False


# ----------------------------- differential fault analysis -----------------------------
def test_dfa_known_error_recovers_key():
    d = 1 + secrets.randbelow(H.N - 1)
    Q = H.scalar_mul(d)
    e = 1 + secrets.randbelow(1 << 20)
    inst = DFA.make_fault_instance(d, e)
    res = DFA.recover_dfa(inst, Q, e=e)
    assert res["verified"] is True
    assert res["recovered_d"] == hex(d)


def test_dfa_bounded_search_recovers_key():
    d = 1 + secrets.randbelow(H.N - 1)
    Q = H.scalar_mul(d)
    e = 1 + secrets.randbelow(200)
    inst = DFA.make_fault_instance(d, e)
    res = DFA.recover_dfa(inst, Q, e_bound=400)
    assert res["verified"] is True
    assert res["fault_error"] == e


def test_dfa_wrong_error_does_not_verify():
    d = 1 + secrets.randbelow(H.N - 1)
    Q = H.scalar_mul(d)
    inst = DFA.make_fault_instance(d, 12345)
    res = DFA.recover_dfa(inst, Q, e=1)   # wrong e
    assert res["verified"] is False


# ----------------------------- weak-parameter attacks (toy curves) -----------------------------
import random  # noqa: E402
import toy_ec  # noqa: E402
import weak_attacks as W  # noqa: E402


def _find(p, want, rng, tries=4000):
    for _ in range(tries):
        a, b = rng.randrange(p), rng.randrange(p)
        if (4 * a * a * a + 27 * b * b) % p == 0:
            continue
        E = toy_ec.Curve(p, a, b)
        o = E.order()
        f = toy_ec.factorize(o)
        if want(o, f):
            G = E.random_point(rng)
            if G is not None:
                return E, o, f, G
    raise AssertionError("no curve found")


def test_pollard_rho_recovers_on_prime_order_curve():
    rng = random.Random(7)
    E, n, _, G = _find(1019, lambda o, f: len(f) == 1 and list(f.values())[0] == 1 and 500 <= o <= 4000, rng)
    d = 1 + rng.randrange(n - 1)
    Q = E.mul(d, G)
    assert W.pollard_rho(E, G, Q, n, rng) == d


def test_pohlig_hellman_recovers_on_smooth_curve():
    rng = random.Random(9)
    E, o, f, G = _find(1013, lambda o, f: max(f) <= 31 and len(f) >= 2 and o >= 200, rng)
    ordG = E.point_order(G, o, f)
    d = 1 + rng.randrange(ordG - 1)
    Q = E.mul(d, G)
    rec = W.pohlig_hellman(E, G, Q, ordG)
    assert E.mul(rec, G) == Q


def test_invalid_curve_recovers_key():
    rng = random.Random(11)
    E, o, f, G = _find(1019, lambda o, f: o >= 300, rng)
    ordG = E.point_order(G, o, f)
    d = 1 + rng.randrange(ordG - 1)
    Q = E.mul(d, G)
    res = W.invalid_curve_attack(1019, E.a, E, G, Q, d, rng)
    assert res["verified"] is True
    assert res["recovered"] == d


# ----------------------------- bootstrap loop (consume leaks, get more) -----------------------------
def test_bootstrap_loop_consumes_leaks_and_recovers_full_nonces():
    """The bounded loop grows the leaked-signature set until d*G == Q, then consumes d to reconstruct
    every full nonce. An easy 16-bit leak keeps it fast and LLL-only."""
    d = 1 + secrets.randbelow(H.N - 1)
    Q = H.scalar_mul(d)
    leak = 16
    pool = H.make_biased_instance(d, 48, 256 - leak)
    res = HB.bootstrap_recover(pool, leak, Q, start=8, step=8, max_sigs=48, blocks=(0,), budget=120)
    assert res["recovered"] is True
    assert int(res["recovered_d"], 16) == d
    # every consumed signature's full nonce was reconstructed from only `leak` leaked bits and verified
    assert res["full_nonces_recovered"] == res["min_signatures"]
    # the loop is monotone: it only verified on the last (largest) batch it consumed
    assert [t["verified"] for t in res["trail"]][:-1] == [False] * (len(res["trail"]) - 1)
    assert res["trail"][-1]["verified"] is True
    # consuming the key yields far more secret than was leaked
    assert res["secret_bits_out"] > res["leaked_bits_consumed"]


def test_recentering_recovers_biased_nonce():
    """Recentering the nonce bound (default) halves the target vector; a generous leak still recovers."""
    d = 1 + secrets.randbelow(H.N - 1)
    Q = H.scalar_mul(d)
    sigs = H.make_biased_instance(d, 5, 120)  # 136 MSBs known, small instance -> fast
    res = H.recover_from_bias(sigs, 120, Q, center=True)
    assert res["verified"] is True
    assert int(res["recovered_d"], 16) == d


def test_recover_full_nonces_matches_curve():
    d = 1 + secrets.randbelow(H.N - 1)
    sigs = H.make_biased_instance(d, 5, 240)
    nonces = HB.recover_full_nonces(sigs, d)
    assert all(n["verified"] for n in nonces)
