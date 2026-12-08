"""Computable tests for cross-field proposals (cpu_llm.semantic_proposals).

A proposal links a problem to a structure in another field. These functions give the strongest proposals a
computable form, so that each one can be tested rather than merely stated. The result is reported on the
proposal as ``supported_on_range`` or ``refuted``. A test checks a consequence of the proposal on a finite
range: a supported proposal stays a proposal, and the problem it came from stays open.

- ``ihara_graph_rh``: the Riemann zeta and the Ihara zeta of a (q+1)-regular graph. The graph analogue of RH
  (every nontrivial pole on Re s = 1/2) holds exactly for Ramanujan graphs (Ihara 1966; Sunada; Terras).
  Both directions are tested on Ramanujan and non-Ramanujan graphs.
- ``symmetry_class``: Hilbert–Pólya (the zeros are the eigenvalues of a self-adjoint operator). The zero spacings
  are compared with real-symmetric (GOE) and complex-Hermitian (GUE) random operators. A GUE match implies
  that such an operator cannot be time-reversal symmetric (real), a constraint derived from data.
- ``collatz_first_passage``: martingale stopping times. A random walk with drift mu and step variance sigma^2
  that starts at log n hits 0 after about log n / |mu| steps, with variance log n * sigma^2 / |mu|^3 (Wald;
  inverse Gaussian). The mean was tested in Round 4; this tests the variance.
- ``collatz_transducer``: automata. One pass of a finite-state transducer over the binary digits computes the
  Collatz map, checked against arithmetic.
"""
from __future__ import annotations

import math

import numpy as np

# ----------------------------------------------------------------------------------------------------------
# 1. Ihara zeta


def petersen() -> np.ndarray:
    a = np.zeros((10, 10))
    for i in range(5):
        for j, k in ((i, (i + 1) % 5), (i, i + 5), (i + 5, (i + 2) % 5 + 5)):
            a[j, k] = a[k, j] = 1
    return a


def complete(n: int) -> np.ndarray:
    return np.ones((n, n)) - np.eye(n)


def random_regular(n: int, d: int, seed: int, swaps_per_edge: int = 20) -> np.ndarray:
    """A random simple d-regular graph on n vertices: a circulant graph randomised by degree-preserving double
    edge swaps that never create a loop or a repeated edge (the standard switching chain)."""
    if (n * d) % 2 or d >= n:
        raise ValueError('n * d must be even and d < n')
    rng = np.random.default_rng(seed)
    a = np.zeros((n, n), dtype=np.int8)
    for i in range(n):
        for k in range(1, d // 2 + 1):
            a[i, (i + k) % n] = a[(i + k) % n, i] = 1
        if d % 2:
            a[i, (i + n // 2) % n] = a[(i + n // 2) % n, i] = 1
    edges = [tuple(e) for e in np.argwhere(np.triu(a))]
    for _ in range(swaps_per_edge * len(edges)):
        i, j = rng.integers(len(edges), size=2)
        (u, v), (x, y) = edges[i], edges[j]
        if rng.random() < 0.5:
            x, y = y, x
        if len({u, v, x, y}) < 4 or a[u, x] or a[v, y]:
            continue
        a[u, v] = a[v, u] = a[x, y] = a[y, x] = 0
        a[u, x] = a[x, u] = a[v, y] = a[y, v] = 1
        edges[i], edges[j] = (u, x), (v, y)
    return a.astype(float)


def bottleneck(k: int = 20) -> np.ndarray:
    """Two copies of a 3-regular graph joined by a single pair of swapped edges: 3-regular, connected, and with a
    second eigenvalue close to 3, so not Ramanujan."""
    half = random_regular(k, 3, seed=7)
    a = np.zeros((2 * k, 2 * k))
    a[:k, :k], a[k:, k:] = half, half
    u, v = map(int, np.argwhere(np.triu(half))[0])     # cut edge u-v in both copies, cross-connect
    a[u, v] = a[v, u] = a[k + u, k + v] = a[k + v, k + u] = 0
    a[u, k + v] = a[k + v, u] = a[v, k + u] = a[k + u, v] = 1
    return a


def ihara_poles(a: np.ndarray) -> dict:
    """Poles u of the Ihara zeta of a (q+1)-regular graph: for each adjacency eigenvalue lambda,
    1 - lambda u + q u^2 = 0 (Ihara's determinant formula). With u = q^-s, |u| = q^-1/2 is Re s = 1/2."""
    degrees = a.sum(axis=1)
    if not np.all(degrees == degrees[0]):
        raise ValueError('the formula needs a regular graph')
    q = int(degrees[0]) - 1
    eigenvalues = np.linalg.eigvalsh(a)
    nontrivial = [lam for lam in eigenvalues if abs(abs(lam) - (q + 1)) > 1e-9]
    on_line = []
    for lam in nontrivial:
        roots = np.roots([q, -lam, 1])
        on_line.append(bool(np.all(np.abs(np.abs(roots) - q ** -0.5) < 1e-9)))
    largest = max((abs(lam) for lam in nontrivial), default=0.0)
    return dict(q=q, vertices=len(a), largest_nontrivial=round(float(largest), 6), bound=round(2 * math.sqrt(q), 6),
                ramanujan=bool(largest <= 2 * math.sqrt(q) + 1e-9), graph_rh=all(on_line),
                poles_off_line=on_line.count(False))


def ihara_graph_rh(seeds: int = 30) -> dict:
    """Graph RH holds exactly when the graph is Ramanujan, on every graph tested."""
    graphs = [('Petersen graph', petersen()), ('complete graph K6', complete(6)), ('complete graph K12', complete(12)),
              ('3-regular bottleneck graph (40 vertices)', bottleneck())]
    graphs += [(f'random 3-regular graph, 200 vertices, seed {s}', random_regular(200, 3, s)) for s in range(seeds)]
    graphs += [(f'random 5-regular graph, 100 vertices, seed {s}', random_regular(100, 5, s)) for s in range(seeds)]
    rows, agree = [], 0
    for name, a in graphs:
        row = dict(graph=name, **ihara_poles(a))
        row['agree'] = row['ramanujan'] == row['graph_rh']
        agree += row['agree']
        rows.append(row)
    both = Counter((r['ramanujan'], r['graph_rh']) for r in rows)
    return dict(status='supported_on_range' if agree == len(rows) else 'refuted', graphs=len(rows),
                ramanujan_and_rh=both[(True, True)], neither=both[(False, False)], disagree=len(rows) - agree,
                rows=rows, tests='graph RH (all nontrivial Ihara poles on Re s = 1/2) <=> Ramanujan, on every graph',
                note='a theorem (Ihara, Sunada); the test confirms the transferred statement and the code')


# ----------------------------------------------------------------------------------------------------------
# 2. Symmetry class of a Hilbert–Pólya operator


def _bulk_spacing_variance(eigenvalues: np.ndarray, kind: str) -> float:
    """Nearest-neighbour spacing variance in the middle half of a random-matrix spectrum, unfolded by the
    semicircle law (the spectrum lies in [-2, 2] after scaling)."""
    x = np.sort(eigenvalues)
    x = x[len(x) // 4: 3 * len(x) // 4]
    density = np.sqrt(np.clip(4 - x ** 2, 0, None)) / (2 * np.pi)
    s = np.diff(x) * density[:-1] * len(eigenvalues)
    s = s / s.mean()
    return float(s.var())


def random_spectrum(kind: str, n: int, rng) -> np.ndarray:
    if kind == 'GOE':
        m = rng.normal(size=(n, n))
        h = (m + m.T) / math.sqrt(2 * n) / math.sqrt(2)
    else:
        m = rng.normal(size=(n, n)) + 1j * rng.normal(size=(n, n))
        h = (m + m.conj().T) / math.sqrt(4 * n)
    return np.linalg.eigvalsh(h)


def symmetry_class(zeta_variance: float, *, n: int = 400, samples: int = 20, seed: int = 1) -> dict:
    """Which self-adjoint operators have spacings like the zeros: real symmetric (GOE) or complex Hermitian (GUE)."""
    rng = np.random.default_rng(seed)
    measured = {}
    for kind in ('GOE', 'GUE'):
        values = [_bulk_spacing_variance(random_spectrum(kind, n, rng), kind) for _ in range(samples)]
        measured[kind] = dict(variance=round(float(np.mean(values)), 4), spread=round(float(np.std(values)), 4))
    distance = {k: abs(zeta_variance - v['variance']) for k, v in measured.items()}
    closer = min(distance, key=distance.get)
    separated = abs(measured['GOE']['variance'] - measured['GUE']['variance']) > 4 * max(
        measured['GOE']['spread'], measured['GUE']['spread'])
    return dict(status='supported_on_range' if closer == 'GUE' and separated else 'refuted',
                zeta_variance=zeta_variance, operators=measured, closer=closer,
                consequence=('a self-adjoint operator whose eigenvalues are the zeta zeros would have GUE spacings, '
                             'so it would not be real symmetric: it cannot be time-reversal invariant'
                             if closer == 'GUE' else 'the zeros look like a real symmetric (GOE) spectrum'),
                tests='zeta zero spacing variance against simulated GOE and GUE operators')


# ----------------------------------------------------------------------------------------------------------
# 3. Collatz first passage


STEP_MEAN = 0.5 * math.log(3 / 4)                                  # mean of log(1/2), log(3/2)
STEP_VARIANCE = 0.5 * (math.log(0.5) ** 2 + math.log(1.5) ** 2) - STEP_MEAN ** 2


def collatz_first_passage(limit_n: int = 4_000_000, windows: int = 14) -> dict:
    """Mean and variance of the total stopping time over [N, 2N), against the first-passage predictions
    mean = log n / |mu| and variance = log n * sigma^2 / |mu|^3, as slopes in log N."""
    from cpu_llm.semantic_reframe import _fit, _syracuse_steps
    steps = _syracuse_steps(limit_n)
    rows = []
    for w in range(windows):
        n0 = int(1000 * (limit_n / 2 / 1000) ** (w / (windows - 1)))
        segment = steps[n0:2 * n0].astype(np.float64)
        rows.append(dict(n=n0, mean_log=float(np.log(np.arange(n0, 2 * n0)).mean()),
                         mean=float(segment.mean()), variance=float(segment.var())))
    xs, means, variances = ([r['mean_log'] for r in rows], [r['mean'] for r in rows], [r['variance'] for r in rows])
    _, mean_slope = _fit(xs, means)
    _, variance_slope = _fit(xs, variances)
    half = len(rows) // 2
    _, upper_slope = _fit(xs[half:], variances[half:])              # the prediction is asymptotic in log n
    local = [round((v2 - v1) / (x2 - x1), 1) for x1, x2, v1, v2 in zip(xs, xs[1:], variances, variances[1:])]
    predicted_mean, predicted_variance = 1 / abs(STEP_MEAN), STEP_VARIANCE / abs(STEP_MEAN) ** 3
    error = abs(upper_slope - predicted_variance) / predicted_variance
    return dict(status='supported_on_range' if error < 0.05 else 'deviates_on_range',
                mean_slope=round(mean_slope, 3), predicted_mean_slope=round(predicted_mean, 3),
                variance_slope_all=round(variance_slope, 2), variance_slope_upper_half=round(upper_slope, 2),
                predicted_variance_slope=round(predicted_variance, 2), relative_error=round(error, 4),
                local_slopes=local, rows=[{k: round(v, 3) for k, v in r.items()} for r in rows],
                judged_on='the upper half of the windows (N >= about 45,000): the small-N slopes are pre-asymptotic',
                tests='variance of the total stopping time grows like log n * sigma^2 / |mu|^3 (first passage)')


# ----------------------------------------------------------------------------------------------------------
# 4. Collatz as a finite-state transducer


def transducer_step(n: int) -> int:
    """T(n) = n/2 or (3n + 1)/2, computed by reading n's binary digits least significant first through a
    transducer whose state is the carry (0, 1 or 2) of 3n + 1. No arithmetic on n itself."""
    bits = [int(b) for b in bin(n)[2:][::-1]]
    if bits[0] == 0:                                 # even: drop the last digit
        return int(''.join(map(str, bits[1:][::-1])) or '0', 2)
    out, carry, previous = [], 1, 0                  # 3n + 1 = n + 2n + 1, one digit at a time
    for bit in bits + [0, 0]:
        total = bit + previous + carry
        out.append(total & 1)
        carry, previous = total >> 1, bit
    out = out[1:]                                    # (3n + 1) is even: halving drops its last digit
    return int(''.join(map(str, out[::-1])), 2)


def collatz_transducer(limit_n: int = 100_000) -> dict:
    wrong = [n for n in range(1, limit_n + 1) if transducer_step(n) != (n // 2 if n % 2 == 0 else (3 * n + 1) // 2)]
    return dict(status='supported_on_range' if not wrong else 'refuted', range=[1, limit_n], wrong=wrong[:10],
                states=3, tests='a 3-state carry transducer over binary digits equals T(n) = n/2 or (3n+1)/2',
                note='so each Collatz step is a regular (finite-automaton) map; the conjecture asks about its '
                     'iteration, which is what Conway showed can be undecidable for generalized maps')


from collections import Counter  # noqa: E402  (used above; kept at the end to keep the module's story first)

TESTS = (
    ('ihara zeta', 'riemann', ihara_graph_rh),
    ('self-adjoint|eigenvalues of the laplacian|minakshisundaram', 'riemann', None),   # needs the zeta variance
    ('stopping time', 'collatz', collatz_first_passage),
    ('regular language|automat|acceptor', 'collatz', collatz_transducer),
)
