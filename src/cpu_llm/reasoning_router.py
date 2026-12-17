"""Route explicit typed intents; no natural-language guessing or evidence promotion."""
from types import MappingProxyType
from cpu_llm.reasoning_dispatch import dispatch

INTENTS = MappingProxyType({
    "deduction": "logical",
    "direction": "directional",
    "displacement": "metric",
    "distance": "geometry",
    "frame_transform": "transform",
    "geometric_constraint": "constraints",
})

def select_tool(intent):
    if not isinstance(intent,dict) or set(intent)!={"kind","arguments"}:
        raise ValueError("Expected explicit kind and arguments")
    if not isinstance(intent["kind"],str) or not isinstance(intent["arguments"],dict):
        raise ValueError("Invalid reasoning intent")
    tool=INTENTS.get(intent["kind"])
    if tool is None:
        return None
    return dict(tool=tool,arguments=dict(intent["arguments"]))

def route(context,intent):
    proposal=select_tool(intent)
    if proposal is None:
        return dict(status="unsupported_intent",result=None)
    if proposal["tool"] not in context.available():
        return dict(status="tool_not_permitted",result=None)
    return dict(status="executed",result=dispatch(context,proposal))
