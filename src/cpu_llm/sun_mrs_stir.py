"""Experimental, standalone MRS-to-typed-candidate bridge. No proof admission.

Only called by the offline research probe; no runtime imports of this module.
A reading is not a fact; qeq is an underspecified scope constraint, not equality.
"""
from collections import Counter
import re
from cpu_llm.foundation_store import bundled_foundation
from cpu_llm.semantic_root_profile import _pack
from cpu_llm.query_dictionary import interpret_prompt
from cpu_llm.kb_lexicon import observe
from cpu_llm.reasoning.registry import available

_SCHEMA = "sun-stir-candidate-v1"
_PRED = re.compile(r"^_([^_]+)_([nvaprqx])(?:_.*)?$")
_PROTECTED = set("not no never neither nor unless except without cannot if only all any every some both either and or can could may might must should shall will would is am are be was were been being has have had do does did he she it we they his her their my your our the a an i me you him them us".split())


def classify_failure(row):
    if row["status"] == "parsed":
        return "parsed"
    stderr = row.get("stderr", "")
    if "RAM limit" in stderr or "too much RAM" in stderr:
        return "resource_limit"
    if row["status"] in {"process_error", "no_parse"} and (
        re.search(r"\b0 readings\b|\bparsed 0 / 1\b", stderr) or "SKIP:" in row.get("stdout", "")
    ):
        return "no_parse"
    return row["status"]


def spelling_candidates(segment, dictionary, limit=3):
    """Single unknown lower-case token, edit distance one, alternatives only.

    No B vocabulary or expected answers used; avoid names, protected operators,
    contractions and numeric tokens. No correction is silently accepted.
    """
    text = segment["text"]
    tokens = [m for m in re.finditer(r"(?<![\w'’-])[a-z]{3,}(?![\w'’-])", text)
              if m.group() not in _PROTECTED]
    unknown = [m for m in tokens if dictionary.unknown([m.group()])]
    if len(unknown) != 1:
        return []
    m = unknown[0]
    options = sorted((dictionary.candidates(m.group()) or set()) - {m.group()},
                     key=lambda t: (-dictionary.word_frequency[t], t))
    result = []
    for option in options[:limit]:
        if not re.fullmatch(r"[a-z]{3,}", option) or option in _PROTECTED:
            continue
        a,b = m.span()
        mapping=segment["offset_map"]
        original_span=[mapping[a][0],mapping[b-1][1]]
        candidate=dict(segment,text=text[:a]+option+text[b:],
             offset_map=mapping[:a]+[original_span]*len(option)+mapping[b:],
             normalization=dict(original=m.group(),replacement=option,original_span=original_span,
                                dictionary="pyspellchecker-distance-1",status="unconfirmed_candidate"))
        # Strip previous traces; raw input and exact reversible edit remain.
        result.append({k:candidate[k] for k in ("raw","start","end","text","offset_map","normalization")})
    return result


def project_reading(reading, segment, origin, *, store=None):
    store = store or bundled_foundation()
    root, release = _pack()
    reasons=set()
    if not reading["well_formed"]:
        reasons.add("ill_formed_mrs")
    ep_list=reading["eps"]
    variables=reading["variables"]
    qeq={}
    for c in reading["hcons"]:
        qeq.setdefault(c["hi"],[]).append(dict(relation=c["relation"],target_label=c["lo"]))
    by_label={}
    for i,ep in enumerate(ep_list):
        by_label.setdefault(ep["label"],[]).append(i)
    typed=[]
    routes=set()
    for i,ep in enumerate(ep_list):
        pred=ep["predicate"]
        m=_PRED.fullmatch(pred)
        lemma,pos=m.groups() if m else (None,None)
        roots=sorted({p["id"] for p in store.predicate_types(lemma)} |
                     {p for p in root["predicate_roots"].get(lemma,[]) if store.predicate(p)}) if lemma and pos=="v" else []
        concepts=sorted(c["id"] for c in store.senses(lemma)) if lemma and pos=="n" else []
        roles=[]
        for role,value in sorted(ep["args"].items()):
            if role=="CARG":
                kind="literal"
            elif value.startswith("h"):
                kind="scope_handle"
            else:
                kind="variable"
            targets=[dict(c,ep_indices=by_label.get(c["target_label"],[])) for c in qeq.get(value,[])] if kind=="scope_handle" else []
            roles.append(dict(role=role,value=value,kind=kind,scope_constraints=targets,
                              variable_properties=variables.get(value,{}) if kind=="variable" else {}))
            if kind=="variable" and value.startswith("i"):
                reasons.add("implicit_argument")
        if pred=="neg" or "_modal" in pred or "_qmodal" in pred or pred in {"_require_v_of","_only_x_deg"}:
            routes.add("modal");reasons.add("scope_or_modality_not_compiled")
        if any(s in pred for s in ("_if_","_unless_","_except_")):
            routes.update(("deductive","nonmonotonic"));reasons.add("conditional_scope_not_compiled")
        if pred.endswith("_q") or "_q_" in pred or pred in {"pronoun_q","udef_q","proper_q"}:
            reasons.add("quantifier_scope_not_compiled")
        if pred.endswith("_c") or pred=="implicit_conj":
            routes.add("compositional");reasons.add("coordination_scope_not_compiled")
        if pred.startswith(("_from_","_to_p")):
            routes.add("spatial");reasons.add("directional_attachment_not_validated")
            if "_time" in pred:reasons.add("possible_temporal_spatial_sense_conflict")
        if pred.startswith("pron") or "poss" in pred or pred in {"generic_entity","ellipsis_ref"}:
            reasons.add("reference_not_bound")
        if pred=="unknown" or pred.startswith("_colon_"):
            reasons.add("fragment_or_list_context_required")
        if pos=="v" and not roots:
            reasons.add("unmapped_event_predicate")
        if len(roots)>1:reasons.add("ambiguous_root")
        if "causes" in roots or "impacts" in roots:
            routes.add("causal")
        if roots:routes.add("deductive")
        typed.append(dict(id=i,predicate=pred,lemma=lemma,pos=pos,label=ep["label"],
                          roles=roles,root_candidates=roots,concept_candidates=concepts,original_span=ep["original_span"],
                          source_grounded=False))
    if not routes:routes.add("compositional")
    return dict(schema=_SCHEMA,origin=origin,span=[segment["start"],segment["end"]],
                top=reading["top"],index=reading["index"],variables=variables,
                constraints=reading["hcons"],icons=reading["icons"],predicates=typed,
                foundation_release=store.release,root_release=release,
                lexical_context=interpret_prompt(segment["text"],extended=True),
                observed_terms=observe(segment["text"],[])["terms"],
                candidate_nodes=sorted(routes.intersection(available())),
                blockers=sorted(reasons|{"independent_semantic_validation_required"}),
                executable=False,reasoning_admission=False,index_write=False)


def project_segment(segment, origin):
    readings=[project_reading(r,segment,origin) for r in segment["readings"]]
    return dict(origin=origin,span=[segment["start"],segment["end"]],status=classify_failure(segment),
                reading_count=len(readings),alternatives=readings,
                ambiguity="multiple_readings" if len(readings)>1 else "not_adjudicated",
                executable=False,reasoning_admission=False)
