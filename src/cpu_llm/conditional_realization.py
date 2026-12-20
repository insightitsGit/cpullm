"""Proof-aware fixed conditional constructions for validated atom plans.

No free-form generator: independently parse every supported atom and preserve
polarity, modality, conditions and user-scenario qualification.
"""
import re
from cpu_llm.semantic_atoms import parse_atom, VERBS

_SAFE=re.compile(r"[a-z0-9][a-z0-9-]*(?: [a-z0-9][a-z0-9-]*){0,7}\Z")

def _atom(value):
    if (not isinstance(value,(list,tuple)) or len(value)!=5 or
        any(not isinstance(value[i],str) or not value[i] for i in (0,1,2,4)) or type(value[3]) is not bool):
        raise ValueError("invalid atom")
    return tuple(value)

def _render_atom(atom):
    s,p,o,negative,modality=_atom(atom)
    # First construction family: reviewed asserted ground states/types and
    # relation verbs. Preserve other operators in structured form only.
    if modality!="asserted" or not _SAFE.fullmatch(s) or not _SAFE.fullmatch(o):return None
    if p=="has_state":
        surface=f"the {s} is {'not ' if negative else ''}{o}"
    elif p=="is_a":
        surface=f"the {s} is {'not ' if negative else ''}a {o}"
    elif p in VERBS:
        base,present=VERBS[p]
        surface=f"the {s} {'does not '+base if negative else present} the {o}"
    else:return None
    # Independent parse of each clause, not mere token overlap.
    parsed=parse_atom(surface)
    if not parsed or _atom(parsed["atom"])!=atom:return None
    return surface

def render_outcome(outcome):
    """Fixed conditional construction. No free-form text or lexical donation."""
    clause=_render_atom(_atom(outcome["conclusion"]))
    if clause is None:return None
    conditions=[_render_atom(_atom(a)) for a in outcome["conditions"]]
    if any(v is None for v in conditions):return None
    prefix="Under the supplied scenario, " if outcome["scenario_assumptions"] else ""
    if conditions:
        return prefix+("if " if prefix else "If ")+" and ".join(conditions)+", then "+clause+"."
    return prefix+(clause if prefix else clause[0].upper()+clause[1:])+"."

def audit_render(outcome,text):
    expected=render_outcome(outcome)
    return expected is not None and type(text) is str and text==expected

