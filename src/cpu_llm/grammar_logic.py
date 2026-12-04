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


def build_blueprint(message, masks, annotations=()):
    indirect = _INDIRECT.match(message)
    modal = _MODAL.search(message)
    if indirect is not None and (modal is None or indirect.start() < modal.start()):
        fields = indirect.groupdict()
        fields["action_meaning"] = fields["action"]
        fields["stated_events"] = _events(message[indirect.end():])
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
            "object": obj, "stated_events": _events(scenario)}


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
