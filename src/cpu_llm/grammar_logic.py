"""Preserve grammatical roles while preparing evidence searches."""
import re


_MODAL = re.compile(r"(?:^|(?<=[.!?]))\s*(?P<modal>can|could|may|must|should|will|would|do|does|did)\s+", re.I)
_SUBJECT = re.compile(r"[\w'’-]+(?:\s+[\w'’-]+){0,5}\Z")
_PRONOUN = re.compile(r"(?:I|you|he|she|we|they)\b", re.I)
_INDIRECT = re.compile(
    r"^\s*(?P<subject>I|you|he|she|we|they)\s+(?:am|are|is)\s+(?:wanting|planning|trying)\s+to\s+"
    r"(?P<action>[\w'’-]+)\s+(?P<object>[^.!?]+)[.!]\s*"
    r"(?P<modal>is)\s+(?:this|that)\s+(?:allowed|permitted)\s*\?", re.I,
)
_PAYMENT = re.compile(
    r"\b(?P<actor>I|we|you|he|she|they)\s+(?:have\s+)?"
    r"(?P<action>paid|pay|purchased|bought)\b(?P<rest>[^.?!]*)", re.I,
)
_STOP = {"the", "and", "for", "this", "that", "with", "from", "have", "your", "their"}


def _terms(text):
    return {word for word in re.findall(r"\b\w{3,}\b", text.casefold()) if word not in _STOP}


def _reference_bindings(message, backend):
    if backend is None or len(message) > 4000:
        return []
    bindings = []
    for boundary in list(re.finditer(r"[.!?]\s+", message))[:10]:
        offset = boundary.end()
        mention_text = re.split(r"[.!?]", message[offset:], maxsplit=1)[0]
        context = message[:offset].rstrip()
        if not re.search(r"\b(?:it|its|he|him|his|she|her|they|them|their|this|that|these|those)\b",
                         mention_text, re.I):
            continue
        try:
            proposed, _ = backend.analyze(context, mention_text)
        except Exception:
            continue
        for item in proposed:
            start, end = item.get("start"), item.get("end")
            left, right = item.get("source_start"), item.get("source_end")
            if (all(type(value) is int for value in (start, end, left, right))
                    and 0 <= start < end <= len(mention_text) and 0 <= left < right <= len(context)
                    and context[left:right] == item.get("antecedent")):
                bindings.append({"mention": mention_text[start:end], "start": offset + start,
                                 "end": offset + end, "antecedent": context[left:right],
                                 "source_start": left, "source_end": right,
                                 "kind": "entity_candidate", "backend": item.get("backend")})
    return bindings


def build_blueprint(message, masks, annotations=(), *, reference_backend=None):
    indirect = _INDIRECT.match(message)
    modal = _MODAL.search(message)
    if indirect is not None and (modal is None or indirect.start() < modal.start()):
        fields = indirect.groupdict()
        fields["action_meaning"] = fields["action"]
        fields["stated_events"] = _events(message[indirect.end():])
        reference = re.search(r"\b(?:this|that)\b", message[indirect.end("modal"):indirect.end()], re.I)
        start = indirect.end("modal") + reference.start()
        fields["reference_bindings"] = [{
            "mention": reference[0], "start": start, "end": start + len(reference[0]),
            "antecedent": message[indirect.start("action"):indirect.end("object")],
            "source_start": indirect.start("action"), "source_end": indirect.end("object"),
            "kind": "proposed_action", "backend": "grammar",
        }, *_reference_bindings(message, reference_backend)]
        return fields
    if modal is None:
        return None
    end_question = message.find("?", modal.end())
    if end_question < 0:
        return None
    question = message[:end_question]
    scenario = message[:modal.start()] + " " + message[end_question + 1:]
    subject = next((span for span in annotations if span.get("role") in {"nsubj", "nsubjpass"}
                    and modal.end() <= span.get("start", -1) < span.get("end", -1) <= len(question)
                    and question[span["start"]:span["end"]] == span.get("text")
                    and not question[modal.end():span["start"]].strip()), None)
    action = next((mask for mask in masks if mask["kind"] == "action"
                   and modal.end() < mask["start"] < mask["end"] < len(question)
                   and _SUBJECT.fullmatch(question[modal.end():mask["start"]].strip())), None)
    if action is not None:
        actor = question[modal.end():action["start"]].strip()
        verb, meaning, end = action["text"], action["sense"], action["end"]
    elif subject is not None or (pronoun := _PRONOUN.match(question, modal.end())):
        subject_end = subject["end"] if subject is not None else pronoun.end()
        remaining = question[subject_end:].lstrip()
        match = re.match(r"(?:not\s+)?[\w'’-]+", remaining, re.I)
        if match is None:
            return None
        actor = subject["text"] if subject is not None else pronoun[0]
        verb = match[0]
        meaning, end = verb, len(question) - len(remaining) + match.end()
    else:
        return None
    obj = question[end:].strip()
    if not obj:
        return None
    return {"subject": actor, "modal": modal["modal"], "action": verb, "action_meaning": meaning,
            "object": obj, "stated_events": _events(scenario),
            "reference_bindings": _reference_bindings(message, reference_backend)}


def _events(text):
    return [{"actor": match["actor"], "action": match["action"], "text": match[0].strip()}
            for match in list(_PAYMENT.finditer(text))[:5]]


def evidence_candidates(blueprint, passages):
    fields = ("subject", "action_meaning", "object")
    return {
        field: [row["chunk_id"] for row in passages
                if _terms(blueprint[field]) & _terms(row["excerpt"])]
        for field in fields
    }
