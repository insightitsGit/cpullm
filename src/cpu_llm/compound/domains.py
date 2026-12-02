"""Intelligence domain classification (Design 06, "Intelligence domains").

These are capability *families*, not services. Each carries an honest
implementation status so the platform never claims a domain it does not have.
A future domain is added only after its own benchmark shows measurable value.
"""

from __future__ import annotations

from enum import Enum


class IntelligenceDomain(str, Enum):
    DETERMINISTIC = "deterministic"
    SYMBOLIC = "symbolic"
    GENERATIVE = "generative"
    DISCOVERY = "discovery"
    ANALOGICAL = "analogical"
    COLLECTIVE = "collective"
    EVOLUTIONARY = "evolutionary"
    PROBABILISTIC = "probabilistic"
    CAUSAL = "causal"
    ADAPTIVE = "adaptive"
    OPTIMIZATION = "optimization"
    PERCEPTUAL = "perceptual"
    NEURO_SYMBOLIC = "neuro_symbolic"
    FINANCIAL = "financial"
    HEALTHCARE = "healthcare"
    PRESENTATION = "presentation"


class DomainStatus(str, Enum):
    IMPLEMENTED = "implemented"       # shipped engines with tests
    EXPERIMENTAL = "experimental"     # opt-in, implemented, not yet benchmarked for release
    FUTURE = "future"                 # extension point only; no engine registered


DOMAIN_STATUS: dict[IntelligenceDomain, tuple[DomainStatus, str]] = {
    IntelligenceDomain.DETERMINISTIC: (DomainStatus.IMPLEMENTED,
        "Authorized retrieval, ChorusGraph reasoning, strict evidence and evidence checks."),
    IntelligenceDomain.SYMBOLIC: (DomainStatus.IMPLEMENTED,
        "Rule inference, Math with independent checks, Constraint Check. Derive has no public adapter yet."),
    IntelligenceDomain.DISCOVERY: (DomainStatus.IMPLEMENTED,
        "Frontier, Deepen and Invention; Discovery Seed, Synthesis and Bridge are experimental."),
    IntelligenceDomain.ANALOGICAL: (DomainStatus.IMPLEMENTED, "CrossDomain joins across knowledge bases."),
    IntelligenceDomain.GENERATIVE: (DomainStatus.EXPERIMENTAL,
        "Optional external or local LLM adapters; always untrusted and verified by CPU checks."),
    IntelligenceDomain.COLLECTIVE: (DomainStatus.EXPERIMENTAL,
        "Multi-provider critique and mutual judgment; agreement is never counted as evidence."),
    IntelligenceDomain.EVOLUTIONARY: (DomainStatus.EXPERIMENTAL,
        "Bounded hypothesis recombination in Discovery Synthesis."),
    IntelligenceDomain.FINANCIAL: (DomainStatus.EXPERIMENTAL,
        "Read-only Financial Intelligence Assistant with exact decimal arithmetic."),
    IntelligenceDomain.HEALTHCARE: (DomainStatus.EXPERIMENTAL,
        "Clinician-review adapter contract; disabled by default; Hello Doctor integration pending."),
    IntelligenceDomain.PRESENTATION: (DomainStatus.IMPLEMENTED, "Existing rendering, style and document paths."),
    IntelligenceDomain.PROBABILISTIC: (DomainStatus.FUTURE, "Bayesian inference and calibration: not implemented."),
    IntelligenceDomain.CAUSAL: (DomainStatus.FUTURE,
        "Causal identification and counterfactuals: not implemented (the causal retrieval channel is not causal inference)."),
    IntelligenceDomain.ADAPTIVE: (DomainStatus.FUTURE, "Learned routing: offline evaluation required first."),
    IntelligenceDomain.OPTIMIZATION: (DomainStatus.FUTURE, "Search, scheduling and constrained optimization."),
    IntelligenceDomain.PERCEPTUAL: (DomainStatus.FUTURE, "Image, audio and spatial interpretation."),
    IntelligenceDomain.NEURO_SYMBOLIC: (DomainStatus.FUTURE,
        "Explicit bridges between learned representations and verification beyond existing channels."),
}


def domain_report() -> list[dict[str, str]]:
    return [dict(domain=d.value, status=s.value, note=n) for d, (s, n) in DOMAIN_STATUS.items()]
