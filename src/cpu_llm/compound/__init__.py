"""Compound intelligence platform (Designs 01-07 in docs/designs/hybrid-intelligence).

This package sits above the existing CPU-LLM routes. It never replaces them:

* ``schemas`` - versioned task, result, claim and evidence contracts.
* ``registry`` - the Intelligence Capability Registry and engine manifests.
* ``policy`` / ``flags`` - tenant authorization, disclosure policy and feature flags.
* ``budget`` - shared execution budgets, deadlines and cancellation.
* ``orchestrator`` - the Meta-Intelligence Orchestrator (opt-in through ``ask(orchestration=...)``).
* ``providers`` / ``credentials`` / ``hybrid`` - optional external LLM collaboration.
* ``discovery`` - Discovery Seed, Discovery Synthesis and the Adaptive Discovery Bridge.
* ``assistants`` - read-only financial and healthcare assistants.
* ``oversight`` - the reusable human approval protocol.

Every public object here is optional. A default appliance behaves exactly as before.
"""

from cpu_llm.compound.schemas import SCHEMA_VERSION

__all__ = ["SCHEMA_VERSION"]
