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
