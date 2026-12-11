"""Research-facing alias for the gated dynamic-logic combiner, now living in core.

The implementation moved to ``cpu_llm.reasoning.dynamic`` so the public ``reason_about(combine="dynamic")``
pipeline and the research drivers share one source of truth. This module re-exports it so existing imports
(``from dynamic_logic import combine_dynamic``) keep working.
"""
from cpu_llm.reasoning.dynamic import (  # noqa: F401
    HIGH, LOW, GATE, DEFEAT, SUPPORT, CONTEXT,
    combine_dynamic, readings_to_values,
)
