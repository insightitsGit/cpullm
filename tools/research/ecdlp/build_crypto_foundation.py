"""Feed a cryptography block into the semantic foundation (research seed, not fact).

The bundled semantic_foundation.json ships a film/physics pilot seed; it has no crypto concepts, so on
ECDLP terms the typed layer abstains. This appends a cryptography concept/predicate/edge/rule block so the
foundation can TYPE and DISAMBIGUATE elliptic-curve terms (stop the hub-token collisions) and carry the real
attack taxonomy as typed, grounded structure -- including the genuine classical foothold:

    index calculus  --requires-->  summation polynomial / point decomposition  --requires-->  Grobner basis,
    and  ECDLP  --resists-->  index calculus  over a PRIME field (the distinction that keeps secp256k1 safe).

Everything is labelled research seed: concepts/edges are candidate_template, rules are draft_rule. This encodes
KNOWN cryptography, cited to the literature in the write-up; it invents nothing and breaks nothing.

Idempotent: re-running replaces the crypto block (entries tagged domain="cryptography").

usage: python tools/research/ecdlp/build_crypto_foundation.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "src" / "cpu_llm" / "data" / "semantic_foundation.json"
TAG = "cryptography"


def C(cid, aliases, definition, context=None):
    c = dict(id=cid, aliases=aliases, definition=definition, domain=TAG, status="research_seed")
    if context:
        c["context"] = context
    return c


def P(pid, subject, object_, inverse, aliases, family, templates=()):
    # extraction_templates authorize a reviewed-in-code regex (see
    # semantic_foundation.source_claims) to emit source_stated claims for this
    # predicate; data can never supply the regex itself.
    return dict(id=pid, subject=subject, object=object_, inverse=inverse, aliases=aliases,
                family=family, domain=TAG, extraction_templates=list(templates))


def E(s, p, o, conditions):
    return dict(subject=s, predicate=p, object=o, conditions=conditions,
                status="candidate_template", domain=TAG)


def R(rid, concepts, formula, conditions):
    return dict(id=rid, concepts=concepts, formula=formula, conditions=conditions,
                units="", status="draft_rule", domain=TAG)


CONCEPTS = [
    C("elliptic_curve", ["elliptic curve", "curve E", "EC"], "A genus-1 curve with a group law on its points over a field."),
    C("ecdlp", ["ECDLP", "elliptic curve discrete logarithm problem", "elliptic curve discrete logarithm",
                "discrete logarithm on an elliptic curve"], "Given P and Q=kP on an elliptic curve, recover the integer k."),
    C("finite_field", ["finite field", "Galois field", "GF"], "A field with finitely many elements."),
    C("prime_field", ["prime field", "F_p", "GF(p)", "prime-order field"], "A finite field of prime order p (secp256k1's base field)."),
    C("extension_field", ["extension field", "binary field", "composite field", "F_q^n", "F_{q^n}"], "A finite field F_{q^n} with n>1."),
    C("factor_base", ["factor base"], "A chosen set of points used to build relations in index calculus."),
    C("summation_polynomial", ["summation polynomial", "Semaev polynomial", "Semaev summation polynomial", "Semaev's summation polynomials"],
      "Semaev's polynomial S_m that vanishes iff m points with given x-coordinates sum to the identity."),
    C("point_decomposition", ["point decomposition", "point decomposition problem", "PDP"],
      "Expressing a point as a sum of factor-base points; the relation-generation step of EC index calculus."),
    C("index_calculus", ["index calculus", "elliptic curve index calculus"], "Relation-collection + linear algebra DLP method."),
    C("groebner_basis", ["Grobner basis", "Groebner basis", "Groebner", "polynomial system solving", "multivariate system"],
      "Canonical basis of a polynomial ideal; the cost bottleneck of point decomposition."),
    C("embedding_degree", ["embedding degree"], "Smallest k with n | q^k - 1; controls pairing/MOV reductions."),
    C("anomalous_curve", ["anomalous curve", "anomalous elliptic curve", "trace one curve"], "A curve with #E(F_p)=p (trace 1)."),
    C("mov_reduction", ["MOV attack", "MOV reduction", "Menezes-Okamoto-Vanstone", "pairing reduction", "Frey-Ruck"],
      "Reduction of ECDLP to a finite-field DLP via the Weil/Tate pairing."),
    C("weil_descent", ["Weil descent", "Weil restriction", "GHS", "cover attack"], "Transfer of ECDLP to a higher-genus curve DLP by restriction of scalars."),
    C("pollard_rho", ["Pollard rho", "rho method", "parallel collision search"], "Generic O(sqrt n) DLP collision algorithm."),
    C("pohlig_hellman", ["Pohlig-Hellman", "Pohlig Hellman"], "DLP reduction to prime-power subgroups; needs a smooth group order."),
    C("private_key", ["private key", "secret scalar", "discrete logarithm k"], "The scalar k being recovered."),
    C("secp256k1", ["secp256k1", "Bitcoin curve"], "The 256-bit prime-field curve used by Bitcoin."),
]

PREDICATES = [
    P("requires", "method", "method", "required_by", ["requires", "needs", "depends on", "relies on"], "dependency",
      templates=["structural_dependency"]),
    P("applies_to_field", "method", "field", "field_of", ["applies to", "works over", "over the field", "requires field type"], "scope",
      templates=["structural_dependency"]),
    P("resists", "problem", "method", "ineffective_against", ["resists", "is hard against", "secure against", "not vulnerable to"], "resistance"),
    P("solves", "method", "problem", "solved_by", ["solves", "recovers", "breaks", "computes"], "capability",
      templates=["structural_dependency"]),
    P("reduces_to", "problem", "problem", "reduced_from", ["reduces to", "transfers to", "maps to"], "reduction",
      templates=["structural_dependency"]),
]

EDGES = [
    E("index_calculus", "requires", "summation_polynomial", ["build relations via Semaev's polynomials"]),
    E("index_calculus", "requires", "point_decomposition", ["each relation is a point decomposition"]),
    E("point_decomposition", "requires", "groebner_basis", ["solve the multivariate Semaev system"]),
    E("summation_polynomial", "requires", "groebner_basis", ["resultant / Grobner elimination of symmetric variables"]),
    E("index_calculus", "applies_to_field", "extension_field", ["subexponential regime mainly for F_{q^n}, n>1"]),
    E("ecdlp", "resists", "index_calculus", ["over a prime field no subexponential method is known"]),
    E("weil_descent", "applies_to_field", "extension_field", ["needs a field extension / cover; not a prime field"]),
    E("ecdlp", "resists", "weil_descent", ["prime-field curve has no useful cover"]),
    E("pollard_rho", "solves", "ecdlp", ["generic, expected O(sqrt n), no curve structure needed"]),
    E("pohlig_hellman", "solves", "ecdlp", ["only when the group order is smooth"]),
    E("anomalous_curve", "solves", "ecdlp", ["#E(F_p)=p: linear-time p-adic elliptic-log (Smart/SSSA)"]),
    E("mov_reduction", "solves", "ecdlp", ["only when the embedding degree is small"]),
    E("mov_reduction", "requires", "embedding_degree", ["low embedding degree for a feasible pairing image"]),
    E("secp256k1", "applies_to_field", "prime_field", ["256-bit prime base field; prime group order; large embedding degree; not anomalous"]),
]

RULES = [
    R("ecdlp.generic_sqrt_bound", ["ecdlp", "pollard_rho"],
      "expected work ~ sqrt(pi*n/4) group operations",
      ["generic group model", "prime group order n"]),
    R("ecdlp.index_calculus_field_dependence", ["index_calculus", "prime_field", "extension_field", "summation_polynomial", "point_decomposition"],
      "subexponential L_q(1/2) regime arises for F_{q^n} with n>1; over a prime field no subexponential algorithm is known",
      ["relations built from Semaev summation polynomials", "field type decides feasibility"]),
    R("ecdlp.point_decomposition_cost", ["point_decomposition", "groebner_basis", "summation_polynomial"],
      "relation-collection cost is governed by the Grobner-basis degree of regularity of the Semaev system",
      ["this is the research bottleneck; lowering it over prime fields is the open lever"]),
    R("ecdlp.anomalous_linear", ["anomalous_curve", "ecdlp"],
      "if trace = 1 (#E(F_p)=p) then ECDLP is solvable in ~O(log p) via the p-adic elliptic logarithm",
      ["prime field", "trace one (anomalous)"]),
    R("ecdlp.mov_reduction", ["mov_reduction", "embedding_degree", "ecdlp"],
      "ECDLP reduces to DLP in F_{p^k} via the Weil/Tate pairing when the embedding degree k is small",
      ["low embedding degree"]),
]


def main():
    data = json.loads(DATA.read_text())
    for key, items in (("concepts", CONCEPTS), ("predicates", PREDICATES), ("edges", EDGES), ("rules", RULES)):
        kept = [x for x in data.get(key, []) if x.get("domain") != TAG]
        data[key] = kept + items
    # Keep the pilot release label; the content sha256 already reflects the crypto block.
    data["release"] = "sfg-pilot-0.1"
    DATA.write_text(json.dumps(data, indent=1))
    # validate by constructing the store (raises on bad edge/rule)
    sys.path.insert(0, str(ROOT / "src"))
    from cpu_llm.foundation_store import FoundationStore
    store = FoundationStore(DATA)
    print("foundation rebuilt OK")
    print("  release:", store.release)
    for k in ("concepts", "predicates", "edges", "rules"):
        print(f"  {k}: {len(data[k])} total ({sum(1 for x in data[k] if x.get('domain')==TAG)} crypto)")


if __name__ == "__main__":
    main()
