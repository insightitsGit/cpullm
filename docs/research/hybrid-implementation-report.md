# Hybrid implementation report

Implemented: hybrid_predicates.py mandatory Python baseline, optional providers and provenance validation; predicate_nlp.py local spaCy adapter; predicate_llm.py explicit OpenAI-compatible transport; predicate_vector.py channel-based nomination; predicate_verify.py independent narrow surface grammar checks.

Tests: fallback and scoped evidence, explicit parse fixture, mocked HTTP response, synthetic VectorPrism tensor contract, negated-subspan rejection. Added ten-case development comparison with pinned en_core_web_sm 3.8.0 and unavailable-LLM control. This is development data, not held-out HotpotQA. CI results pending at commit time.

Remaining gates: actual encoder wiring/calibration and real LLM endpoint execution; integrate nomination and verification into extraction service without promoting unsupported facts; broad predicate ontology, coreference, temporal qualifiers; held-out comparative evaluation and answer-level integration. No credentials configured or external model called. HTTP timeout is blocking-operation timeout, not hard deadline. Offline adapter assets must be installed before use. Main unchanged.
