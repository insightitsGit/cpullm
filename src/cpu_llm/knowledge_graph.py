"""Source-backed, directed facts, separate from lossy word-cooccurrence vectors.

Extraction deliberately accepts a small set of explicit affirmative clauses.
Graph paths discover evidence; they never establish a new inferred fact.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from contextlib import contextmanager
from pathlib import Path
import re
import sqlite3
import json
import os

from cpu_llm.access import source_allowed
from cpu_llm.answerability import _sentences
from cpu_llm.connection_channels import evaluate_connection
from cpu_llm.semantic import COLOR_VOCABULARY, POSSESSION_SOURCE_VERBS


def _delete_document_prefix(conn, prefix: str) -> None:
    from cpu_llm.source_ids import is_source_prefix, matches_prefix

    for row in conn.execute("SELECT DISTINCT document_id FROM foundation_qualified").fetchall():
        doc = row["document_id"]
        if matches_prefix(doc,prefix) if is_source_prefix(prefix) else doc.startswith(prefix):
            conn.execute("DELETE FROM foundation_qualified WHERE document_id=?", (doc,))
    if not is_source_prefix(prefix):
        conn.execute('DELETE FROM foundation_claims WHERE substr(document_id, 1, ?) = ?', (len(prefix), prefix))
        conn.execute('DELETE FROM foundation_documents WHERE substr(document_id, 1, ?) = ?', (len(prefix), prefix))
        conn.execute('DELETE FROM relation_candidates WHERE substr(document_id, 1, ?) = ?', (len(prefix), prefix))
        conn.execute(
            'DELETE FROM facts WHERE substr(document_id, 1, ?) = ?',
            (len(prefix), prefix),
        )
        return
    doomed = [
        row['document_id']
        for row in conn.execute('SELECT DISTINCT document_id FROM facts')
        if matches_prefix(row['document_id'], prefix)
    ]
    for row in conn.execute('SELECT DISTINCT document_id FROM relation_candidates').fetchall():
        if matches_prefix(row['document_id'], prefix):
            conn.execute('DELETE FROM relation_candidates WHERE document_id = ?', (row['document_id'],))
    for document_id in doomed:
        conn.execute('DELETE FROM facts WHERE document_id = ?', (document_id,))
    for row in conn.execute('SELECT DISTINCT document_id FROM foundation_documents').fetchall():
        if matches_prefix(row['document_id'], prefix):
            conn.execute('DELETE FROM foundation_claims WHERE document_id=?',(row['document_id'],))
            conn.execute('DELETE FROM foundation_documents WHERE document_id=?',(row['document_id'],))


def normalize(text: str) -> str:
    text = re.sub(r"[^\w\s'-]", " ", text.casefold())
    return re.sub(r"^(?:a species of|the|an|a)\s+", "", " ".join(text.split())).strip()


@dataclass(frozen=True)
class Fact:
    subject: str
    relation: str
    object: str
    document_id: str
    sentence: str
    channel_data: str = field(default='', compare=False, repr=False)

    @property
    def channel_assessment(self):
        return json.loads(self.channel_data) if self.channel_data else evaluate_connection(self)

    @property
    def channels(self):
        return frozenset(name for name, result in self.channel_assessment['channels'].items()
                         if result['active'] is True)


_UNSAFE = re.compile(r"\b(?:not|no|never|if|unless|may|might|could|would|should|allegedly)\b|n't", re.I)
_SUBJECT = r"(?P<subject>[\w][\w '’-]*?)"
_COLOR = "(?:" + "|".join(sorted(COLOR_VOCABULARY, key=len, reverse=True)) + ")"


def extract_facts(document_id: str, text: str, *, foundation=None) -> list[Fact]:
    facts = []
    for sentence in _sentences(text):
        if _UNSAFE.search(sentence) or re.search(r"\b(?:only if|except|must|shall|cannot|can not|can't|will)\b",sentence,re.I):
            continue
        if foundation is not None:
            from cpu_llm.semantic_foundation import source_claims
            for claim in source_claims(document_id, sentence, foundation):
                facts.append(Fact(claim['subject'],claim['relation'],claim['object'],document_id,sentence))
        body = sentence.rstrip('.!?')
        because = re.fullmatch(r'(?P<effect>.+?)\s+because\s+(?P<cause>.+)', body, re.I)
        if because:
            facts.append(Fact(because['cause'], 'causes', because['effect'], document_id, sentence))
            continue
        # Explicit alias apposition, e.g. the scientific and common names.
        alias = re.fullmatch(r"(?P<subject>[\w '’-]+), known as (?:the )?(?P<alias>[^,]+), (?P<tail>.+)", body)
        if alias:
            for name in re.split(r"\s+or\s+", alias['alias']):
                facts.append(Fact(alias['subject'], 'alias_of', name, document_id, sentence))
            body = alias['subject'] + ' ' + alias['tail']
        explicit_color = re.fullmatch(
            r"the color of (?P<subject>.+?) is (?P<object>[A-Za-z][\w-]*)",
            body,
            re.I,
        ) or re.fullmatch(
            rf"{_SUBJECT} has color (?P<object>[A-Za-z][\w-]*)",
            body,
            re.I,
        )
        if explicit_color and normalize(explicit_color['subject']) not in {'it', 'they', 'he', 'she', 'this', 'that'}:
            facts.append(Fact(explicit_color['subject'], 'has_color', explicit_color['object'], document_id, sentence))
            continue
        # Explicit coordinated film credits, preserving the original source.
        credit = re.fullmatch(
            r"(?P<title>[A-Z][\w '’-]*?) is (?:a|an|the) (?:[\w-]+ ){0,12}(?:film|movie) directed by (?P<director>[A-Z][A-Za-z'-]*(?: [A-Z][A-Za-z'-]*){0,5}) and written by (?P<writer>[A-Z][A-Za-z'-]*(?: [A-Z][A-Za-z'-]*){0,5})",
            body,
        )
        if credit:
            facts.append(Fact(credit['director'], 'directed', credit['title'], document_id, sentence))
            facts.append(Fact(credit['writer'], 'authored', credit['title'], document_id, sentence))
            continue
        patterns = [
            ('has_lifespan', rf"{_SUBJECT}\s+(?:can\s+)?lives?(?:\s+for)?\s+(?P<object>(?:(?:up to|at least|about|around)\s+)?\d+(?:\s*[-–]\s*\d+)?\s+(?:years?|months?|days?))"),
            ('causes', rf"{_SUBJECT}\s+causes?\s+(?P<object>.+)"),
            ('differs_from', rf"{_SUBJECT}\s+differs?\s+from\s+(?P<object>.+)"),
            ('lives_in', rf"{_SUBJECT}\s+(?:lives?|resides?|is found)\s+(?:in|across)\s+(?P<object>.+)"),
            ('has_color', rf"{_SUBJECT}\s+(?:is|are)\s+(?P<object>{_COLOR})"),
            ('has', rf"{_SUBJECT}\s+{POSSESSION_SOURCE_VERBS}\s+(?P<object>.+)"),
            ('is_a', rf"{_SUBJECT}\s+(?:is|are)\s+(?:a species of|an|a)\s+(?P<object>.+)"),
        ]
        for relation, pattern in patterns:
            match = re.fullmatch(pattern, body, re.I)
            if not match or normalize(match['subject']) in {'it', 'they', 'he', 'she', 'this', 'that'}:
                continue
            subject, obj = match['subject'], match['object']
            if re.search(r"\b(?:that|which|who|and|or)\b", subject, re.I):
                continue
            # Species definitions can explicitly state their geographic range.
            range_match = re.fullmatch(r"(?P<kind>.+?)\s+from\s+(?P<range>.+)", obj)
            if relation == 'is_a' and range_match and ' is a species of ' in body.casefold():
                facts.append(Fact(subject, 'lives_in', range_match['range'], document_id, sentence))
                obj = range_match['kind']
            facts.append(Fact(subject, relation, obj, document_id, sentence))
            break
    return list(dict.fromkeys(facts))


ENDPOINT_CACHE_LIMIT = 50000


class KnowledgeGraph:
    def __init__(self, path: Path, *, enabled_channels=None, thresholds=None,
                 encode_texts=None, causal_matrix=None, model_version=None, foundation=None):
        self.path = path
        self.enabled_channels = enabled_channels or {}
        self.thresholds = thresholds or {}
        self.encode_texts = encode_texts
        self.causal_matrix = causal_matrix
        self.model_version = model_version
        self.foundation = foundation
        self._open_provider = None
        self._semantic_nlp = None
        # Fact endpoints ("catastrophic forgetting") recur across documents; encode each phrase once per process.
        self._endpoint_vectors: dict[str, Any] = {}

    @contextmanager
    def _connect(self):
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        try:
            with conn:
                conn.execute('CREATE TABLE IF NOT EXISTS facts (subject TEXT, relation TEXT, object TEXT, document_id TEXT, sentence TEXT, PRIMARY KEY(subject, relation, object, document_id, sentence))')
                columns = {row['name'] for row in conn.execute('PRAGMA table_info(facts)')}
                if 'channel_data' not in columns:
                    conn.execute("ALTER TABLE facts ADD COLUMN channel_data TEXT NOT NULL DEFAULT ''")
                conn.execute('CREATE TABLE IF NOT EXISTS relation_candidates (document_id TEXT, payload TEXT, PRIMARY KEY(document_id, payload))')
                conn.execute('CREATE TABLE IF NOT EXISTS foundation_documents (document_id TEXT PRIMARY KEY, payload TEXT NOT NULL)')
                from cpu_llm.kb_lexicon_index import enabled,ensure
                if enabled():ensure(conn)
                if os.getenv("CPU_LLM_SUN_BLUEPRINT")=="1":
                    from cpu_llm.semantic_blueprint_index import enabled as blueprint_enabled,ensure as ensure_blueprints
                    if blueprint_enabled():ensure_blueprints(conn)
                conn.execute('CREATE TABLE IF NOT EXISTS foundation_claims (document_id TEXT, subject_key TEXT, predicate TEXT, object_key TEXT, payload TEXT, PRIMARY KEY(document_id,subject_key,predicate,object_key,payload))')
                conn.execute('CREATE INDEX IF NOT EXISTS foundation_subject_predicate ON foundation_claims(subject_key,predicate,document_id)')
                conn.execute('CREATE INDEX IF NOT EXISTS foundation_object_predicate ON foundation_claims(object_key,predicate,document_id)')
                conn.execute("CREATE TABLE IF NOT EXISTS foundation_qualified (id INTEGER PRIMARY KEY, document_id TEXT NOT NULL, predicate TEXT NOT NULL, payload TEXT NOT NULL)")
                conn.execute("CREATE INDEX IF NOT EXISTS foundation_qualified_doc ON foundation_qualified(document_id)")
                conn.execute("CREATE TABLE IF NOT EXISTS foundation_qualified_terms (term TEXT NOT NULL, relation_id INTEGER REFERENCES foundation_qualified(id) ON DELETE CASCADE, PRIMARY KEY(term,relation_id))")
                yield conn
        finally:
            conn.close()

    def semantic_parser(self):
        """Reuse only the already configured dependency model; no download."""
        model_path=os.environ.get("RESEARCH_SPACY_MODEL")
        if self._semantic_nlp is None and model_path:
            import spacy
            self._semantic_nlp=spacy.load(model_path)
        return self._semantic_nlp

    def prepare(self, chunks: list[tuple[str, str]]):
        from cpu_llm.semantic_foundation import concept_candidates
        profiles = {document_id: concept_candidates(text, self.foundation)
                    for document_id,text in chunks} if self.foundation is not None else {}
        extracted = {document_id: extract_facts(document_id, text, foundation=self.foundation) if self.foundation is not None
                     else extract_facts(document_id, text) for document_id, text in chunks}
        candidates = {}
        model_path = os.environ.get('RESEARCH_SPACY_MODEL')
        if model_path:
            if self._open_provider is None:
                from cpu_llm.predicate_open import open_provider
                self._open_provider = open_provider(self.semantic_parser(), inherit=True)
            for document_id, text in chunks:
                candidates[document_id] = self._open_provider([dict(document_id=document_id, chunk_text=text)], timeout=120)
        from cpu_llm.qualified_relations import extract_qualified
        qualified = {doc:extract_qualified(doc,text,self.foundation,self.model_version) for doc,text in chunks} if self.foundation is not None else {}
        semantic_graphs = {}
        if self.foundation is not None and os.getenv("CPU_LLM_SEMANTIC_QUERY_GRAPH")=="1":
            from cpu_llm.semantic_query_graph import source_graph
            semantic_graphs = {doc:source_graph(text,self._semantic_nlp) for doc,text in chunks}
            from cpu_llm.sun_source_structure import enabled as structure_enabled,observation
            if structure_enabled():
                current=dict(chunks)
                for doc,text in chunks:
                    semantic_graphs[doc]["source_structure"]=observation(doc,text,current)
            if os.getenv("CPU_LLM_SUN_BLUEPRINT")=="1":
                from cpu_llm.semantic_blueprint import enabled as blueprint_enabled,project,digest
                if blueprint_enabled():
                    for doc,text in chunks:
                        graph=semantic_graphs[doc]
                        graph["semantic_blueprint"]=project(text,graph["frames"],"source_candidate",self.foundation)
                        graph["semantic_blueprint"]["compiled_rule_refs"]=[dict(start=r["start"],end=r["end"],rule_sha256=digest(r["rule"]),reasoning_admission=False) for r in graph.get("logical_compilation",{}).get("rules",[])]
            if os.getenv("CPU_LLM_SUN_BLUEPRINT_COMPOSITION")=="1":
                from cpu_llm.semantic_blueprint_composition import enabled as composition_enabled,discover
                if composition_enabled():
                    for doc,group in discover(chunks).items():semantic_graphs[doc]["structural_group"]=group
        return (tuple(chunks), profiles, extracted, candidates, qualified, semantic_graphs)

    def replace(self, chunks: list[tuple[str, str]], prefix: str | None = None, *, prepared=None):
        from cpu_llm.semantic_foundation import claim_record
        source, profiles, extracted, candidates, qualified, semantic_graphs = self.prepare(chunks) if prepared is None else prepared
        if source != tuple(chunks):
            raise ValueError("Prepared graph data does not match source chunks")
        endpoints = list(dict.fromkeys([value for facts in extracted.values() for fact in facts
                                       for value in (fact.subject, fact.object)] + [candidate[key] for group in candidates.values() for candidate in group for key in ('subject', 'object')] + [record[key] for group in qualified.values() for record in group for key in ('subject','object')] + [frame[key] for graph in semantic_graphs.values() for frame in graph['frames'] for key in ('subject','object') if frame.get(key)]))
        tensors = {}
        if self.encode_texts is not None:
            cache = self._endpoint_vectors
            missing = [value for value in endpoints if value not in cache]
            fresh = {}
            for start in range(0, len(missing), 64):
                batch = missing[start:start + 64]
                vectors = self.encode_texts(batch)
                if len(vectors) != len(batch):
                    raise ValueError('endpoint encoder returned the wrong number of vectors')
                if len(cache) + len(batch) > ENDPOINT_CACHE_LIMIT:
                    cache.clear()
                fresh.update(zip(batch, vectors))
                cache.update(zip(batch, vectors))
            tensors = {value: fresh[value] if value in fresh else cache[value] for value in endpoints}
        with self._connect() as conn:
            if prefix is not None:
                _delete_document_prefix(conn, prefix)
            for document_id, text in chunks:
                conn.execute('DELETE FROM facts WHERE document_id = ?', (document_id,))
                conn.execute('DELETE FROM relation_candidates WHERE document_id = ?', (document_id,))
                conn.execute('DELETE FROM foundation_claims WHERE document_id=?',(document_id,))
                conn.execute('DELETE FROM foundation_documents WHERE document_id=?',(document_id,))
                conn.execute('DELETE FROM foundation_qualified WHERE document_id=?',(document_id,))
                from cpu_llm.qualified_relations import endpoint_terms
                for record in qualified.get(document_id, []):
                    edge = Fact(record['subject'],'qualified_candidate',record['object'],document_id,record['quote'])
                    assessment = evaluate_connection(edge,enabled_channels=self.enabled_channels,
                        left_tensor=tensors.get(edge.subject),right_tensor=tensors.get(edge.object),
                        thresholds=self.thresholds,causal_matrix=self.causal_matrix)
                    assessment['model_version'] = self.model_version
                    # Six-channel assessment remains candidate metadata only.
                    assessment['channels']['relational']['candidate_predicate']=record['predicate']
                    payload=dict(record,channel_assessment=assessment)
                    cursor=conn.execute('INSERT INTO foundation_qualified(document_id,predicate,payload) VALUES (?,?,?)',
                        (document_id,record['predicate'],json.dumps(payload,allow_nan=False)))
                    conn.executemany('INSERT INTO foundation_qualified_terms VALUES (?,?)',
                        [(term,cursor.lastrowid) for term in endpoint_terms(record['subject']+' '+record['object'])])
                if self.foundation is not None:
                    payload=dict(foundation_release=self.foundation.release,concept_hints=profiles[document_id],reasoning_admission=False)
                    if document_id in semantic_graphs:
                        semantic=semantic_graphs[document_id]
                        phrases={f[k] for f in semantic["frames"] for k in ("subject","object") if f.get(k)}
                        payload["semantic_graph"]=dict(semantic,model_version=self.model_version,
                            endpoint_tensors={v:tensors[v].tolist() for v in phrases if v in tensors})
                    conn.execute('INSERT INTO foundation_documents VALUES (?,?)',(document_id,json.dumps(payload,allow_nan=False)))
                    from cpu_llm.kb_lexicon_index import enabled,insert
                    if enabled() and document_id in semantic_graphs:
                        insert(conn,document_id,semantic_graphs[document_id],self.foundation.release,self.model_version)
                    if os.getenv("CPU_LLM_SUN_BLUEPRINT")=="1" and document_id in semantic_graphs:
                        from cpu_llm.semantic_blueprint_index import enabled as blueprint_enabled,insert as insert_blueprints
                        if blueprint_enabled():insert_blueprints(conn,document_id,semantic_graphs[document_id],self.foundation.release,self.model_version)
                for candidate in candidates.get(document_id, []):
                    edge = Fact(candidate['subject'], candidate['relation'], candidate['object'], document_id, candidate['source']['text'])
                    assessment = evaluate_connection(edge, enabled_channels=self.enabled_channels,
                        left_tensor=tensors.get(edge.subject), right_tensor=tensors.get(edge.object),
                        thresholds=self.thresholds, causal_matrix=self.causal_matrix)
                    assessment['model_version'] = self.model_version
                    # Open predicates are hypotheses, not verified symbolic facts.
                    assessment['channels']['relational']['candidate_predicate'] = edge.relation
                    assessment['channels']['relational']['candidate_supported'] = bool(edge.relation and assessment['epistemic']['source_supported'])
                    payload = dict(candidate, channel_assessment=assessment, reasoning_admission=False, endpoint_tensors={k: tensors[candidate[k]].tolist() for k in ('subject', 'object') if candidate[k] in tensors})
                    conn.execute('INSERT OR IGNORE INTO relation_candidates VALUES (?, ?)', (document_id, json.dumps(payload, allow_nan=False)))
                for fact in extracted[document_id]:
                    assessment = evaluate_connection(fact, enabled_channels=self.enabled_channels,
                        left_tensor=tensors.get(fact.subject), right_tensor=tensors.get(fact.object),
                        thresholds=self.thresholds, causal_matrix=self.causal_matrix)
                    assessment['model_version'] = self.model_version
                    conn.execute('INSERT OR IGNORE INTO facts (subject, relation, object, document_id, sentence, channel_data) VALUES (?, ?, ?, ?, ?, ?)',
                                 (fact.subject, fact.relation, fact.object, fact.document_id, fact.sentence,
                                  json.dumps(assessment, allow_nan=False)))
                    if self.foundation is not None and self.foundation.predicate(fact.relation):
                        record = claim_record(fact, text, self.foundation)
                        if record is not None:
                            record['model_version'] = self.model_version
                            conn.execute('INSERT OR IGNORE INTO foundation_claims VALUES (?,?,?,?,?)',
                                         (document_id, normalize(fact.subject), fact.relation, normalize(fact.object), json.dumps(record)))

    def lexicon_candidates(self, query, *, allowed, limit=4):
        """Read only scoped lexical postings; callers must hydrate exact chunks."""
        from cpu_llm.kb_lexicon_index import enabled,lookup
        if not enabled() or self.foundation is None or not self.path.exists():return []
        with sqlite3.connect(self.path.resolve().as_uri()+"?mode=ro",uri=True) as conn:
            return lookup(conn,query,allowed=allowed,release=self.foundation.release,
                          model=self.model_version,limit=limit)

    def blueprint_candidates(self,target,*,allowed,limit=4):
        """Read-only scoped blueprint postings; callers hydrate/hash-check."""
        from cpu_llm.semantic_blueprint_index import enabled,lookup
        if not enabled() or self.foundation is None or not self.path.exists():return []
        with sqlite3.connect(self.path.resolve().as_uri()+"?mode=ro",uri=True) as conn:
            return lookup(conn,target,allowed=allowed,release=self.foundation.release,model=self.model_version,limit=limit)

    def semantic_for_documents(self, rows, *, allowed=None, limit=40):
        """Read only stored graphs of retrieved, authorized, exact-version chunks."""
        from hashlib import sha256
        if not self.path.exists() or self.foundation is None:
            return []
        wanted={r["document_id"]:sha256(str(r.get("chunk_text","")).encode()).hexdigest()
                for r in rows[:40] if source_allowed(r["document_id"],allowed)}
        if not wanted:
            return []
        marks=",".join("?" for _ in wanted)
        # Read-only: query graphs never mutate persistent graph state.
        with sqlite3.connect(self.path.resolve().as_uri()+"?mode=ro",uri=True) as conn:
            try:
                records=conn.execute(f"SELECT document_id,payload FROM foundation_documents WHERE document_id IN ({marks}) ORDER BY document_id LIMIT ?",
                                     (*wanted,min(max(limit,0),40))).fetchall()
            except sqlite3.OperationalError as exc:
                if "no such table" in str(exc):
                    return []
                raise
        output=[]
        for doc,raw in records:
            payload=json.loads(raw)
            graph=payload.get("semantic_graph")
            if graph and graph.get("source_sha256")==wanted[doc] and graph.get("model_version")==self.model_version and payload.get("foundation_release")==self.foundation.release:
                output.append(dict(graph,document_id=doc))
        return output

    def qualified_for_documents(self, document_ids, *, allowed=None, limit=64):
        """Read compiled sidecar records for already-retrieved authorized chunks.
        No second embedding or natural-language extraction step.
        """
        wanted=list(dict.fromkeys(doc for doc in document_ids if source_allowed(doc,allowed)))[:40]
        if not wanted or not self.path.exists():
            return []
        marks=",".join("?" for _ in wanted)
        with self._connect() as conn:
            rows=conn.execute(f"""SELECT payload FROM foundation_qualified
                WHERE document_id IN ({marks}) AND json_extract(payload,'$.binding.grammar') IS NOT NULL
                ORDER BY document_id,id LIMIT ?""",(*wanted,min(max(limit,0),64))).fetchall()
        return [json.loads(row["payload"]) for row in rows]

    def qualified_neighborhood(self, profile, *, allowed=None, limit=12):
        """Endpoint-token overlap over typed candidates; scope before ranking."""
        terms=(profile or {}).get("terms",[])[:96]
        predicates=(profile or {}).get("predicates",[])[:32]
        if not terms or not predicates or not self.path.exists() or allowed == set() or allowed == frozenset():
            return []
        marks=lambda values: ",".join("?" for _ in values)
        with self._connect() as conn:
            conn.create_function("in_scope",1,lambda doc:int(source_allowed(doc,allowed)))
            rows=conn.execute(f"""SELECT q.payload,COUNT(*) AS overlap
                FROM foundation_qualified_terms t JOIN foundation_qualified q ON q.id=t.relation_id
                WHERE t.term IN ({marks(terms)}) AND q.predicate IN ({marks(predicates)})
                AND in_scope(q.document_id)=1 GROUP BY q.id
                ORDER BY overlap DESC,q.document_id,q.id LIMIT ?""",
                (*terms,*predicates,min(max(limit,0),24))).fetchall()
        return [json.loads(row["payload"]) for row in rows]

    def foundation_neighborhood(self, request, *, allowed=None, limit=24):
        """Exact typed, scoped sidecar lookup; source text rechecked by caller.
        Match either the requested subject or object, not generic cooccurrence.
        """
        if not request or not self.path.exists() or allowed == set() or allowed == frozenset():
            return []
        direction = request.get('direction')
        if direction not in {'subject','object'} or not request.get('relation') or not request.get('entity'):
            return []
        key = direction + '_key'
        with self._connect() as conn:
            conn.create_function('in_scope',1,lambda doc: int(source_allowed(doc,allowed)))
            rows = conn.execute(f'SELECT payload FROM foundation_claims WHERE {key}=? AND predicate=? AND in_scope(document_id)=1 ORDER BY document_id,payload LIMIT ?',
                (normalize(request['entity']),request['relation'],min(max(limit,0),24))).fetchall()
        found=[]
        for row in rows:
            record=json.loads(row['payload'])
            found.append(Fact(record['subject'],record['predicate'],record['object'],record['document_id'],record['quote']))
        return found

    def stored_candidates(self, *, allowed=None):
        if not self.path.exists():
            return []
        with self._connect() as conn:
            return [json.loads(row['payload']) for row in conn.execute('SELECT * FROM relation_candidates ORDER BY document_id, payload') if source_allowed(row['document_id'], allowed)]

    def recall_candidates(self, question: str, *, allowed=None, limit=100):
        """Retrieve persisted hypotheses as evidence only; never admit as facts."""
        from cpu_llm.channels import _content_words
        seeds = set(_content_words(question))
        q = ' ' + normalize(question) + ' '
        ranked = []
        candidates = self.stored_candidates(allowed=allowed)
        semantic = {}
        if self.encode_texts is not None and candidates:
            import numpy as np
            from cpu_llm.connection_channels import CHANNEL_SLICES, channel_similarity
            from cpu_llm.connection_channels import _vector
            query_vector = _vector(self.encode_texts([question])[0])
            for candidate in candidates:
                if candidate['channel_assessment'].get('model_version') != self.model_version:
                    continue
                for key, stored in candidate.get('endpoint_tensors', {}).items():
                    vector = _vector(stored)
                    if vector is None or query_vector is None:
                        continue
                    matches = 0
                    for name in CHANNEL_SLICES:
                        if self.enabled_channels.get(name) and name in self.thresholds:
                            score = channel_similarity(name, query_vector, vector, self.causal_matrix)
                            if score is not None and np.isfinite(score) and score >= self.thresholds[name]:
                                matches += 1
                    phrase = candidate[key]
                    semantic[phrase] = max(semantic.get(phrase, 0), matches)
        for candidate in candidates:
            endpoints = [normalize(candidate[k]) for k in ('subject', 'object')]
            exact = sum(bool(e and f' {e} ' in q) for e in endpoints)
            overlap = len(seeds.intersection(word for e in endpoints for word in e.split()))
            matches = max(semantic.get(candidate[k], 0) for k in ('subject', 'object'))
            if exact or overlap or matches:
                ranked.append((exact, matches, overlap, candidate))
        ranked.sort(key=lambda row: row[:3], reverse=True)
        direct = [row[3] for row in ranked]
        frontier = {normalize(c[k]) for c in direct for k in ('subject', 'object')}
        seen = {json.dumps(c, sort_keys=True) for c in direct}
        expanded = []
        for c in self.stored_candidates(allowed=allowed):
            if json.dumps(c, sort_keys=True) not in seen and frontier.intersection(normalize(c[k]) for k in ('subject', 'object')):
                expanded.append(c)
        return (direct + expanded)[:max(0, limit)]

    def delete_prefix(self, prefix: str):
        if self.path.exists():
            with self._connect() as conn:
                _delete_document_prefix(conn, prefix)

    def neighborhood(self, question: str, *, allowed=None, hops: int = 2, limit: int = 24,
                     channels: set[str] | None = None, intent=None) -> list[Fact]:
        if not self.path.exists() or limit <= 0 or hops <= 0:
            return []
        with self._connect() as conn:
            rows = [Fact(**dict(row)) for row in conn.execute('SELECT * FROM facts ORDER BY document_id, subject, relation, object')
                    if source_allowed(row['document_id'], allowed)]
        if channels is not None:
            rows = [row for row in rows if row.channels.intersection(channels)]
        if intent is not None:
            request = intent.get('requested') or {}
            weights = intent.get('channels') or {}
            rows.sort(key=lambda row: (
                row.relation == request.get('relation'),
                sum(weights.get(name, {}).get('weight', 0.) for name in row.channels)), reverse=True)
            question = request.get('entity') or question
        question = ' ' + normalize(question) + ' '
        endpoints = {normalize(value) for row in rows for value in (row.subject, row.object)}
        frontier = {value for value in endpoints if value and f' {value} ' in question}
        if not frontier:
            # A lone content word may recall phrases containing it. Keep
            # endpoint phrases intact: "European lobster" is one entity,
            # not an assertion about everything named "European".
            from cpu_llm.channels import _content_words
            seeds = set(_content_words(question))
            frontier = {value for value in endpoints if seeds.intersection(value.split())}
        # Prefer the full named entity over a generic substring of its name.
        frontier = {value for value in frontier if not any(value != other and f' {value} ' in f' {other} ' for other in frontier)}
        found = []
        seen = set()
        for _ in range(min(hops, 3)):
            nxt = set()
            for row in rows:
                if row in seen or not frontier.intersection((normalize(row.subject), normalize(row.object))):
                    continue
                seen.add(row)
                found.append(row)
                nxt.update((normalize(row.subject), normalize(row.object)))
                if len(found) >= limit:
                    return found
            frontier = nxt
        return found

    def word_channels(self, word: str, *, allowed=None):
        """Membership comes from incident edges with evidence, not one word label."""
        facts = self.neighborhood(word, allowed=allowed, hops=1)
        return {name: [dict(subject=f.subject, relation=f.relation, object=f.object,
                           document_id=f.document_id, sentence=f.sentence)
                       for f in facts if name in f.channels]
                for name in ('dense', 'relational', 'disentangled', 'hyperbolic', 'identity', 'causal')}


