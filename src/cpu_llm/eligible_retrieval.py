"""Shared eligibility-safe ranking for scoped and unscoped dense candidate pools.

Identity remains the DB anchor filter. Headers and checkpoint flags must agree
for auxiliary geometry to participate. Missing/heterogeneous auxiliary
metadata reduces to the channels common to the entire candidate pool.
"""
import numpy as np

_NAMES = ("dense", "relational", "disentangled", "hyperbolic", "causal")
_SLICES = ((16,384), (384,512), (512,640), (640,768), (896,1024))
_BITS = (1, 2, 4, 8, 32)


def _bits(v):
    return int(np.asarray(v[:1], dtype=np.float32).view(np.uint32)[0])


def _version(v):
    return int(np.asarray(v[5:6], dtype=np.float32).view(np.uint32)[0])


def rank_eligible(hits, query, *, flags, weights, causal_matrix, top_k):
    if top_k <= 0 or not hits:
        return []
    q = np.asarray(query, dtype=np.float32).reshape(1024)
    rows = [r for r in hits if np.asarray(r.get("tensor_1024d")).shape == (1024,)]
    if not rows:
        return []
    matrix = np.stack([r["tensor_1024d"] for r in rows]).astype(np.float32)
    enabled = lambda name: bool(flags.get(name, False)) if isinstance(flags, dict) else bool(getattr(flags, name, False))
    common = _bits(q)
    for v in matrix:
        common &= _bits(v)
        if _version(v) != _version(q):
            common = 0
    # Dense is the compulsory search channel. Reject incompatible auxiliary
    # geometry before touching it (even NaNs in disabled slices have no vote).
    scores, active_weights = [], []
    for i, (name, (lo, hi), bit) in enumerate(zip(_NAMES, _SLICES, _BITS)):
        if i and (not enabled(name) or not common & bit or weights[i] <= 0):
            continue
        a, b = q[lo:hi].astype(float), matrix[:,lo:hi].astype(float)
        if not np.isfinite(a).all() or not np.isfinite(b).all():
            if i:
                continue
            raise ValueError("Nonfinite dense geometry")
        if name in {"dense", "disentangled"}:
            values = b @ a / np.maximum(np.linalg.norm(b, axis=1)*np.linalg.norm(a), 1e-12)
        elif name == "relational":
            values = -np.linalg.norm(b-a, axis=1)
        elif name == "hyperbolic":
            u, v = np.sum(a*a), np.sum(b*b,axis=1)
            if u >= 1 or np.any(v >= 1):
                continue
            values = -np.arccosh(np.maximum(1,1+2*np.sum((b-a)**2,axis=1)/((1-u)*(1-v))))
        else:
            m = np.asarray(causal_matrix)
            if m.shape != (128,128) or not np.isfinite(m).all():
                continue
            values = b @ (m.T @ a)
        scores.append(values)
        active_weights.append(max(float(weights[i]), 1e-8))
    if len(scores) == 1:
        final = scores[0]
    else:
        normalized = [(s-s.mean())/s.std() if s.std()>1e-7 else np.zeros_like(s) for s in scores]
        w = np.asarray(active_weights)
        final = np.stack(normalized,axis=1) @ (w/w.sum())
    order = sorted(range(len(rows)), key=lambda i: (-float(final[i]), str(rows[i]["document_id"])))
    return [dict(rows[i], final_score=float(final[i])) for i in order[:top_k]]
