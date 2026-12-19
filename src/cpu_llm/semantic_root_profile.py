"""SUN-only root interpretation of existing dependency frames.

This is a lossless, bounded candidate projection, not a proof premise
compiler. It consumes the existing immutable foundation and authorized
stored graph sidecars. No embedding, parser, index write or inference call.
"""
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import re

from cpu_llm.access import source_allowed
from cpu_llm.semantic_foundation import concept_candidates

SCHEMA = "sun-root-profile-v1"
MAX_QUERY_FRAMES = 24
MAX_SOURCE_FRAMES = 192
MAX_ALIGNMENTS = 24
_REFERENCE = re.compile(r"^(?:i|me|we|us|you|he|him|she|her|it|they|them|this|that|these|those|my|our|your|his|its|their)\b", re.I)


@lru_cache(maxsize=1)
def _pack():
    raw = (Path(__file__).parent / "data" / "semantic_root_schema.json").read_bytes()
    data = json.loads(raw)
    if data["schema"] != "semantic-root-schema-v1":
        raise ValueError("Unsupported root schema")
    return data, data["release"] + ":" + sha256(raw).hexdigest()


def _span(record, text, *, field="text"):
    start, end = record.get("start"), record.get("end")
    return (type(start) is int and type(end) is int
            and 0 <= start < end <= len(text) and record.get(field) == text[start:end])


def _role(role, text, pack):
    if not _span(role, text):
        return None
    label = role.get("role")
    if not isinstance(label, str):
        return None
    surface = role["text"]
    reference = _REFERENCE.match(surface)
    return dict(role=label, text=surface, start=role["start"], end=role["end"],
                semantic_roles=pack["role_candidates"].get(label, ["unclassified_role"]),
                reference_status="unresolved_reference_or_possessive" if reference else "unresolved_identity",
                reasoning_admission=False)


def _project(frame, text, store, pack):
    if not _span(frame, text) or frame.get("representation") != "dependency_candidate":
        return None
    lemma = frame.get("predicate")
    ps, pe = frame.get("predicate_start"), frame.get("predicate_end")
    if not isinstance(lemma, str) or type(ps) is not int or type(pe) is not int or not frame["start"] <= ps < pe <= frame["end"]:
        return None
    # All predicate targets must resolve in the existing foundation.
    aliases = {p["id"] for p in store.predicate_types(lemma)}
    aliases.update(p for p in pack["predicate_roots"].get(lemma, []) if store.predicate(p))
    roles = []
    for r in frame.get("roles", []):
        role = _role(r, text, pack)
        if role and frame["start"] <= role["start"] < role["end"] <= frame["end"]:
            roles.append(role)
    modal, scope = [], []
    for q in frame.get("qualifiers", []):
        if not _span(q, text) or not frame["start"] <= q["start"] < q["end"] <= frame["end"]:
            continue
        surface = q["text"].casefold()
        span = {k:q[k] for k in ("text","start","end")}
        if surface in pack["modals"] and q.get("dependency") in {"aux", "auxpass"}:
            modal.append(dict(span, senses=pack["modals"][surface], status="unresolved_scope"))
        if surface in pack["scope_candidates"]:
            scope.append(dict(span, senses=pack["scope_candidates"][surface], status="unresolved_scope"))
    # Whole sentence context helps disambiguate lexical hints; it never
    # changes a role's identity or turns a foundation edge into source truth.
    concepts = concept_candidates(frame["text"], store)
    edges = {}
    for c in concepts[:8]:
        for e in store.neighbors(c["id"], limit=8):
            k = (e["subject"], e["predicate"], e["object"])
            edges[k] = dict(subject=k[0], predicate=k[1], object=k[2],
                            status="foundation_hypothesis_only", reasoning_admission=False)
    return dict(origin=frame["origin"], span=[frame["start"],frame["end"]],
                predicate_span=[ps,pe], predicate_surface=text[ps:pe], lemma=lemma,
                root_predicate_candidates=sorted(aliases), roles=roles,
                modal_candidates=modal, scope_candidates=scope, concept_candidates=concepts,
                foundation_edge_candidates=[edges[k] for k in sorted(edges)[:12]],
                reasoning_admission=False)


def build_root_profile(prompt, question, scenario, stored, rows, store, *, allowed):
    """Project existing query/source frames with exact-span and ACL checks.

    Root alignments are diagnostic retrieval suggestions only. Predicate
    similarity cannot assert entailment, referent identity, or causal truth.
    """
    pack, release = _pack()
    query = []
    for frame in prompt.get("frames", [])[:MAX_QUERY_FRAMES]:
        origin = frame.get("origin")
        text = question if origin == "query_goal" else scenario if origin == "user_assumption" else None
        if not isinstance(text, str):
            continue
        p = _project(frame, text, store, pack)
        if p:
            query.append(p)
    authorized = {}
    conflicts = set()
    for r in rows[:40]:
        doc, text = r.get("document_id"), r.get("chunk_text")
        if not isinstance(doc, str) or not isinstance(text, str) or not source_allowed(doc, allowed):
            continue
        if doc in authorized and authorized[doc] != text:
            conflicts.add(doc)
        authorized[doc] = text
    source = []
    for g in stored[:40]:
        doc = g.get("document_id")
        if doc not in authorized or doc in conflicts:
            continue
        text = authorized[doc]
        digest = sha256(text.encode()).hexdigest()
        if g.get("source_sha256") != digest:
            continue
        for frame in g.get("frames", []):
            if len(source) >= MAX_SOURCE_FRAMES:
                break
            if frame.get("origin") != "source_candidate":
                continue
            p = _project(frame, text, store, pack)
            if p:
                source.append(dict(p, document_id=doc, source_sha256=digest))
        if len(source) >= MAX_SOURCE_FRAMES:
            break
    # Root relation matches are candidates only. Preserve the grammatical
    # role signatures, don't infer swapped roles or compare unresolved identity.
    by_root = {}
    for i, p in enumerate(source):
        for root in p["root_predicate_candidates"]:
            by_root.setdefault(root, []).append(i)
    ranked = []
    for qi, q in enumerate(query):
        ids = sorted({i for root in q["root_predicate_candidates"] for i in by_root.get(root, [])})
        for i in ids:
            p = source[i]
            common = sorted(set(q["root_predicate_candidates"]) & set(p["root_predicate_candidates"]))
            qroles = {r["role"] for r in q["roles"]}
            proles = {r["role"] for r in p["roles"]}
            # Do not reward a match consisting solely of a root spelling:
            # an explicit grammatical subject plus another shared role.
            shared = sorted(qroles & proles)
            if "nsubj" not in shared and "nsubjpass" not in shared:
                continue
            if len(shared) < 2:
                continue
            ranked.append((int(q["lemma"] == p["lemma"]),len(shared),qi,i,common,shared))
    ranked.sort(key=lambda r:(-r[0],-r[1],r[2],r[3]))
    alignments = [dict(query_frame=qi,document_id=source[i]["document_id"],
                       source_span=source[i]["span"],source_sha256=source[i]["source_sha256"],
                       source_predicate_span=source[i]["predicate_span"],
                       source_roles=[r for r in source[i]["roles"] if r["role"] in shared],
                       roots=common,shared_grammatical_roles=shared,
                       source_lemma=source[i]["lemma"],query_lemma=query[qi]["lemma"],
                       status="root_relation_candidate",reasoning_admission=False)
                  for _,_,qi,i,common,shared in ranked[:MAX_ALIGNMENTS]]
    return dict(schema=SCHEMA, root_release=release, foundation_release=store.release,
                status="advisory_only", reasoning_admission=False,index_write=False,
                query_frames=query, source_frame_count=len(source),
                source_root_frame_count=sum(bool(p["root_predicate_candidates"]) for p in source),
                root_alignments=alignments,
                metrics=dict(query_frames=len(query),
                             goal_frames=sum(p["origin"]=="query_goal" for p in query),
                             goal_root_frames=sum(p["origin"]=="query_goal" and bool(p["root_predicate_candidates"]) for p in query),
                             query_root_frames=sum(bool(p["root_predicate_candidates"]) for p in query),
                             modal_frames=sum(bool(p["modal_candidates"]) for p in query),
                             reference_frames=sum(any(r["reference_status"]=="unresolved_reference_or_possessive" for r in p["roles"]) for p in query),
                             scope_frames=sum(bool(p["scope_candidates"]) for p in query),
                             source_frames=len(source), root_alignments=len(alignments)))
