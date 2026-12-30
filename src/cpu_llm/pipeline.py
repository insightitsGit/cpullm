"""One turn of the CPU text path.

ChorusGraph orders the steps. There is no language-model client in this module.

Training stores a caller-supplied chunk in three places: VectorPrism writes the
1024-d tensor to pgvector, PrismResonance keeps the dense-channel amplitude for
each lexical tag, and PrismCortex records the chunk as a graph node with those
tags beside any proposition. Training and sleep write the second- and third-hand
word relations into the tail of the relational channel. The dense core stays
the vector VectorPrism encoded. A later sleep cycle may also link related nodes.

A prompt then runs:

1. PrismGuard checks the prompt.
2. VectorPrism returns the nearest chunks and their tensors. When the question
   names one or more articles whose lead paragraphs are stored, those articles
   replace the neighbors from other articles, and each lead is included if the
   scan missed it. The prompt was encoded once, before this graph runs, and that same
   1024-d tensor is the query for the scan and for every later channel rank.
3. PrismResonance ranks those chunks by dense-channel interference. The header
   is a packed timestamp, not a coordinate, so it is not part of the amplitude.
   VectorPrism already chose this shortlist, so the coherence shield does not
   drop a hit whose cosine is merely moderate.
4. Six channel nodes read that same shortlist. Dense cosine is the trained
   rank. A stored proposition, a word unique to one passage, Poincaré distance
   inside the unit ball, a shared name, and a sentence that states a cause are
   the other readings. A head that is off in the checkpoint is not ranked by
   its slice. The detail node writes those six readings into one template and,
   when the prompt asks why, how, for a comparison, or about a cause, suggests
   the discovery loop. It does not turn the loop on, and it does not add a
   sentence that was not written in a retrieved passage.
5. PrismRAG labels each retrieved chunk with the article slug already in its
   document id, and labels the prompt only when that slug's token is in the prompt.
6. PrismThinker reads the ranked chunks as evidence and names what is missing.
   Its five head processes and the in-process probe pool are started with the
   appliance, beside the encoder, and reused for every prompt. A payment
   proposal is evaluated with PrismAgenticPay's corporate policy.
7. The design's deliberation adapter runs when evidence propositions are
   present, and when the retrieval is empty. A named article is realized from
   that article. An open question drops a neighbor that shares none of its
   content words. An identity question leads with the affirmative copula that
   names the asked subject, then any later sentence from the same scope. The
   surface realizer turns that result into a sentence, and the auditor checks
   the sentence.
8. PrismShine checks the retrieval trace and, when a sentence exists, the
   sentence against those paragraphs. The judge stays off. An abstention
   sentence is kept. Any other blocked sentence is replaced.
9. Creative writing runs only when the prompt classifier names a reason, or
   when the caller turns it on. The gather node loads every paragraph of the
   articles in the shortlist and ranks the words that share a paragraph with
   the prompt. Those ranked paragraphs are passed to the realizer. Each
   generated sentence is checked by the auditor and the numeric span grammar.
   A plain question skips this step.
10. Model01 writes the sentence from the prompt and the stored records. It
    runs after math, finance, and the event frame, and before the reply. A
    blocked prompt skips it. A withheld sentence stays withheld.
11. A reply node adds a preface, follow-ups, and next steps taken from the
    passages and the open questions. It leaves the checked sentence as the
    body. When Model01 verified a sentence and no specialist owns the turn,
    that sentence is what is spoken. When creative writing ran, that passage
    is appended after the checked sentence. Discovery still runs only when
    the caller asks for it.

A proposition is stored only when the source supplies one. VectorPrism's
offline heuristic extractor can add a causal graph and numeric attributes
from the retrieved texts. A measurement written in a chunk, such as a body
length in centimetres, is copied onto that chunk alone, and "up to" stays
a maximum in the claim's provenance. A policy rule and an objective are
not inferred from those texts. PrismManifest's span grammar then allows only numeric
tokens that were cut from those chunks. The signed tool gate is separate
and needs an Ed25519 keyring.
"""

from __future__ import annotations

import math
import os
import re
import threading
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from cpu_llm.external_fallback import ExternalLLMFallback
from cpu_llm.prismlexicon import lexical_delivery

import numpy as np
from vectorprism.tensor_contract import PSMTensorContract
from chorusgraph.core import END, START, Graph
from chorusgraph.core.node import dict_node_adapter
from chorusgraph.persistence.sqlite_graph_store import SqliteGraphStore
from prismcortex.models import DeltaOp, Node, Operation, StateDelta
from prismguard.runtime.factory import create_checker_rules_only
from prismresonance import FrequencyFamily, PrismResonance
from prismthinker.adapters.chorusgraph import to_chorusgraph
from prismthinker.adapters.vectorprism import RetrievedDocument, from_vectorprism
from prismthinker.config import EngineConfig
from prismthinker.core.schemas import EpistemicRegime, ReasoningContext

from cpu_llm.access import AccessError, CallerContext, StorageError, TenantNotFoundError, keep_allowed
from cpu_llm.agents.discovery import run_discovery
from cpu_llm.agents.imagine import compose_imagination
from cpu_llm.agents.reply import compose_reply
from cpu_llm.classifier import (
    creative_writing_trigger,
    deep_search_trigger,
    explain_trigger,
    finance_trigger,
    list_trigger,
    math_trigger,
    source_trigger,
    summary_trigger,
)
from cpu_llm.formats import draft_trigger, install_output_formats, parse_order
from cpu_llm.format_sense import FormatSense, semantic_reason
from cpu_llm.comparison import comparison_sides, possibilities_by_side, rows_for_side
from cpu_llm.channels import _content_words, complexity_reasons, judge_readings, read_channel
from cpu_llm.audit.entailment import EpistemicEntailmentAuditor
from cpu_llm.catalog import article_slug, label_retrieval, title_slugs
from cpu_llm.cognition.adapter import PrismCognitionSubspaceAdapter
from cpu_llm.grounding import shine_gate, verify_grounding
from cpu_llm.ir.schema import EIRProposition
from cpu_llm.manifest_spans import answer_numbers_allowed, build_span_grammar, canonical_values
from cpu_llm.measurements import extract_stated_measurements, stated_million_amount
from cpu_llm.realizer.surface import SemanticSurfaceRealizer
from cpu_llm.retrieval import DENSE_CORE_FLOOR, VectorPrismIndex
from cpu_llm.thinker_pool import WarmPrismThinker
from cpu_llm.word_taxonomy import bind_word_taxonomy, load_word_index, recall_document_ids

TENSOR_DIM = 1024


def resonance_amplitude(tensor: np.ndarray) -> np.ndarray:
    """Unit dense core in the 1024-d layout. The header is not an embedding.

    VectorPrism stores a unix timestamp in header slots 3 and 4 by reinterpreting
    the integer bits as float32. That bit pattern is about 1e26, and a float32
    dot product of two such headers overflows to infinity. The dense core is the
    trained channel and is already a unit vector. The other five channels are
    still initialization; the disentangled slice alone has a norm near 12, so
    mixing it in would rank that noise and drop the real matches under the
    coherence shield.
    """
    vector = np.asarray(tensor, dtype=np.float64).reshape(-1)
    if vector.shape != (TENSOR_DIM,):
        raise ValueError(f"expected a {TENSOR_DIM}-d tensor, got {vector.shape}")
    dense = PSMTensorContract.DENSE_CORE
    part = vector[dense.start : dense.end]
    norm = float(np.linalg.norm(part))
    if not math.isfinite(norm) or norm == 0.0:
        raise ValueError("dense channel is not a finite non-zero vector")
    amplitude = np.zeros(TENSOR_DIM, dtype=np.float32)
    amplitude[dense.start : dense.end] = (part / norm).astype(np.float32)
    return amplitude


def default_checkpoint() -> Path:
    from cpu_llm.retrieval import default_checkpoint as checkpoint

    return checkpoint()


_STATE_NOTICE = set()


def resolve_state_dir(state_dir: str | Path | None = None) -> Path:
    """Where local state (resonance, word tags, relations, graph store) lives, as an absolute path.

    Order: the ``state_dir`` argument, then ``CPU_LLM_STATE_DIR``, then ``.chorusgraph`` under the current working
    directory (the historical default). The default depends on where the process starts, so it is logged once.
    """
    import logging

    chosen = state_dir or os.environ.get("CPU_LLM_STATE_DIR")
    path = Path(chosen or ".chorusgraph").expanduser().resolve()
    if not chosen and str(path) not in _STATE_NOTICE:
        _STATE_NOTICE.add(str(path))
        logging.getLogger("cpu_llm").warning(
            "cpu-llm local state: %s (relative to the working directory; pass state_dir= or set "
            "CPU_LLM_STATE_DIR to keep it fixed)", path)
    return path


class Appliance:
    def __init__(
        self,
        checkpoint: Path | None = None,
        *,
        dsn: str | None = None,
        child_safety: bool | None = None,
        namespace: str | None = None,
        on_escalate: Any = None,
        reference_backend: Any = None,
        prompt_backend: Any = None,
        resonance_tags: bool = False,
        strict_evidence: bool = False,
        small_talk: bool = True,
        external_llm_fallback: ExternalLLMFallback | None = None,
        query_rewriter: Any = None,
        policy_assistant: Any = None,
        literature_reviewer: Any = None,
        prismlexicon: bool = False,
        state_dir: str | Path | None = None,
    ) -> None:
        from cpu_llm.child_safety import ChildSafetyGate, enabled_by_default

        if type(strict_evidence) is not bool:
            raise ValueError('strict_evidence must be a boolean')
        self.strict_evidence = strict_evidence
        if type(small_talk) is not bool:
            raise ValueError('small_talk must be a boolean')
        self.small_talk = small_talk
        self.external_llm_fallback = external_llm_fallback
        if query_rewriter is not None and not callable(query_rewriter):
            raise ValueError("query_rewriter must be a callable or None")
        self.query_rewriter = query_rewriter
        if policy_assistant is not None and not callable(policy_assistant):
            raise ValueError("policy_assistant must be a callable or None")
        self.policy_assistant = policy_assistant
        if literature_reviewer is not None and not callable(literature_reviewer):
            raise ValueError('literature_reviewer must be a callable or None')
        self.literature_reviewer = literature_reviewer
        if type(prismlexicon) is not bool:
            raise ValueError('prismlexicon must be a boolean')
        self.prismlexicon = prismlexicon

        # A namespace gets its own Postgres schema and its own local memory folder.
        self.namespace = _namespace_slug(namespace) if namespace else None
        self.tenant_id = self.namespace or "cpu-llm"
        if self.namespace:
            try:
                dsn = _namespace_dsn(dsn or os.environ.get("VECTORPRISM_PG_DSN") or _local_dsn(), self.namespace)
            except AccessError:
                raise
            except Exception as exc:
                raise StorageError("the database schema could not be opened") from exc
        _warn_unsupported_child_safety(child_safety=child_safety, on_escalate=on_escalate)
        self.child_safety = ChildSafetyGate(
            enabled=enabled_by_default() if child_safety is None else child_safety,
            on_escalate=on_escalate,
        )
        self._conversations: dict[str, Any] = {}
        self.index = VectorPrismIndex(
            checkpoint or default_checkpoint(),
            backend="pgvector",
            dsn=dsn,
        )
        if self.namespace:
            from cpu_llm.retrieval import ensure_namespace_vectors

            ensure_namespace_vectors(self.index, self.namespace)
        self.guard = create_checker_rules_only()
        self.thinker = WarmPrismThinker()
        self._bound = threading.local()
        self._seats = None
        self._thinker_factory = WarmPrismThinker
        self.cognition = PrismCognitionSubspaceAdapter()
        self.realizer = SemanticSurfaceRealizer()
        self.auditor = EpistemicEntailmentAuditor()
        self.shine = shine_gate()
        # Deep search keeps a reached paragraph only when its dense-core cosine to the prompt is at least this.
        # None keeps every reached paragraph.
        self.deep_min_similarity: float | None = DENSE_CORE_FLOOR
        self.payment_policy = _payment_evaluator()
        cache = resolve_state_dir(state_dir) / "cpu-llm" / (self.namespace or "")
        cache.mkdir(parents=True, exist_ok=True)
        self.state_dir = cache
        self.resonance = PrismResonance.create(
            embedding_dim=TENSOR_DIM,
            onnx_path=cache / "resonance_1024.onnx",
            state_path=cache / "resonance_state.db",
            coherence_threshold=-1.0,
            auto_sleep=False,
        )
        self.memory = SqliteGraphStore(cache / "graph_store.db", tenant_id=self.tenant_id)
        install_output_formats(self.memory)
        self.format_sense = FormatSense(self.memory, self._encode_sense)
        self.word_tags_path = cache / "word_tags.json"
        self.word_tags = load_word_index(self.word_tags_path)
        self.relations_path = cache / "word_relations.json"
        self.term_relations_path = cache / "term_relations.json"
        from cpu_llm.knowledge_graph import KnowledgeGraph
        from cpu_llm.semantic_foundation import foundation_mode
        from cpu_llm.foundation_store import bundled_foundation
        # Opt-in research mode: pin one immutable public dataset for this appliance.
        self.foundation_mode = foundation_mode()
        self.foundation = bundled_foundation() if self.foundation_mode != "off" else None
        self.index.foundation = self.foundation if self.foundation_mode in {"query","both"} else None
        self.knowledge_graph = KnowledgeGraph(
            cache / "knowledge_graph.db",
            enabled_channels=self.index.pipeline.enabled_channels,
            encode_texts=self.index.pipeline.encode_texts,
            causal_matrix=self.index.engine.causal_matrix,
            model_version=self.index.pipeline.model_version,
            foundation=self.foundation if self.foundation_mode in {"ingest","both"} else None,
        )
        from cpu_llm.clarification import ClarificationLoop
        from cpu_llm.resonance_groups import ResonanceTags
        self.clarifications = ClarificationLoop()
        self.resonance_tags_enabled = bool(resonance_tags)
        self.resonance_tags = ResonanceTags(cache / "resonance_tags.db") if self.resonance_tags_enabled else None
        from cpu_llm.references import ReferenceSessions, CorefereeBackend, FastCorefBackend
        if isinstance(reference_backend, str):
            if reference_backend not in {'coreferee', 'fastcoref'}:
                raise ValueError('reference_backend must be coreferee, fastcoref, an adapter, or None')
            reference_backend = CorefereeBackend() if reference_backend == 'coreferee' else FastCorefBackend()
        self.references = ReferenceSessions(reference_backend)
        from cpu_llm.prompt_ingestion import PromptInterpreter
        self.prompt_interpreter = PromptInterpreter(prompt_backend)
        self._creative_seen: dict[str, str] = {}
        self._session_locks: dict[Any, list[Any]] = {}
        self._session_guard = threading.Lock()
        self.source_slug_path = cache / "source_slugs.json"
        self._turn = None
        self._previous_ids = []
        self._deep_tensors = {}
        self.graph = _compile(self)

    def _slot(self, name: str, factory):
        bound = self.__dict__.get("_bound")
        if bound is None:
            slots = self.__dict__.setdefault("_unbound_slots", {})
            if name not in slots:
                slots[name] = factory()
            return slots[name]
        if not hasattr(bound, name):
            setattr(bound, name, factory())
        return getattr(bound, name)

    def _set_slot(self, name: str, value: Any) -> None:
        bound = self.__dict__.get("_bound")
        if bound is None:
            self.__dict__.setdefault("_unbound_slots", {})[name] = value
            return
        setattr(bound, name, value)

    @property
    def _turn(self) -> dict[str, Any] | None:
        return self._slot("turn", lambda: None)

    @_turn.setter
    def _turn(self, value: dict[str, Any] | None) -> None:
        self._set_slot("turn", value)

    @property
    def _previous_ids(self) -> list[str]:
        return self._slot("previous_ids", list)

    @_previous_ids.setter
    def _previous_ids(self, value: list[str]) -> None:
        self._set_slot("previous_ids", value)

    @property
    def _deep_tensors(self) -> dict[str, Any]:
        return self._slot("deep_tensors", dict)

    @_deep_tensors.setter
    def _deep_tensors(self, value: dict[str, Any]) -> None:
        self._set_slot("deep_tensors", value)

    @contextmanager
    def _session_turn(self, key: Any):
        """Serialize turns that share a session. Other sessions keep their own turn state."""
        if not key:
            yield
            return
        guard = getattr(self, "_session_guard", None)
        if guard is None:
            guard = threading.Lock()
            self._session_guard = guard
        locks = getattr(self, "_session_locks", None)
        if locks is None:
            locks = {}
            self._session_locks = locks
        with guard:
            entry = locks.get(key)
            if entry is None:
                entry = [threading.RLock(), 0]
                locks[key] = entry
            entry[1] += 1  # Count holders and waiters before releasing the registry guard.
        try:
            with entry[0]:
                yield
        finally:
            with guard:
                entry[1] -= 1
                if entry[1] == 0:
                    del locks[key]

    def _encode_sense(self, texts: list[str]):
        """Frozen retrieval encoder. The semantic trigger uses this space, not a second model."""
        return self.index.pipeline.encoder.encode(list(texts))

    def index_chunks(
        self,
        chunks: list[tuple[str, str]],
        propositions: dict[str, EIRProposition] | None = None,
    ) -> int:
        """Store source chunks. The caller has already split the source.

        A proposition stored under a document id is the symbolic form of that
        chunk. Retrieval can then deliberate it. A chunk with no proposition
        stays text evidence.
        """
        bound = propositions or {}
        stored: list[tuple[str, np.ndarray]] = []
        edges = _passage_edges(self, chunks)
        _term_relations(self, chunks)
        graph = getattr(self,"knowledge_graph",None)
        prepared = graph.prepare(chunks) if graph is not None and getattr(graph,"foundation",None) is not None else None
        indexer = _taxonomy_indexer(self)
        vectors = self.index.save_catalog_chunks(chunks)
        if graph is not None:
            if prepared is not None:
                graph.replace(chunks,prepared=prepared)
            else:
                graph.replace(chunks)
        for (document_id, chunk_text), vector in zip(chunks, vectors, strict=True):
            tensor = np.asarray(vector, dtype=np.float32).reshape(-1)
            signed, hands = _signed_row(self.index.db, document_id, chunk_text, tensor, edges)
            stored.append((document_id, signed))
            tags = indexer.build_chunk_tags(document_id, chunk_text, signed)
            _remember_chunk(
                self.memory,
                document_id,
                chunk_text,
                signed,
                bound.get(document_id),
                tags,
                hands,
            )
        if chunks:
            _bind_stored_words(
                self,
                chunks,
                [tensor for _document_id, tensor in stored],
            )
            _store_resonance_tags(self, chunks)
        return len(chunks)

    def catalog_chunks(
        self,
        chunks: list[tuple[str, str]],
        propositions: dict[str, EIRProposition] | None = None,
        *,
        replace_prefix: str | None = None,
        encoder_workers: int = 1,
    ) -> int:
        """Store every chunk, and store a proposition when one was supplied.

        Encode each chunk once and reuse its tensor for the graph.
        """
        graph = getattr(self,"knowledge_graph",None)
        prepared = graph.prepare(chunks) if graph is not None and getattr(graph,"foundation",None) is not None else None
        vectors = self.index.save_catalog_chunks(chunks, replace_prefix=replace_prefix,
                                                 encoder_workers=encoder_workers)
        if graph is not None:
            if prepared is not None:
                graph.replace(chunks,prefix=replace_prefix,prepared=prepared)
            else:
                graph.replace(chunks,prefix=replace_prefix)
        bound = propositions or {}
        known = {node.id: node for node in self.memory.all_nodes()}
        pending: dict[str, str] = {}
        ops: list[DeltaOp] = []
        indexer = _taxonomy_indexer(self)
        edges = _passage_edges(self, chunks)
        _term_relations(self, chunks)
        signed_rows: list[np.ndarray] = []
        for (document_id, chunk_text), vector in zip(chunks, vectors):
            tensor = np.asarray(vector, dtype=np.float32).reshape(-1)
            signed, hands = _signed_row(self.index.db, document_id, chunk_text, tensor, edges)
            signed_rows.append(signed)
            tags = indexer.build_chunk_tags(document_id, chunk_text, signed)
            op = _assimilation(
                self.memory,
                document_id,
                chunk_text,
                signed,
                bound.get(document_id),
                known,
                pending,
                tags,
                hands,
            )
            if op is not None and op.node is not None:
                ops.append(op)
                known[op.node.id] = op.node
                pending[chunk_text.strip().lower()] = op.node.id
        if ops:
            self.memory.apply(StateDelta(ops=ops))
        if chunks:
            _bind_stored_words(self, chunks, signed_rows)
        _store_resonance_tags(self, chunks, replace_prefix=replace_prefix)
        return len(chunks)

    def ingest(self, source: str | Path | Any, *, encoder_workers: int = 1,
               consolidate: str = "each", validate: str = "off") -> dict[str, Any]:
        """Store a file, a folder, or a ``SourceDocument`` the caller already split.

        Each paragraph joins the same index as the paragraphs already stored.
        Reading the same source again replaces that source's paragraphs.
        A sheet connection is stored as a word edge beside the paragraph.

        ``consolidate="each"`` (default) runs the resonance consolidation after every document, as before.
        ``consolidate="end"`` runs it once after all documents of this call: much faster for a folder on a large
        knowledge base, but the resonance state goes through fewer decay cycles, so it is opt-in.

        ``validate="report"`` adds a ``validation`` report (``kb_validation``) for the chunks of this call.
        ``validate="repair"`` also joins text-extraction breaks that this call's own text attests ("kno wledge" ->
        "knowledge" when "knowledge" occurs elsewhere) before storing; the report counts every repair. ``"off"``
        (default) stores the text as given.
        """
        from cpu_llm.clauses import propositions_for
        from cpu_llm.documents import chunks_for, open_source, replace_prefix
        from cpu_llm.relations import add_edges

        if type(encoder_workers) is not int or not 1 <= encoder_workers <= 4:
            raise ValueError("encoder_workers must be an integer from 1 to 4")
        if consolidate not in ("each", "end"):
            raise ValueError('consolidate must be "each" or "end"')
        if validate not in ("off", "report", "repair"):
            raise ValueError('validate must be "off", "report" or "repair"')
        if consolidate == "end":
            self._defer_consolidation = True
            try:
                return self.ingest(source, encoder_workers=encoder_workers, validate=validate)
            finally:
                self._defer_consolidation = False
                self.resonance.sleep()
                if getattr(self, "term_relations_path", None) is not None:
                    from cpu_llm.term_relations import flush_table

                    flush_table(self.term_relations_path)

        documents = open_source(source)
        registry = getattr(self, "source_slug_path", None)
        if registry is not None:
            from cpu_llm.documents import claim_source_names

            claim_source_names(registry, [document.name for document in documents])
        stored = 0
        ids: list[str] = []
        connections = 0
        prepared = [(document, chunks_for(document)) for document in documents]
        repairs = 0
        if validate == "repair":
            from cpu_llm.kb_validation import repair_text, vocabulary

            vocab = vocabulary(text for _document, chunks in prepared for _id, text in chunks)
            fixed = []
            for document, chunks in prepared:
                rows = []
                for document_id, text in chunks:
                    text, count = repair_text(text, vocab)
                    repairs += count
                    rows.append((document_id, text))
                fixed.append((document, rows))
            prepared = fixed
        for document, chunks in prepared:
            stored += self.catalog_chunks(
                chunks,
                propositions_for(chunks),
                replace_prefix=replace_prefix(document),
                **({"encoder_workers": encoder_workers} if encoder_workers != 1 else {}),
            )
            ids.extend(document_id for document_id, _text in chunks)
            pairs = [(left, right) for left, right, _label in document.connections]
            if pairs:
                connections += add_edges(self.relations_path, pairs)
        result = {
            "documents": len(documents),
            "chunks": stored,
            "ids": ids,
            "connections": connections,
        }
        if validate != "off":
            from cpu_llm.kb_validation import validate_chunks

            report = validate_chunks([dict(document_id=i, chunk_text=t) for _d, chunks in prepared for i, t in chunks])
            report["repairs_applied"] = repairs
            result["validation"] = report
        return result

    def validate_kb(self, topic: str | None = None, *, source: str | None = None, extract: bool = True,
                    caller: Any | None = None) -> dict[str, Any]:
        """Grade the stored knowledge base for the reasoning engines (read-only; see ``kb_validation``).

        Covers the chunks this caller may read, optionally one source. ``topic`` adds coverage; ``extract`` measures
        the relations each document gives Frontier, Deepen and Invention. Nothing is deleted or rewritten.
        """
        from cpu_llm.access import source_allowed
        from cpu_llm.kb_validation import validate_chunks
        from cpu_llm.source_delete import source_prefix

        if topic is not None and (not isinstance(topic, str) or len(topic) > 240):
            raise ValueError("topic must be a string of at most 240 characters")
        context = _caller_for(self, caller)
        allowed = None if context is None else context.allowed_sources
        rows, when = self.index.strict_source_rows(allowed, max_rows=100_000)
        prefix = None if source is None else source_prefix(source)
        rows = [row for row in rows if source_allowed(row["document_id"], allowed)
                and (prefix is None or row["document_id"].startswith(prefix))]
        report = validate_chunks(rows, topic=topic, extract=extract)
        report.update(as_of=str(when), source_prefix=prefix)
        return report

    def correct(
        self,
        document_id: str,
        prior_sentence: str,
        new_sentence: str,
        *,
        actor_id: str,
        timestamp: int,
        caller: Any | None = None,
    ) -> dict[str, Any]:
        """Store a round-tripped replacement beside the old sentence.

        The old node stays. The vector row's validity interval closes at
        ``timestamp``. A caller whose source list excludes this document is
        refused before the graph is written.
        """
        from cpu_llm.access import SourceForbidden, source_allowed
        from cpu_llm.corrections import apply_correction
        from cpu_llm.source_delete import source_prefix

        context = _caller_for(self, caller)
        if context is not None and not source_allowed(source_prefix(document_id), context.allowed_sources):
            raise SourceForbidden("that source is outside this caller's scope")
        result = apply_correction(
            self.memory,
            self.index,
            document_id=document_id,
            prior_sentence=prior_sentence,
            new_sentence=new_sentence,
            actor_id=actor_id,
            timestamp=timestamp,
        )
        if getattr(self, "knowledge_graph", None) is not None:
            self.knowledge_graph.delete_prefix(document_id + "-v")
            self.knowledge_graph.replace([(document_id, ""), (result["new_id"], new_sentence)])
        _correct_resonance_tags(self, document_id, prior_sentence, result["new_id"], new_sentence)
        return result

    def chunk_inventory(self, source: str | None = None, *, limit: int = 50, offset: int = 0,
                        caller: Any | None = None) -> dict[str, Any]:
        """List and count live chunk IDs visible to this caller."""
        from cpu_llm.source_delete import source_prefix

        context = _caller_for(self, caller)
        prefix = None if source is None else source_prefix(source)
        count, ids = self.index.chunk_inventory(
            None if context is None else context.allowed_sources, prefix=prefix, limit=limit, offset=offset)
        return dict(source_prefix=prefix, chunk_count=count, chunk_ids=ids,
                    next_offset=offset + len(ids) if offset + len(ids) < count else None)

    def delete_chunk(self, document_id: str, *, confirmation: str | None = None,
                     caller: Any | None = None) -> dict[str, Any]:
        """Preview an exact chunk deletion, or apply its explicit confirmation."""
        from cpu_llm.source_delete import control_chunk_delete

        return control_chunk_delete(self, document_id, confirmation, caller=caller)

    def delete_source(self, source: str, *, caller: Any | None = None) -> dict[str, Any]:
        """Remove one source from the vector index, the graph, and the word index.

        ``source`` is a file name, a document id, or the ingest id prefix.
        The PrismResonance ledger and the shared word-relation file are not rebuilt.
        Resonance tags for the source are removed.
        """
        from cpu_llm.access import SourceForbidden, require_admin, source_allowed
        from cpu_llm.source_delete import delete_stored_source, source_prefix

        context = _caller_for(self, caller)
        require_admin(context)
        if context is not None and not source_allowed(source_prefix(source), context.allowed_sources):
            raise SourceForbidden("that source is outside this caller's scope")
        result = delete_stored_source(
            self.index,
            self.memory,
            self.word_tags,
            self.word_tags_path,
            source,
            resonance_tags=_resonance_store(self),
        )
        if getattr(self, "knowledge_graph", None) is not None:
            self.knowledge_graph.delete_prefix(source_prefix(source))
        return result

    def upsert(self, document_id: str, chunk_text: str) -> int:
        return self.index_chunks([(document_id, chunk_text)])

    def active_thinker(self) -> WarmPrismThinker:
        """The thinker for this thread's seat. The default ask uses the appliance thinker."""
        bound = getattr(self._bound, "thinker", None)
        return self.thinker if bound is None else bound

    def share_session_clock(self) -> None:
        """One clock governs clarifications, references, and parent plans."""
        clock = self.clarifications.clock
        if getattr(self, "references", None) is not None:
            self.references.clock = clock
        sessions = getattr(self, "request_sessions", None)
        if sessions is not None:
            sessions.clock = clock

    def clear_session_state(self) -> None:
        """Drop every in-memory pending plan. A restart must not resume one."""
        self.clarifications.pending.clear()
        if getattr(self, "references", None) is not None:
            self.references.states.clear()
        sessions = getattr(self, "request_sessions", None)
        if sessions is not None:
            sessions.states.clear()
        invention_sessions = getattr(self, 'invention_sessions', None)
        if invention_sessions is not None:
            with invention_sessions.lock:
                invention_sessions.states.clear()

    @staticmethod
    def evaluate_invention_constraints(hypothesis, *, model, predict, axes, observable_units, limits):
        """Evaluate sourced numerical bounds for an explicitly selected hypothesis."""
        from cpu_llm.constraint_evaluator import evaluate_invention_constraints

        return evaluate_invention_constraints(hypothesis, model=model, predict=predict, axes=axes,
                                              observable_units=observable_units, limits=limits)

    @staticmethod
    def run_research_test(workspace, card_id, **inputs):
        """Evaluate a selected research card with an application-supplied model."""
        from cpu_llm.research_workspace import run_research_test

        return run_research_test(workspace, card_id, **inputs)

    @staticmethod
    def scan_leptogenesis(hypothesis, *, axes, limits):
        """Evaluate a selected hypothesis with the illustrative leptogenesis adapter."""
        from cpu_llm.leptogenesis import scan_leptogenesis

        return scan_leptogenesis(hypothesis, axes=axes, limits=limits)

    def draft_policy(self, source, topic, extractor, *, effective_from, effective_until=None, links=None, caller=None):
        """Extract a reviewable draft from one authorized source without publishing it."""
        from cpu_llm.policy_ingestion import draft_policy

        return draft_policy(self, source, topic, extractor, effective_from=effective_from,
                            effective_until=effective_until, links=links, caller=caller)

    def check_policy_draft(self, draft, witnesses, *, caller=None):
        """Evaluate reviewer-supplied cases against the draft before publication."""
        from cpu_llm.policy_ingestion import check_policy_draft

        return check_policy_draft(self, draft, witnesses, caller=caller)

    def publish_policy(self, draft, *, approval_sha256, supersedes=None, witnesses=None, caller=None):
        """Commit the reviewed draft and index its individual rules."""
        from cpu_llm.policy_ingestion import publish_policy

        return publish_policy(self, draft, approval_sha256=approval_sha256, supersedes=supersedes,
                              witnesses=witnesses, caller=caller)

    def retrieve_policy_rules(self, source, topic, effective_on, query, *,
                              top_k=5, budget=10, as_of=None, caller=None, relations=None):
        """Retrieve approved rules and expand their cited links in scope."""
        from cpu_llm.policy_ingestion import retrieve_policy_rules

        return retrieve_policy_rules(self, source, topic, effective_on, query, top_k=top_k,
                                     budget=budget, as_of=as_of, caller=caller, relations=relations)

    @lexical_delivery
    def evaluate_policy_claims(self, claims, *, caller=None, as_of=None):
        """Return per-claim verified decisions for explicitly reviewed policy requests."""
        from cpu_llm.policy_claims import evaluate_claims

        return evaluate_claims(self, claims, caller=caller, as_of=as_of)

    def answer_reviewed_blueprint(self, question, plans, *, caller=None, as_of=None):
        """Match an unresolved question to caller-configured reviewed claim plans."""
        from cpu_llm.blueprint_claims import resolve_blueprint_claims

        return resolve_blueprint_claims(self, question, plans, caller=caller, as_of=as_of)

    def resume_policy_gap(self, question, plans, answers, *, caller=None, as_of=None):
        """Recheck reviewed policy claims with explicitly confirmed missing facts."""
        from cpu_llm.blueprint_claims import resolve_blueprint_claims

        return resolve_blueprint_claims(self, question, plans, caller=caller, as_of=as_of,
                                        gap_answers=answers)

    def prepare_expanded_policy_prompt(self, question, *, plans=None, caller=None, as_of=None):
        """Assemble a reasoning prompt from a scoped retrieval or reviewed-claim run."""
        from cpu_llm.expanded_policy_prompt import assemble_expanded_policy_prompt

        if plans is None:
            result = self.ask(question, caller=caller, as_of=as_of, recovery={"recursive": True, "trace": True})
        else:
            result = self.answer_reviewed_blueprint(question, plans, caller=caller, as_of=as_of)
        backend = getattr(getattr(self, "references", None), "backend", None)
        return assemble_expanded_policy_prompt(question, result, reference_backend=backend)

    async def deliberate_policy_prompt(self, question, *, plans=None, caller=None, as_of=None):
        """Run an offline Cognition review over the expanded policy prompt."""
        from cpu_llm.policy_deliberation import deliberate_expanded_policy

        prepared = self.prepare_expanded_policy_prompt(question, plans=plans, caller=caller, as_of=as_of)
        return await deliberate_expanded_policy(prepared)

    async def suggest_policy_fallback(self, question, complete=None, *, cognition=False, plans=None,
                                      caller=None, as_of=None, action_statistics=None, typed_rule_links=True):
        """Request an unverified model interpretation when scoped policy evidence is insufficient."""
        from time import perf_counter
        from cpu_llm.expanded_policy_fallback import suggest_expanded_policy_answer
        from cpu_llm.expanded_policy_prompt import assemble_expanded_policy_prompt

        started = perf_counter()
        result = self.ask(question, caller=caller, as_of=as_of,
                          recovery={"staged": True, "reviewed_plans": plans,
                                    "action_statistics": action_statistics, "typed_rule_links": typed_rule_links})
        stages = list((result.get("staged_recovery") or {}).get("stages") or [])
        if not stages:
            stages.append({"stage": "normal_answer", "status": result.get("answer_status") or result.get("status"),
                           "elapsed_ms": round((perf_counter() - started) * 1000, 2),
                           "reply": (result.get("reply") or {}).get("text"),
                           "stop_reason": "returned_before_recovery"})
        if plans is not None and not any(stage["stage"] == "reviewed_logic" for stage in stages):
            from cpu_llm.blueprint_claims import resolve_blueprint_claims

            started = perf_counter()
            result = resolve_blueprint_claims(self, question, plans, caller=caller, as_of=as_of,
                                             baseline=result)
            stages.append({"stage": "reviewed_claims", "status": result.get("answer_status"),
                           "elapsed_ms": round((perf_counter() - started) * 1000, 2),
                           "matches": result.get("claim_matches", []),
                           "outcomes": [{"id": row["id"], "status": row["status"]}
                                        for row in result.get("reviewed_claims", [])]})
        started = perf_counter()
        prepared = assemble_expanded_policy_prompt(question, result)
        stages.append({"stage": "final_expand", "status": prepared["payload"]["status"],
                       "elapsed_ms": round((perf_counter() - started) * 1000, 2),
                       "chunk_ids": [row["chunk_id"] for row in prepared["payload"]["retrieved_passages"]]})
        started = perf_counter()
        fallback = await suggest_expanded_policy_answer(prepared, complete, cognition=cognition)
        stages.append({"stage": "llm_fallback", "status": fallback["status"], "cognition": cognition,
                       "elapsed_ms": round((perf_counter() - started) * 1000, 2),
                       "proposed_decision": (fallback.get("proposal") or {}).get("decision"),
                       "reason": fallback.get("reason"),
                       "error_type": fallback.get("error_type")})
        from cpu_llm.policy_vector_retry import retrieve_policy_shift, select_policy_shift

        shift = select_policy_shift(prepared["payload"])
        if shift is not None and all(self.guard.check(text).decision == "allow"
                                     for text in (question, shift.target, shift.subtract)):
            from cpu_llm.request_planner import dispatch_request

            started = perf_counter()
            context = _caller_for(self, caller)
            existing = {row["chunk_id"] for row in prepared["payload"]["retrieved_passages"]}
            retry_passages = keep_allowed(retrieve_policy_shift(
                self.index, question, shift, allowed=None if context is None else context.allowed_sources,
                as_of=as_of,
            ), None if context is None else context.allowed_sources)
            new_ids = [row["document_id"] for row in retry_passages if row["document_id"] not in existing]
            candidate = dispatch_request(self, question, None, {
                "caller": caller, "as_of": as_of, "_retrieval_hint": shift,
            }) if new_ids else {}
            passed = (candidate.get("answer_status") == "answered" and candidate.get("audit_passed") is True
                      and bool(candidate.get("answer_evidence")) and not candidate.get("access_error"))
            candidate_status = candidate.get("answer_status") or candidate.get("status")
            stages.append({"stage": "vector_retry", "status": "searched" if new_ids else "no_new_evidence",
                           "target_claim": shift.claim_id, "target_query": shift.target,
                           "retrieved_chunk_ids": [row["document_id"] for row in retry_passages],
                           "evaluation_status": candidate_status,
                           "reply": (candidate.get("reply") or {}).get("text"),
                           "new_chunk_ids": new_ids,
                           "verified_answer": passed,
                           "elapsed_ms": round((perf_counter() - started) * 1000, 2)})
            if passed:
                result = candidate
            elif plans is not None and new_ids:
                from cpu_llm.blueprint_claims import resolve_blueprint_claims

                combined = {**result, "passages": [*(result.get("passages") or []), *retry_passages]}
                expanded = assemble_expanded_policy_prompt(question, combined)
                adjudicated = resolve_blueprint_claims(
                    self, question, plans, caller=caller, as_of=as_of,
                    baseline={**combined, "answer_status": "insufficient_evidence"}, expanded=expanded,
                )
                prior_claims = {row["id"] for row in result.get("reviewed_claims", []) if row.get("answer_evidence")}
                verified_claims = {row["id"] for row in adjudicated.get("reviewed_claims", [])
                                   if row.get("answer_evidence")}
                if prior_claims < verified_claims:
                    result = adjudicated
            prepared = assemble_expanded_policy_prompt(question, result)
        else:
            stages.append({"stage": "vector_retry", "status": "skipped",
                           "reason": "no_eligible_shift" if shift is None else "guard"})
        return {"prepared": prepared, "fallback": fallback, "stages": stages}

    def reasoning_nodes(self):
        """List the conceptual-reasoning nodes (name, mathematical equivalent, supported modes)."""
        from cpu_llm.reasoning import describe
        return describe()

    def semantic_understanding(self, message, *, caller):
        """Run SUN independently on a trusted scoped caller, without app.ask.

        This specialist returns a read-only shadow receipt, not a production
        answer. Authentication is the host's responsibility, just as for ask.
        """
        from cpu_llm.semantic_understanding_node import run_semantic_understanding
        context = _caller_for(self, caller)
        return run_semantic_understanding(self, message, context=context)

    def prism_wisdom(self, message, *, caller):
        """Read-only, authenticated Wisdom specialist; never a production answer."""
        from cpu_llm.prism_wisdom import run_prism_wisdom
        context = _caller_for(self, caller)
        return run_prism_wisdom(self, message, context=context)

    def conceptual_frontier(self, topic, *, caller=None, as_of=None, limits=None, strict_evidence=False):
        """Generate advisory hypotheses from a bounded scoped retrieval snapshot."""
        from time import time
        from psycopg import Error as PostgresError
        from cpu_llm.conceptual_frontier import conceptual_target, run_pilot
        from cpu_llm.frontier import FrontierLimits
        from cpu_llm.reasoning_recovery import dense_encoder
        from cpu_llm.strict_evidence import requested

        if not isinstance(topic, str) or not topic.strip() or len(topic) > 1000:
            raise ValueError("conceptual frontier requires a topic of up to 1000 characters")
        strict, query = requested(topic, strict_evidence)
        empty = {"schema": "conceptual-frontier-v1", "topic": topic, "claim_status": "UNVERIFIED_HYPOTHESIS",
                 "promotion": "blocked", "index_write": False, "candidates": [], "rotations": []}
        if self.guard.check(topic).decision != "allow":
            return {**empty, "status": "policy_blocked", "stop_reason": "guard"}
        if strict or getattr(self, "strict_evidence", False):
            return {**empty, "status": "policy_blocked", "stop_reason": "strict_evidence"}
        target = conceptual_target(query)
        if target is None:
            return {**empty, "status": "insufficient_evidence", "stop_reason": "no_target_concept"}
        context = _caller_for(self, caller)
        allowed = None if context is None else context.allowed_sources
        if allowed is not None and not allowed:
            return {**empty, "status": "insufficient_evidence", "stop_reason": "empty_scope"}
        pipeline = getattr(self.index, "pipeline", None)
        if pipeline is None:
            return {**empty, "status": "unavailable", "stop_reason": "no_encoder"}
        limits = limits or FrontierLimits(max_candidates=1000, max_edges=256, max_results=20,
                                          min_results=1, max_seconds=10)
        snapshot = int(time()) if as_of is None else as_of
        try:
            hits = (self.index.search(query, top_k=24, as_of=snapshot) if allowed is None else
                    self.index.search_allowed(query, allowed, top_k=24, as_of=snapshot))
        except (PostgresError, RuntimeError, OSError):
            return {**empty, "status": "unavailable", "stop_reason": "retrieval_failed"}
        rows = keep_allowed(hits, allowed)
        result = run_pilot(target, rows, dense_encoder(pipeline), limits=limits)
        return {**result, "topic": topic, "target_concept": target, "snapshot": snapshot,
                "retrieved_chunk_ids": [row["document_id"] for row in rows]}

    def reason(self, node, *, mode="decide", **payload):
        """Call one conceptual-reasoning node by name. Advisory: it never changes a deterministic answer and
        writes nothing to the index. ``mode='decide'`` returns the node's graded verdict; ``mode='embed'``
        returns its representation. Both carry ``claim_status='UNVERIFIED_HYPOTHESIS'``."""
        from cpu_llm.reasoning import get
        from cpu_llm.reasoning.base import ReasoningResult
        engine = get(node)
        if mode == "embed":
            out = engine.embed(**payload)
            if isinstance(out, ReasoningResult):
                return out.public()
            if hasattr(out, "tolist"):
                out = out.tolist()
            return dict(schema=f"reasoning.{node}.embed", node=node, mode="embed",
                        claim_status="UNVERIFIED_HYPOTHESIS", promotion="blocked", index_write=False,
                        representation=out)
        if mode != "decide":
            raise ValueError("mode must be 'decide' or 'embed'")
        return engine.decide(**payload).public()

    def reasoning_recovery(self, topic, *, rows=None, as_of=None, nodes=None, theta=None):
        """Advisory multi-node conceptual recovery for a topic the deterministic engines could not resolve.

        Used for invention seeds and when Frontier returns ``insufficient_evidence`` (it found nothing on the
        topic). It reaches for conceptually related evidence with the reasoning nodes and returns graded,
        source-cited ``UNVERIFIED_HYPOTHESIS`` leads. It never changes a deterministic answer and writes nothing
        to the index. With no encoder it reports a skip, so CPU-only callers keep working.
        """
        from cpu_llm.reasoning_recovery import dense_encoder, reasoning_recovery
        pipeline = getattr(getattr(self, "index", None), "pipeline", None)
        if pipeline is None:
            return dict(schema="reasoning-recovery-v1", topic=topic, status="skipped", reason="no_encoder",
                        claim_status="UNVERIFIED_HYPOTHESIS", promotion="blocked", index_write=False, leads=[])
        if rows is None:
            rows, _ = self.index.strict_source_rows(None, as_of=as_of)
        extra = {}
        if nodes is not None:
            extra["nodes"] = nodes
        if theta is not None:
            extra["theta"] = theta
        return reasoning_recovery(topic, rows, dense_encoder(pipeline), **extra)

    def reason_about(self, subject, relation, object, *, via=(), premises=(), context=False, as_of=None):
        """Reason about one claim with every applicable conceptual node (auto-routed).

        One call: the router selects the faithful modes, builds their payloads, runs them, and returns readings
        grouped by family (logic / uncertainty / structural) with disagreements flagged and a short rationale.
        ``premises`` are source citations backing the claim's links; ``context=True`` pulls the authorized snapshot
        so competing/opposing evidence is considered (slower on a large KB). Advisory: nothing is written or
        promoted; the result is ``UNVERIFIED_HYPOTHESIS``.
        """
        from cpu_llm.compound.discovery.reasoning_panel import reason_about
        pipeline = getattr(getattr(self, "index", None), "pipeline", None)
        encode = None
        rows = None
        if pipeline is not None:
            from cpu_llm.reasoning_recovery import dense_encoder
            encode = dense_encoder(pipeline)
            if context:
                rows, _ = self.index.strict_source_rows(None, as_of=as_of)
        foundation=getattr(self,"foundation",None)
        if foundation is not None and getattr(self,"foundation_mode","off") in {"both","query"}:
            from cpu_llm.foundation_reasoning import packet_for_rows, evaluate_claim
            from cpu_llm.reasoning.aggregate import aggregate
            packet=packet_for_rows(rows or (), foundation, f"{subject} {relation} {object}")
            if os.getenv("CPU_LLM_CONDITION_BINDING")=="1":
                from cpu_llm.reasoning_context import ReasoningContext as SharedReasoningContext
                selected={r["document_id"] for r in [*packet["source_statements"],*packet["qualified_statements"]]}
                selected_rows=[r for r in rows or () if r["document_id"] in selected]
                ctx=SharedReasoningContext(rows=selected_rows,relation_context=packet,snapshot=as_of,max_calls=1)
                result=ctx.advise(subject,relation,object,encode=encode)
            else:
                result=evaluate_claim(subject,relation,object,packet,encode=encode)
            return dict(result, **aggregate(result["nodes"]))
        return reason_about(subject, relation, object, via=via, premises=premises, rows=rows, encode=encode)

    def hypothesize(self, topic, *, max_claims=12):
        """Bring every generator, the eighteen reasoning nodes, and the math checker to one topic (one KB).

        Composes existing routes only: screened Frontier and conceptual_frontier generate premise-backed
        relation claims; the eighteen-node panel evaluates each; the engine's own math detector checks any
        quantitative sub-claim; claims are ranked so grounded, cross-corroborated, testable candidates lead.
        Advisory: every claim is an UNVERIFIED_HYPOTHESIS, nothing is promoted or indexed. Returns a ranked
        receipt; see ``cpu_llm.hypothesize`` for the cross-KB runner.
        """
        from cpu_llm.hypothesize import hypothesize_one
        return hypothesize_one(self, topic, namespace=getattr(self, "namespace", None), max_claims=max_claims)

    @lexical_delivery
    def ask(
        self,
        message: str,
        propositions: list[EIRProposition] | None = None,
        *,
        discover: bool = False,
        imagine: bool = False,
        deep: bool = False,
        math: bool = False,
        finance: bool = False,
        payment: Any | None = None,
        authority: Any | None = None,
        objective: Any | None = None,
        hypothesis: Any | None = None,
        causal_graph: Any | None = None,
        realization: str = "deterministic",
        account: bool = False,
        grade: Any = None,
        child_safety: bool | None = None,
        session_id: str | None = None,
        caller: Any | None = None,
        as_of: int | None = None,
        style: Any | None = None,
        strict_evidence: bool = False,
        small_talk: bool | None = None,
        cycle_search: dict | None = None,
        invent: bool = False,
        nammade: bool = False,
        nammade_kappa: float | None = None,
        target_level: str | None = None,
        inference: dict | None = None,
        frontier: bool | dict | None = None,
        deepen: bool | dict | str | None = None,
        compute: bool | dict | None = None,
        derive: bool | dict | None = None,
        orchestration: bool | dict | None = None,
        hybrid: dict | None = None,
        recovery: dict | None = None,
    ) -> dict[str, Any]:
        """Separate explicit compound requests; each task uses the full pipeline."""
        from cpu_llm.request_planner import dispatch_request
        from cpu_llm.strict_evidence import requested, answer
        _warn_unsupported_child_safety(child_safety=child_safety, grade=grade)
        raw_message = message
        enabled, content = requested(message, strict_evidence)
        enabled = enabled or getattr(self, 'strict_evidence', False)
        if recovery is not None:
            from cpu_llm.evidence_recovery import validate_recovery

            recovery = validate_recovery(recovery)
        if re.match(r"^\s*(?:approved )?policy:", content, re.IGNORECASE):
            if (any((discover, imagine, deep, math, finance, invent, nammade))
                    or any(value is not None for value in (propositions, payment, authority, objective,
                        hypothesis, causal_graph, cycle_search, inference, hybrid))
                    or any(value not in (None, False) for value in (compute, derive, frontier, deepen, orchestration))):
                raise ValueError("Submit policy decisions and other specialist requests separately.")
            from cpu_llm.policy_node import execute_policy

            return execute_policy(self, content, caller=caller, as_of=as_of, strict=enabled,
                                  recovery=recovery)
        if orchestration is not None or hybrid is not None:
            # Opt-in Meta-Intelligence Orchestrator (Design 01). The default path below is unchanged.
            from cpu_llm.compound.orchestrator import run_orchestrated, validate_orchestration
            options = validate_orchestration(orchestration)
            hybrid_options = None
            if hybrid is not None:
                from cpu_llm.compound.hybrid import validate_hybrid
                hybrid_options = validate_hybrid(hybrid)
                if hybrid_options['enabled'] and options is None:
                    if orchestration is not None:
                        raise ValueError('hybrid needs orchestration mode adaptive or research, not legacy')
                    options = validate_orchestration({'mode': 'adaptive'})
                if not hybrid_options['enabled']:
                    hybrid_options = None
            if options is not None:
                supplied = dict(frontier=frontier, deepen=deepen, invent=invent, nammade=nammade,
                                cycle_search=cycle_search, inference=inference, compute=compute, derive=derive,
                                payment=payment,
                                authority=authority, objective=objective, hypothesis=hypothesis,
                                causal_graph=causal_graph, discover=discover, imagine=imagine, deep=deep,
                                math=math, finance=finance)
                conflicting = sorted(name for name, value in supplied.items() if value not in (None, False))
                if conflicting:
                    raise ValueError('Submit ' + ', '.join(conflicting)
                                     + ' as a standalone request, not together with orchestration.')
                if propositions is not None or session_id is not None:
                    raise ValueError('orchestration does not accept propositions or session_id yet.')
                return run_orchestrated(self, content, options, caller=caller, as_of=as_of, strict=enabled,
                                        hybrid=hybrid_options)
        from cpu_llm.inference import request_from, execute_inference

        explicit_inference = inference is not None or bool(re.match(r'^(?:please\s+)?infer whether\b', content.strip(), re.I))
        try:
            inference_request = request_from(content, inference)
        except ValueError as exc:
            if inference is not None:
                raise
            from cpu_llm.inference import inference_response
            if self.guard.check(raw_message).decision != 'allow':
                return inference_response(raw_message, self.tenant_id, 'blocked', 'Request blocked.')
            return inference_response(raw_message, self.tenant_id, 'needs_clarification', str(exc))
        from cpu_llm.evidence_analysis import EvidenceAnalysisRequest
        explicit_inference = explicit_inference or isinstance(inference_request, EvidenceAnalysisRequest)
        from cpu_llm.deepen import deepen_seed, execute_deepen, finish_deepen_response
        if deepen is not None and type(deepen) is not bool and not isinstance(deepen, (dict, str)):
            raise ValueError('deepen must be a boolean, a hypothesis text, or a Frontier hypothesis object')
        from cpu_llm.hypothesis_routes import (natural_deepen_target, natural_frontier_topic, recall_frontier,
                                               remember_frontier, recall_deepen, remember_deepen, forget_deepen)
        from cpu_llm.invention import invention_session
        hypothesis_key = invention_session(self, caller, session_id, as_of)
        deepen_target = (deepen if isinstance(deepen, (dict, str)) else
                         deepen_seed(content, forced=True) if deepen is True else deepen_seed(content))
        if deepen_target is None and deepen is None and frontier in (None, False):
            deepen_target = natural_deepen_target(content)
        previous_deepen = None
        if isinstance(deepen_target, tuple) and deepen_target[0] == 'continue_deepen':
            if self.guard.check(raw_message).decision != 'allow':
                from cpu_llm.deepen import clarification
                return clarification(self, raw_message, 'Request blocked.', status='blocked')
            if enabled:
                from cpu_llm.deepen import clarification
                return clarification(self, raw_message, 'Strict evidence mode disables Deepen.', status='unsupported')
            previous_deepen = recall_deepen(self, hypothesis_key)
            deepen_target = previous_deepen['hypothesis'] if previous_deepen else None
            if previous_deepen and (previous_deepen.get('next_action') or {}).get('kind') == 'novelty':
                # Only the local corpus check is enabled implicitly; no new egress opt-in.
                deepen_target = dict(deepen_target) if isinstance(deepen_target, dict) and 'hypothesis' in deepen_target else {
                    'hypothesis': deepen_target}
                deepen_target['novelty'] = True
        if isinstance(deepen_target, tuple):
            # "Deepen idea 3" after a Frontier answer in the same session.
            from cpu_llm.deepen import clarification
            if self.guard.check(raw_message).decision != 'allow':
                return clarification(self, raw_message, 'Request blocked.', status='blocked')
            if enabled:
                return clarification(self, raw_message, 'Strict evidence mode disables Deepen.', status='unsupported')
            deepen_target, reason = recall_frontier(self, hypothesis_key, deepen_target[1])
            if deepen_target is None:
                return finish_deepen_response(clarification(self, raw_message, reason))
        if deepen_target is not None:
            if compute not in (None, False) or derive not in (None, False):
                raise ValueError('Submit Deepen and other specialist requests separately.')
            if frontier not in (None, False) or any((invent, nammade, imagine, math, finance)) or cycle_search is not None \
                    or inference is not None or any(value is not None for value in (
                        payment, authority, objective, hypothesis, causal_graph)):
                raise ValueError('Submit Deepen and other specialist requests separately.')
            from cpu_llm.response_policy import classify_response_request
            result = execute_deepen(self, raw_message, deepen_target, caller=caller, as_of=as_of, strict=enabled)
            remember_deepen(self, hypothesis_key, deepen_target, result, previous_deepen)
            result['response_plan'] = classify_response_request(content)
            return finish_deepen_response(result)
        # A different request supersedes Deepen's follow-up focus in this session.
        if hypothesis_key is not None and not enabled:
            forget_deepen(self, hypothesis_key)
        from cpu_llm.derive_node import execute_derive, derive_seed, validate_derive_option
        derive_options = validate_derive_option(derive)
        derive_target = None
        if derive_options is not None or (derive is None and compute in (None, False)
                                          and frontier in (None, False) and not math):
            derive_target = derive_seed(content, forced=derive_options is not None)
        if derive_target is not None:
            if frontier not in (None, False) or compute not in (None, False) \
                    or any((invent, nammade, imagine, math, finance)) or cycle_search is not None \
                    or inference is not None or any(value is not None for value in (
                        payment, authority, objective, hypothesis, causal_graph)):
                raise ValueError('Submit Derive and other specialist requests separately.')
            from cpu_llm.output_rendering import render_response
            return render_response(execute_derive(self, raw_message, derive_target[0], options=derive_options,
                                                  strict=enabled))
        from cpu_llm.math_node import execute_math, math_seed, validate_compute_option
        compute_options = validate_compute_option(compute)
        math_target = None
        if compute_options is not None or (compute is None and derive in (None, False)
                                           and frontier in (None, False) and not math):
            math_target = math_seed(content, forced=compute_options is not None)
        if math_target is not None:
            if frontier not in (None, False) or derive not in (None, False) \
                    or any((invent, nammade, imagine, math, finance)) or cycle_search is not None \
                    or inference is not None or any(value is not None for value in (
                        payment, authority, objective, hypothesis, causal_graph)):
                raise ValueError('Submit Math and other specialist requests separately.')
            from cpu_llm.output_rendering import render_response
            return render_response(execute_math(self, raw_message, math_target[0], options=compute_options,
                                                strict=enabled))
        from cpu_llm.frontier import execute_frontier, finish_frontier_response, frontier_seed, validate_frontier_option
        frontier_options = validate_frontier_option(frontier)
        frontier_topic = frontier_seed(content, forced=frontier_options is not None)
        if frontier_topic is None and frontier is None:
            frontier_topic = natural_frontier_topic(content)
        if frontier_topic is not None:
            if frontier_options is not None and frontier_options['topic']:
                frontier_topic = frontier_options['topic']
            if derive not in (None, False) or any((invent, nammade, imagine, math, finance)) or cycle_search is not None \
                    or inference is not None or any(
                    value is not None for value in (payment, authority, objective, hypothesis, causal_graph)):
                raise ValueError('Submit Frontier and other specialist requests separately.')
            from cpu_llm.output_rendering import extract_layout
            from cpu_llm.response_policy import classify_response_request
            topic = extract_layout(frontier_topic)['content_query'].strip().rstrip('.!?').strip()
            result = execute_frontier(self, raw_message, topic, options=frontier_options, caller=caller,
                                      as_of=as_of, strict=enabled)
            result['response_plan'] = classify_response_request(content)
            remember_frontier(self, hypothesis_key, result)
            return finish_frontier_response(result)
        # Only explicit requests may fetch a full inference snapshot. Ordinary
        # questions can receive a receipt from their already retrieved evidence.
        if inference_request is not None and explicit_inference:
            if any((invent, nammade, imagine, math, finance)) or cycle_search is not None or any(
                    value is not None for value in (payment, authority, objective, hypothesis, causal_graph)):
                raise ValueError('Submit standalone inference and other specialist requests separately; research integrates deduction automatically.')
            return execute_inference(self, raw_message, inference_request, caller=caller,
                                     as_of=as_of, strict=enabled)
        inventory = re.fullmatch(
            r'(?:how many chunks(?: (?:do we have|are there))?|(?:please )?(?:count|list) chunks)'
            r'(?:\s+(?:in|for|from|related to)\s+(.+?))?[.?!]?', content.strip(), re.I)
        if inventory:
            if self.guard.check(raw_message).decision != 'allow':
                return dict(status='blocked', answer_status='blocked', reply=dict(text='Request blocked.'))
            source = inventory[1]
            if source and source.casefold().rstrip('.') in {'the knowledge base', 'my knowledge base', 'the kb'}:
                source = None
            receipt = self.chunk_inventory(source, caller=caller)
            count = receipt['chunk_count']
            scope = f' for {receipt["source_prefix"]}' if receipt['source_prefix'] else ' in your accessible knowledge base'
            text = f'{count} active {"chunk" if count == 1 else "chunks"}{scope}.'
            if content.strip().casefold().startswith(('list ', 'please list ')) and receipt['chunk_ids']:
                text += '\n' + '\n'.join(receipt['chunk_ids'])
                if receipt['next_offset'] is not None:
                    text += '\nMore chunks are available through the inventory API.'
            return dict(status='answered', answer_status='answered', reply=dict(text=text), chunk_inventory=receipt,
                        routing=dict(post_stages=['chunk_inventory']))
        chunk_delete = re.fullmatch(r'(?:please\s+)?delete\s+chunk\s+([a-z0-9-]+)[.!?]?',
                                    content.strip(), re.I)
        if chunk_delete:
            if self.guard.check(raw_message).decision != 'allow':
                return dict(status='blocked', answer_status='blocked', reply=dict(text='Request blocked.'))
            receipt = self.delete_chunk(chunk_delete[1].lower(), caller=caller)
            text = (f'Review chunk {receipt["document_id"]} before confirming through the chunk deletion API.\n\n'
                    f'{receipt["preview"]}'
                    if receipt['status'] == 'confirmation_required' else 'Chunk not found.')
            return dict(status=receipt['status'], answer_status=receipt['status'],
                        reply=dict(text=text), chunk_delete=receipt, routing=dict(post_stages=['chunk_delete']))
        from cpu_llm.stylistic.profiles import extract_style_request
        tone_control = extract_style_request(content)
        if tone_control['tone'] is not None:
            content = tone_control['query']
            message = content
            if style is None:
                style = tone_control['tone']
        from cpu_llm.invention import (
            continue_invention, execute_invention, finish_invention_response,
            invention_session, remember_invention,
        )
        from cpu_llm.output_rendering import extract_layout
        from cpu_llm.request_planner import _BOUNDARY, _mask
        if type(invent) is not bool:
            raise ValueError('invent must be a boolean')
        if type(nammade) is not bool:
            raise ValueError('nammade must be a boolean')
        if nammade_kappa is not None:
            from cpu_llm.nammade.channel import require_kappa
            require_kappa(nammade_kappa)
        invention_query = extract_layout(content)['content_query']
        from cpu_llm.cross_domain import execute_cross_domain
        from cpu_llm.nammade import execute_nammade
        from cpu_llm.nammade.execute import attach_research_scan

        from cpu_llm.classifier import specialist_plan
        specialist_classification = specialist_plan(invention_query, invent=invent, nammade=nammade)
        cross_seed = specialist_classification['seeds']['crossdomin']
        seed = specialist_classification['seeds']['invention']
        nammade_query = specialist_classification['seeds']['nammade']
        stiffness = 1.0 if nammade_kappa is None else nammade_kappa
        key = invention_session(self, caller, session_id, as_of)
        specialist = cycle_search is not None or any(value is not None for value in (
            payment, authority, objective, hypothesis, causal_graph,
        ))
        with self._session_turn(key):
            if nammade_query is not None:
                if specialist or invent or cross_seed is not None:
                    raise ValueError('Submit Nammade and other specialist requests separately.')
                continue_invention(self, key, raw_message, '', strict=enabled)
                result = execute_nammade(
                    self, raw_message, nammade_query, caller=caller, as_of=as_of, strict=enabled,
                    kappa=stiffness,
                )
                from cpu_llm.response_policy import classify_response_request
                result['response_plan'] = classify_response_request(content)
                return finish_invention_response(result)
            if cross_seed is not None:
                if specialist or invent:
                    raise ValueError('Submit CrossDomain and other specialist requests separately.')
                continue_invention(self, key, raw_message, '', strict=enabled)
                constraint_only = invention_query.partition(':')[0].strip().casefold() == 'constraint check'
                result = execute_cross_domain(self, raw_message, cross_seed, caller=caller, as_of=as_of,
                                              strict=enabled, constraint_only=constraint_only)
                from cpu_llm.response_policy import classify_response_request
                result['response_plan'] = classify_response_request(content)
                return finish_invention_response(result)
            result = continue_invention(self, key, raw_message,
                                        invention_query if seed is None and not specialist else '',
                                        strict=enabled)
            if seed is not None and (invent or enabled or not _BOUNDARY.search(_mask(invention_query))):
                if specialist:
                    raise ValueError('Submit invention and other specialist requests separately.')
                result = execute_invention(self, raw_message, seed, caller=caller, as_of=as_of, strict=enabled,
                                           nammade_kappa=stiffness)
                remember_invention(self, key, result)
            if result is not None:
                from cpu_llm.response_policy import classify_response_request
                result['response_plan'] = classify_response_request(content)
                return finish_invention_response(result)
            research_query = specialist_classification['seeds']['research']
            if (research_query and not enabled and not specialist and not any((math, finance, imagine))
                    and not _BOUNDARY.search(_mask(invention_query))):
                result = execute_invention(self, raw_message, research_query, caller=caller,
                                           as_of=as_of, nammade_kappa=stiffness, research_scan_fallback=True)
                remember_invention(self, key, result)
                from cpu_llm.response_policy import classify_response_request
                result['response_plan'] = classify_response_request(content)
                return finish_invention_response(result)
        from cpu_llm.cycle_composition import parse_cycle_prompt
        loop_control=parse_cycle_prompt(content,seed_override=cycle_search.get('seed') if isinstance(cycle_search,dict) else None)
        if loop_control is not None:
            if cycle_search is None:
                cycle_search=loop_control['options']
            content=message=loop_control['query']
        if cycle_search is not None:
            from cpu_llm.document_workflow import plan_document
            if plan_document(content) is None:
                from cpu_llm.cycle_exploration import execute_cycle_request
                return execute_cycle_request(self, raw_message, cycle_search, caller=caller,
                                             as_of=as_of, strict=enabled)
        if small_talk is not None and type(small_talk) is not bool:
            raise ValueError('small_talk must be a boolean or None')
        prefix = None
        if getattr(self, 'small_talk', True) and small_talk is not False:
            from cpu_llm.conversation import reply as converse, split_greeting
            social = converse(self, raw_message, content, caller=caller, strict=enabled, style=style)
            if social is not None:
                return social
            prefix = split_greeting(content)
            if prefix is not None:
                _caller_for(self, caller)
                if self.guard.check(raw_message).decision == 'allow':
                    control_offset = len(raw_message) - len(content)
                    prefix['start'] += control_offset
                    prefix['end'] += control_offset
                    message = prefix['engine_query']
                else:
                    prefix = None
        from cpu_llm.document_workflow import plan_document, plan_long_overview, execute_document
        document_message = content if prefix is None else message
        document_plan = plan_document(document_message)
        if document_plan is None and not enabled:
            document_plan = plan_long_overview(document_message)
        if document_plan is not None and not enabled and cycle_search is None:
            if _BOUNDARY.search(_mask(document_message)):
                document_plan = None  # Let the request planner route the individual tasks.
        if document_plan is not None:
            if not enabled and realization not in {'deterministic', 'evidence_neural', 'model01'}:
                raise ValueError('realization must be deterministic, evidence_neural, or model01')
            if not enabled and (payment is not None or authority is not None or objective is not None or hypothesis is not None or causal_graph is not None):
                raise ValueError('Submit specialist proposals as a separate request, not a document request.')
            if not enabled and style is not None:
                from cpu_llm.stylistic.contracts import validate_profile
                validate_profile(style)
            document_snapshot = []
            result = execute_document(self, raw_message, document_plan, caller=caller, as_of=as_of,
                                      strict=enabled, style=style, cycle_options=cycle_search,
                                      snapshot_sink=document_snapshot)
            from cpu_llm.response_policy import classify_response_request
            result['response_plan'] = classify_response_request(content if prefix is None else message)
            result['response_plan']['document'] = document_plan
            if not enabled and result.get('research_plan'):
                # The diagnostic scan reads the document's own snapshot: one read, one point in time.
                from cpu_llm.nammade.execute import reusable_snapshot
                attach_research_scan(self, result, raw_message, document_plan.get('topic'),
                                     caller=caller, as_of=as_of, kappa=stiffness,
                                     snapshot=reusable_snapshot(document_snapshot, caller=_caller_for(self, caller)))
            if result.get('document'):
                result['document']['retrieval'] = dict(strategy='bounded_authorized_time_valid_snapshot',
                    deep_search_requested=deep or document_plan.get('deep_requested',False), graph_expansion=False,
                    note='All scoped chunks are scanned up to the declared cap; topical quotes are selected without top-k or relation inference.')
            if tone_control['tone'] is not None:
                result['tone_request'] = dict(tone_control, effective_tone=style if isinstance(style,str) else getattr(style,'tone',None), disabled_by_strict=enabled)
            return result
        if enabled:
            result = answer(self, message, caller=caller, as_of=as_of)
            if prefix is not None:
                result.update(original_message=raw_message, conversation_prefix=prefix)
            return result
        if style is not None:
            from cpu_llm.stylistic.contracts import validate_profile
            validate_profile(style)
        if realization not in {"deterministic", "evidence_neural", "model01"}:
            raise ValueError("realization must be deterministic, evidence_neural, or model01")
        if (payment is None) != (authority is None):
            raise ValueError("a payment turn needs both a proposal and an authority snapshot")
        options = dict(
            discover=discover, imagine=imagine, deep=deep, math=math, finance=finance,
            payment=payment, authority=authority, objective=objective, hypothesis=hypothesis,
            causal_graph=causal_graph, realization=realization, account=account, grade=grade,
            child_safety=child_safety, session_id=session_id, caller=caller, as_of=as_of)
        from time import perf_counter

        started = perf_counter()
        # Only the public normal route may opt into context transport.
        # Internal retries and specialist/stateful/recovery requests retain their paths.
        context_handoff_allowed = (os.getenv("CPU_LLM_CONTEXT_HANDOFF") == "1"
                                   and recovery is None and not specialist and prefix is None
                                   and session_id is None and cycle_search is None
                                   and not getattr(getattr(self, 'external_llm_fallback', None), 'enabled', False))
        if context_handoff_allowed:
            result = dispatch_request(self, message, propositions, options, allow_context_handoff=True)
        else:
            result = dispatch_request(self, message, propositions, options)
        if recovery is not None and not specialist and session_id is None and not any(
                value is not None for value in (propositions, payment, authority, objective, hypothesis, causal_graph)):
            if recovery["staged"]:
                from cpu_llm.staged_policy_recovery import run_staged_recovery

                result = run_staged_recovery(self, dispatch_request, message, options, result, recovery,
                                             initial_ms=round((perf_counter() - started) * 1000, 2))
            elif recovery["recursive"]:
                from cpu_llm.recursive_retrieval import run_recursive_retrieval

                result = run_recursive_retrieval(self, dispatch_request, message, options, result, recovery)
            else:
                from cpu_llm.evidence_recovery import recover_retrieval

                result = recover_retrieval(self, dispatch_request, message, propositions, options, result, recovery)
        elif recovery is None and not specialist and getattr(self, "query_rewriter", None) is not None:
            from cpu_llm.query_rewrite import retry_retrieval

            if self.guard.check(raw_message).decision == "allow":
                result = retry_retrieval(self, dispatch_request, message, propositions, options, result)
        from cpu_llm.inference import augment_retrieved_inference
        inference_context = _caller_for(self, caller)
        result = augment_retrieved_inference(result, content, as_of=as_of,
            scope=None if inference_context is None else inference_context.allowed_sources)
        if prefix is not None:
            result.update(original_message=raw_message, conversation_prefix=prefix)
        if style is not None:
            from cpu_llm.stylistic import apply_style
            result = apply_style(result, style)
        if tone_control['tone'] is not None:
            result['tone_request'] = dict(tone_control, effective_tone=style if isinstance(style,str) else getattr(style,'tone',None))
            result['original_message'] = raw_message
        remember_invention(self, key, result)
        fallback = getattr(self, 'external_llm_fallback', None)
        if (recovery is None and fallback is not None and fallback.enabled and not specialist and session_id is None
                and not any((discover, imagine, deep, math, finance))
                and self.guard.check(raw_message).decision == 'allow'):
            result = fallback.apply(raw_message, result)
        result = finish_invention_response(result)
        # Optional post-engine specialist: original response, verification and
        # any authorized fallback have completed. Never replace their answer.
        if (os.getenv('CPU_LLM_SEMANTIC_NODE') == '1' and recovery is None
                and not specialist and propositions is None and session_id is None
                and prefix is None and not any((discover, imagine, deep, math, finance))
                and not (fallback is not None and fallback.enabled)):
            from cpu_llm.semantic_understanding_node import attach_semantic_understanding
            result = attach_semantic_understanding(self, raw_message, content, result,
                                                   context=inference_context, options=options)
        return result

    def _ask_single(
        self,
        message: str,
        propositions: list[EIRProposition] | None = None,
        *,
        discover: bool = False,
        imagine: bool = False,
        deep: bool = False,
        math: bool = False,
        finance: bool = False,
        payment: Any | None = None,
        authority: Any | None = None,
        objective: Any | None = None,
        hypothesis: Any | None = None,
        causal_graph: Any | None = None,
        realization: str = "deterministic",
        account: bool = False,
        grade: Any = None,
        child_safety: bool | None = None,
        session_id: str | None = None,
        caller: Any | None = None,
        as_of: int | None = None,
        _response_budget: int | None = None,
        _retrieval_hint: Any = None,
        _retained_hits: list | None = None,
    ) -> dict[str, Any]:
        if realization not in {"deterministic", "evidence_neural", "model01"}:
            raise ValueError("realization must be deterministic, evidence_neural, or model01")
        if (payment is None) != (authority is None):
            raise ValueError("a payment turn needs both a proposal and an authority snapshot")
        del child_safety, grade
        self._deep_tensors = {}
        context = _caller_for(self, caller)
        refused = empty_scope_result(self.tenant_id, message, context)
        if refused is not None:
            return refused
        # Guard the raw prompt before any conversation or source-derived early
        # return. The graph also guards the resolved prompt before retrieval.
        checker = getattr(self, 'guard', None) or create_checker_rules_only()
        decision = checker.check(message)
        if decision.decision != 'allow':
            text = 'The prompt was blocked by PrismGuard.'
            response = dict(message=message, original_message=message, tenant_id=self.tenant_id,
                            guard_decision=decision.decision, guard_category=decision.matched_category,
                            status='blocked', answer_status='blocked', answer=text,
                            needs_clarification=False, answer_evidence=[], supporting_evidence=[])
            response['reply'] = dict(compose_reply(response), answer_status='blocked')
            from cpu_llm.evidence_judge import _blank
            response['judgment'] = _blank(outcome='blocked', reasons=['guard_hold'], verification='held')
            response['audit_passed'] = False
            if context is not None:
                response.update(caller_id=context.caller_id, request_id=context.request_id)
            return response
        from cpu_llm.clarification import scoped_session, clarification_result, supported_ranking
        raw_message = message
        from cpu_llm.response_policy import classify_response_request
        response_plan = classify_response_request(message)
        from cpu_llm.prompt_ingestion import PromptInterpreter
        interpreter = getattr(self, 'prompt_interpreter', None) or PromptInterpreter()
        ingestion = interpreter.interpret(response_plan['content_query'])
        response_plan['content_query'] = ingestion['query']
        if _response_budget is not None:
            response_plan['sentence_budget'] = min(response_plan['sentence_budget'], _response_budget)
            response_plan['item_budget'] = min(response_plan['item_budget'], _response_budget)
            response_plan['combined_task_budget'] = _response_budget
        message = response_plan['content_query']
        session_key = scoped_session(self.tenant_id, None if context is None else context.caller_id,
                                     None if context is None else context.allowed_sources, session_id, as_of)
        with self._session_turn(session_key):
            from cpu_llm.references import ReferenceSessions
            if not hasattr(self, 'references'):
                self.references = ReferenceSessions(clock=self.clarifications.clock)
            self.share_session_clock()
            # Cancellation must clear both stores even when the ranking loop
            # returns before the reference stage is reached.
            if message.strip().casefold() in {'cancel', 'start over'}:
                self.references.prepare(message, key=session_key)
            plan = self.clarifications.prepare(message, key=session_key)
            abandoned = bool(plan.get('clarification_abandoned'))
            if plan['status'] != 'ready':
                response = clarification_result(plan, message, self.tenant_id)
                response['response_plan'] = response_plan
                response['prompt_ingestion'] = ingestion
                if context is not None:
                    response.update(caller_id=context.caller_id, request_id=context.request_id)
                return response
            message = plan['query']
            chosen = ''
            if plan.get('sense'):
                chosen = ' '.join(str(word) for word in plan['sense'].get('words') or []).strip()
                if isinstance(plan.get('question'), str) and plan['question'].strip():
                    message = plan['question']
            from cpu_llm.finance.triggers import owns_structured_request
            specialist_owned = owns_structured_request(message, forced=finance)
            from cpu_llm.numeric_comparison import compare_prompt
            numeric_owned = compare_prompt(message) is not None
            reference = (dict(status='ready', query=message, bindings=[]) if specialist_owned or numeric_owned else
                         self.references.prepare(message, key=session_key, continuation=plan))
            if reference['status'] in {'needs_clarification', 'insufficient_information', 'cancelled'}:
                response = clarification_result(reference, raw_message, self.tenant_id)
                response['response_plan'] = response_plan
                response['prompt_ingestion'] = ingestion
                if context is not None:
                    response.update(caller_id=context.caller_id, request_id=context.request_id)
                return response
            if reference.get('continuation'):
                plan = dict(reference['continuation'])
            message = reference['query']
            if plan.get('criteria'):
                plan['query'] = message
                # Ranking evidence must bind to the same resolved entity as
                # retrieval, including after a pending reference is confirmed.
                question = plan['question']
                for binding in sorted(reference['bindings'], key=lambda item: item['start'], reverse=True):
                    if binding['end'] <= len(question):
                        question = question[:binding['start']] + binding['replacement'] + question[binding['end']:]
                plan['question'] = question
            from cpu_llm.typos import correct_message

            overview_prefix = re.match(r'^(?:tell me about|describe)\s+', message, re.I) if response_plan['mode'] == 'overview' else None
            if specialist_owned or numeric_owned:
                # A structured specialist owns these exact fields; corpus spelling
                # suggestions must never rewrite an invoice or numeric payload.
                typos = []
            elif overview_prefix:
                # These are request/control words, not misspelled corpus words.
                # In a bell corpus, correcting "Tell" to "Bell" narrows an
                # overview to one fact before the summary producer sees it.
                topic, typos = correct_message(message[overview_prefix.end():], self.word_tags, tenant_id=self.tenant_id)
                message = overview_prefix[0] + topic
            else:
                message, typos = correct_message(message, self.word_tags, tenant_id=self.tenant_id)
            if plan.get('criteria'):
                plan['query'] = message
                for change in typos:
                    plan['question'] = re.sub(rf"\b{re.escape(change['from'])}\b",
                                              lambda match: change['to'], plan['question'])
            from cpu_llm.semantic import request_contract
            effective = request_contract(message)
            ingestion['engine_query'] = message
            ingestion['effective_request'] = effective.as_dict() if effective else None
            z_query = np.asarray(self.index.encode_query(message), dtype=np.float32).reshape(TENSOR_DIM)
            creative_reasons = creative_writing_trigger(message, forced=imagine)
            deep_reasons = deep_search_trigger(message, forced=deep)
            sides = comparison_sides(message)
            summary_reasons = summary_trigger(message)
            explain_reasons = explain_trigger(message)
            list_reasons = list_trigger(message)
            if response_plan['mode'] == 'overview':
                if response_plan['format'] in {'bullets', 'numbered'}:
                    list_reasons = ['the response plan requests a source-backed overview in bullets']
                    summary_reasons = []
                else:
                    summary_reasons = ['the response plan requests a source-backed overview']
                    list_reasons = []
                explain_reasons = []
            source_reasons = source_trigger(message)
            from cpu_llm.memory.frames import frame_trigger

            math_reasons = math_trigger(message, forced=math)
            finance_reasons = finance_trigger(message, forced=finance)
            frame_reasons = frame_trigger(message)
            draft_order = parse_order(message)
            if draft_order is None and not creative_reasons:
                draft_order = self.format_sense.classify(message)
            if draft_order is None:
                draft_reasons = []
            else:
                draft_reasons = draft_trigger(message) or [semantic_reason(draft_order)]
            self._turn = {
                "propositions": list(propositions or []),
                "payment": payment,
                "authority": authority,
                "objective": objective,
                "hypothesis": hypothesis,
                "causal_graph": causal_graph,
                "z_query": z_query,
                "response_plan": response_plan,
                "allowed_sources": None if context is None else context.allowed_sources,
                "as_of": as_of,
                "retrieval_hint": _retrieval_hint,
                "retained_hits": _retained_hits,
            }
            if effective is None and _open_sense_question(chosen, as_of=as_of, allowed=checker.check(message).decision == 'allow'):
                sense_outcome = _sense_clarification(self, message, session_key)
                if sense_outcome is not None:
                    response = clarification_result(sense_outcome, raw_message, self.tenant_id)
                    if sense_outcome.get("judgment"):
                        response["judgment"] = sense_outcome["judgment"]
                    response["answer"] = None
                    response["audit_passed"] = False
                    response["answer_evidence"] = []
                    response['response_plan'] = response_plan
                    response['prompt_ingestion'] = ingestion
                    if context is not None:
                        response.update(caller_id=context.caller_id, request_id=context.request_id)
                    if abandoned:
                        response["clarification_abandoned"] = True
                    return response
            from cpu_llm.answerability import chosen_class

            with chosen_class(chosen or None):
                result = self.graph.invoke(
                {
                    "message": message,
                    "response_plan": response_plan,
                    "tenant_id": self.tenant_id,
                    "caller_id": None if context is None else context.caller_id,
                    "request_id": None if context is None else context.request_id,
                    "allowed_sources": None if context is None else sorted(context.allowed_sources),
                    "discover": discover,
                    "creative": bool(creative_reasons),
                    "creative_reasons": creative_reasons,
                    "deep": bool(deep_reasons),
                    "deep_reasons": deep_reasons,
                    "compare": bool(sides),
                    "comparison_sides": sides,
                    "summarize": bool(summary_reasons),
                    "summary_reasons": summary_reasons,
                    "explain": bool(explain_reasons),
                    "explain_reasons": explain_reasons,
                    "list": bool(list_reasons),
                    "list_reasons": list_reasons,
                    "sources": bool(source_reasons),
                    "source_reasons": source_reasons,
                    "math": bool(math_reasons),
                    "math_reasons": math_reasons,
                    "finance": bool(finance_reasons),
                    "finance_reasons": finance_reasons,
                    "frame": bool(frame_reasons),
                    "frame_reasons": frame_reasons,
                    "draft": bool(draft_reasons),
                    "draft_reasons": draft_reasons,
                    "draft_order": None
                    if draft_order is None
                    else {"format": draft_order.format_id, "topic": draft_order.topic},
                }
                )
            from cpu_llm.flag_contract import routing_snapshot
            result['routing'] = routing_snapshot(self._turn or {})
            self._previous_ids = [
                str(item["chunk_id"]) for item in result.get("related") or [] if item.get("chunk_id")
            ]
            if realization == "evidence_neural" or account:
                from cpu_llm.realizer.ranker import apply_realization

                with chosen_class(chosen or None):
                    extra = apply_realization(
                        result,
                        realization=realization,
                        account=account,
                        memory=self.memory,
                        causal_edges=list(getattr(causal_graph, "edges", None) or []),
                    )
                result = {**result, **extra}
            result["child_safety"] = {"action": "off", "reasons": ["child safety is not applied"]}
            result["typos"] = typos
            result["tenant_id"] = self.tenant_id
            result['reference_resolution'] = reference
            result['response_plan'] = response_plan
            result['prompt_ingestion'] = ingestion
            if reference['bindings'] or typos or message != raw_message:
                result['original_message'] = raw_message
                result['resolved_query'] = message
            if context is not None:
                result["caller_id"] = context.caller_id
                result["request_id"] = context.request_id
            if (plan.get('criteria') and result.get('guard_decision') in (None, 'allow')
                    and not result.get('delivery_blocked') and not result.get('shine_enforced')
                    and result.get('shine_ok') is not False and result.get('grammar_ok') is not False
                    and not result.get('__partial__') and not result.get('__node_error__')):
                rows = list(result.get('passages') or [])
                if plan.get('user_source'):
                    rows.append(dict(document_id='user-provided', chunk_text=plan['user_source']))
                evidence = supported_ranking(plan, rows)
                # A new quote/clarification is not the answer audited by the
                # earlier pipeline; do not carry that verdict onto replacement text.
                result['audit_passed'] = False
                if evidence:
                    text = '\n'.join(f'From {item["document_id"]}:\n{item["span"]}' for item in evidence)
                    result['answer'] = None
                    result['reply'] = dict(text=text, answer_status='evidence_quote', answer_evidence=evidence,
                                           verification_scope='source_attribution')
                    result['status'] = 'evidence_quote'
                    result['needs_clarification'] = False
                else:
                    outcome = self.clarifications.need_evidence(plan, key=session_key)
                    result['answer'] = None
                    result['reply'] = dict(text=outcome['text'], answer_status=outcome['status'])
                    result['status'] = outcome['status']
                    result['needs_clarification'] = outcome['status'] == 'needs_clarification'
                    result['clarification'] = outcome
                # Keep the public fields consistent with the replacement reply;
                # earlier answer evidence must not describe a clarification.
                result['answer_status'] = result['reply']['answer_status']
                result['answer_evidence'] = list(result['reply'].get('answer_evidence') or [])
                result['supporting_evidence'] = []
                result['verification_scope'] = result['reply'].get('verification_scope')
                result['original_message'] = raw_message
                result['resolved_query'] = plan['query']
                result['user_criteria'] = plan['criteria']
            if abandoned:
                result['clarification_abandoned'] = True
            if not chosen:
                asked = _class_clarification(self, message, result, session_key)
                if asked is not None:
                    response = clarification_result(asked, raw_message, self.tenant_id)
                    if asked.get('judgment'):
                        response['judgment'] = asked['judgment']
                    response['answer'] = None
                    response['audit_passed'] = False
                    response['answer_evidence'] = []
                    response['response_plan'] = response_plan
                    response['prompt_ingestion'] = ingestion
                    response['routing'] = result.get('routing', {})
                    if context is not None:
                        response.update(caller_id=context.caller_id, request_id=context.request_id)
                    if abandoned:
                        response['clarification_abandoned'] = True
                    return response
            from cpu_llm.evidence_judge import finalize_turn
            with chosen_class(chosen or None):
                result = finalize_turn(result, getattr(self, 'shine', None))
            judgment = result.get('judgment') or {}
            proof = judgment.get('evidence') or []
            if (ingestion.get('quote_requested') and judgment.get('outcome') in {'answered', 'evidence_quote'}
                    and result.get('answer_status') in {'answered', 'evidence_quote'}
                    and len(proof) == 1):
                from cpu_llm.evidence_judge import _publish

                item = proof[0]
                result = _publish(
                    result, text=f'From {item["document_id"]}:\n{item["span"]}',
                    status='evidence_quote', evidence=proof, supporting=[],
                    scope='source_attribution', answer=item['span'],
                )
                result['status'] = 'evidence_quote'
                judgment['outcome'] = 'evidence_quote'
            result.setdefault('routing', {}).setdefault('post_stages', []).append('finalize_turn')
            # Use literal attribution for a recognized unresolved comparison.
            from cpu_llm.source_comparison import comparison_request, select_comparison
            request = comparison_request(message)
            if (request and result.get("answer_status") in {"unsupported", "insufficient_evidence"}
                    and result.get("guard_decision") == "allow" and not result.get("delivery_blocked")
                    and not result.get("shine_enforced")
                    and not result.get("__partial__") and not result.get("__node_error__")):
                from cpu_llm.evidence_judge import _blank, _publish

                try:
                    rows, _ = self.index.strict_source_rows(
                        None if context is None else context.allowed_sources, as_of=as_of)
                except ValueError:
                    rows = []
                evidence = select_comparison(request, rows)
                if evidence:
                    result = _publish(
                        result, text=f'From {evidence["document_id"]}:\n{evidence["span"]}',
                        status="evidence_quote", evidence=[evidence], supporting=[],
                        scope="source_attribution", answer=evidence["span"],
                    )
                    result["judgment"] = _blank(
                        outcome="evidence_quote", evidence=[evidence], verification="literal_comparison")
                    result["status"] = "evidence_quote"
                    result["shine_final"] = {"role": "final_deliverable", "applied": False,
                                             "reason": "literal_source_attribution"}
                    result["routing"]["post_stages"].append("source_comparison")
            from cpu_llm.response_repair import inspect_gap
            gap = inspect_gap(message, result, confirmed=bool(plan.get('repair_confirmed')))
            if gap is not None:
                result['post_retrieval'] = gap
                if gap['ask']:
                    outcome = self.clarifications.need_interpretation(message, gap['options'], key=session_key)
                    response = clarification_result(outcome, raw_message, self.tenant_id)
                    response.update(post_retrieval=gap, response_plan=response_plan,
                                    prompt_ingestion=ingestion,
                                    routing=result.get('routing', {}),
                                    answer_status='needs_clarification', audit_passed=False,
                                    answer_evidence=[], supporting_evidence=[])
                    if result.get('attribute_search'):
                        response['attribute_search'] = result['attribute_search']
                    from cpu_llm.evidence_judge import _blank
                    response['judgment'] = _blank(outcome='clarification', reasons=['post_retrieval_interpretation'],
                                                  verification='not_a_factual_claim')
                    if context is not None:
                        response.update(caller_id=context.caller_id, request_id=context.request_id)
                    return response
            return result

    def ask_concurrent(self, message: str, *, request_id: str | None = None, caller: Any | None = None, thinker_factory: Any = None, **kwargs: Any) -> dict[str, Any]:
        """Run ``ask`` on one seat lock and that seat's thinker.

        The ordinary ``ask`` stays on the calling thread and the appliance
        thinker. This path opens another local seat only when ``_place`` says
        the machine has the CPUs for another six processes. Otherwise the
        result is ``other_server`` and no second machine is started. A new
        seat builds its own thinker, so it does not take the first seat's
        evaluator-pool lock.
        """
        from cpu_llm.scale import EngineManager

        if self._seats is None:
            self._seats = EngineManager()
            self._seats.thinkers["engine-0"] = self.thinker
            self._seats.on_seat_failed = self._release_seat_thinker
        manager: EngineManager = self._seats
        factory = thinker_factory or self._thinker_factory
        context = caller if caller is None else _caller_for(self, caller)
        scope = [] if context is None else sorted(context.allowed_sources)
        rid = request_id or (None if context is None else context.request_id) or uuid.uuid4().hex

        def work() -> dict[str, Any]:
            seat_id = manager.current_seat()
            self._bound.thinker = manager.thinker_for(seat_id, factory)
            try:
                return self.ask(message, caller=caller, **kwargs)
            finally:
                self._bound.thinker = None

        outcome = manager.dispatch_turn(
            work,
            request_id=rid,
            tenant_id=self.tenant_id,
            caller_scope=scope,
            chunk_ids=[],
        )
        if outcome.get("error"):
            return outcome
        result = dict(outcome["result"])
        ids = _turn_chunk_ids(result)
        manager.publish_turn(
            request_id=rid,
            tenant_id=self.tenant_id,
            caller_scope=scope,
            chunk_ids=ids,
        )
        result["seat"] = outcome["seat"]
        result["request_id"] = rid
        return result

    def _release_seat_thinker(self, seat_id: str) -> None:
        manager = self._seats
        if manager is None or seat_id == "engine-0":
            return
        thinker = manager.thinkers.pop(seat_id, None)
        closer = getattr(thinker, "close", None)
        if closer is not None and thinker is not self.thinker:
            closer()

    def sleep(self, max_pairs: int = 500) -> int:
        """Judge stored word claims, then refresh relation tails on chunk tensors."""
        from cpu_llm.cortex_sleep import CortexSleepConsolidator
        from cpu_llm.relations import load_edges

        return CortexSleepConsolidator(
            self.memory,
            self.cognition,
            vector_db=self.index.db,
            relation_edges=load_edges(self.relations_path),
        ).run_sleep_cycle(max_pairs=max_pairs)

    def close(self) -> None:
        manager = self._seats
        if manager is not None:
            for thinker in list(manager.thinkers.values()):
                if thinker is not self.thinker:
                    closer = getattr(thinker, "close", None)
                    if closer is not None:
                        closer()
            manager.thinkers.clear()
            manager.close()
            self._seats = None
        self.thinker.close()

    def __enter__(self) -> Appliance:
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()


def _taxonomy_indexer(appliance: Appliance):
    from cpu_llm.taxonomy import IngestTaxonomyIndexer

    return IngestTaxonomyIndexer(appliance.resonance)


def _remember_chunk(
    store: SqliteGraphStore,
    document_id: str,
    chunk_text: str,
    tensor: np.ndarray,
    proposition: EIRProposition | None,
    tags: list[Any] | None = None,
    relation_hands: dict[int, list[str]] | None = None,
) -> None:
    known = {node.id: node for node in store.all_nodes()}
    op = _assimilation(
        store,
        document_id,
        chunk_text,
        tensor,
        proposition,
        known,
        {},
        tags,
        relation_hands,
    )
    if op is not None:
        store.apply(StateDelta(ops=[op]))


def _assimilation(
    store: SqliteGraphStore,
    document_id: str,
    chunk_text: str,
    tensor: np.ndarray,
    proposition: EIRProposition | None,
    known: dict[str, Node],
    pending: dict[str, str],
    tags: list[Any] | None = None,
    relation_hands: dict[int, list[str]] | None = None,
) -> DeltaOp | None:
    payload = proposition.model_dump(mode="json") if proposition is not None else None
    tag_payload = [tag.model_dump() for tag in tags] if tags else []
    existing_id = pending.get(chunk_text.strip().lower()) or store.find_node_by_label(chunk_text)
    current = known.get(existing_id) if existing_id is not None else None
    attributes: dict[str, Any] = dict(current.attributes) if current is not None else {}
    from cpu_llm.memory.frames import frame_from_chunk

    frame = frame_from_chunk(document_id, chunk_text)
    if payload is not None:
        attributes["proposition"] = payload
    if frame is not None:
        attributes["event_frame"] = frame
    else:
        attributes.pop("event_frame", None)
    if tag_payload:
        attributes["taxonomy_tags"] = tag_payload
    if relation_hands and any(relation_hands.values()):
        attributes["relation_hands"] = {str(hand): words for hand, words in relation_hands.items()}
    if "related_terms" not in attributes:
        attributes["related_terms"] = []
    if existing_id is not None:
        same_proposition = current is not None and current.attributes.get("proposition") == attributes.get("proposition")
        same_tags = current is not None and current.attributes.get("taxonomy_tags") == attributes.get("taxonomy_tags")
        same_hands = current is not None and current.attributes.get("relation_hands") == attributes.get("relation_hands")
        same_frame = current is not None and current.attributes.get("event_frame") == attributes.get("event_frame")
        same_embedding = current is not None and np.array_equal(
            np.asarray(current.embedding, dtype=np.float32), tensor, equal_nan=True)
        if same_proposition and same_tags and same_hands and same_frame and same_embedding:
            return None
        node_id = existing_id
    else:
        node_id = document_id
    return DeltaOp(
        operation=Operation.ASSIMILATE,
        node=Node(
            id=node_id,
            label=chunk_text,
            kind="chunk",
            embedding=[float(value) for value in tensor],
            attributes=attributes,
        ),
        reason="vectorprism chunk",
    )


def _stored_proposition(store: SqliteGraphStore, chunk_text: str, tensor: np.ndarray) -> EIRProposition | None:
    node_id = store.find_node_by_label(chunk_text)
    if node_id is not None:
        node = next((item for item in store.all_nodes() if item.id == node_id), None)
        if node is None or node.label != chunk_text:
            return None
        raw = node.attributes.get("proposition")
        if isinstance(raw, dict):
            return EIRProposition.model_validate(raw)
        return None
    subgraph = store.retrieve([float(value) for value in tensor], k=4)
    for node in subgraph.nodes:
        if node.label != chunk_text:
            continue
        raw = node.attributes.get("proposition")
        if isinstance(raw, dict):
            return EIRProposition.model_validate(raw)
    return None


def graph_identity(tenant_id: str) -> tuple[str, str]:
    """The Chorus graph tenant and id for one appliance."""
    return tenant_id, f"appliance_{tenant_id}"


def empty_scope_result(tenant_id: str, message: str, context: CallerContext | None) -> dict[str, Any] | None:
    """The empty-retrieval reply when this caller may read no source.

    Returned before typo correction and before ``encode_query``. ``None`` means
    the turn may continue.
    """
    if context is None or context.allowed_sources:
        return None
    reply = compose_reply(
        {"message": message, "guard_decision": "allow", "related": [], "tenant_id": tenant_id}
    )
    return {
        "answer": None,
        "reply": reply,
        "related": [],
        "tenant_id": tenant_id,
        "caller_id": context.caller_id,
        "request_id": context.request_id,
        "access_error": "allowed_sources_empty",
        "typos": [],
        "answer_status": "blocked",
        "audit_passed": False,
        "answer_evidence": [],
        "judgment": {
            "schema": "channel-evidence-judgment-v1",
            "entity": None,
            "relation": None,
            "direction": None,
            "channels": [],
            "outcome": "blocked",
            "reasons": ["allowed_sources_empty"],
            "evidence": [],
            "supporting": [],
            "verification": "held",
        },
    }


def _caller_for(appliance: Appliance, caller: Any | None) -> CallerContext | None:
    if caller is None:
        return None
    if not isinstance(caller, CallerContext):
        raise TypeError("caller must be a CallerContext")
    if caller.tenant_id != appliance.tenant_id:
        raise TenantNotFoundError("the caller is not a member of this appliance")
    return caller


def _compile(appliance: Appliance):
    tenant_id, graph_id = graph_identity(appliance.tenant_id)
    graph = Graph(tenant_id=tenant_id, graph_id=graph_id)
    from cpu_llm.flag_contract import enforce_node_request, validate_graph_consumers, FLAG_BINDINGS
    registered = set()
    def register(name, function):
        def checked(state):
            enforce_node_request(name, state)
            turn = getattr(appliance, '_turn', None)
            if isinstance(turn, dict):
                if name == 'guard':
                    turn['routing_flags'] = {b.path: state.get(b.path.removeprefix('state.')) is True
                                             for b in FLAG_BINDINGS if b.stage == 'graph'}
                    turn['routing_flags'].update({'response_plan.flags.' + k: v
                                                  for k, v in (state.get('response_plan') or {}).get('flags', {}).items()})
                turn.setdefault('executed_nodes', []).append(name)
            return function(state)
        graph.add_node(name, dict_node_adapter(checked, hop=name))
        registered.add(name)
    register("guard", _guard(appliance))
    register("retrieve", _retrieve(appliance))
    register("resonate", _resonate(appliance))
    for channel_name in ("dense", "relational", "disentangled", "hyperbolic", "identity", "causal"):
        register(channel_name, _channel(appliance, channel_name))
    register("catalog", _catalog(appliance))
    register("detail", _detail)
    register("spans", _spans(appliance))
    register("think", _think(appliance))
    register("cognize", _cognize(appliance))
    register("grammar", _grammar(appliance))
    register("shine", _shine(appliance))
    register("reply", _reply)
    register("imagine", _imagine(appliance))
    register("gather", _gather(appliance))
    register("deep", _deep(appliance))
    register("compare", _compare(appliance))
    register("brief", _brief(appliance))
    register("math", _math(appliance))
    register("finance", _finance(appliance))
    register("frame", _frame(appliance))
    register("model01", _model01)
    register("discover", _discover(appliance))
    validate_graph_consumers(registered)
    graph.add_edge(START, "guard")
    graph.add_conditional_edges("guard", _after_guard, {"retrieve": "retrieve", "reply": "reply"})
    graph.add_edge("retrieve", "resonate")
    graph.add_edge("resonate", "dense")
    graph.add_edge("dense", "relational")
    graph.add_edge("relational", "disentangled")
    graph.add_edge("disentangled", "hyperbolic")
    graph.add_edge("hyperbolic", "identity")
    graph.add_edge("identity", "causal")
    graph.add_edge("causal", "catalog")
    graph.add_edge("catalog", "detail")
    graph.add_edge("detail", "spans")
    graph.add_edge("spans", "think")
    graph.add_edge("think", "cognize")
    graph.add_edge("cognize", "grammar")
    graph.add_edge("grammar", "shine")
    graph.add_conditional_edges(
        "shine",
        _after_shine,
        {
            "deep": "deep",
            "gather": "gather",
            "compare": "compare",
            "brief": "brief",
            "math": "math",
            "finance": "finance",
            "frame": "frame",
            "model01": "model01",
            "reply": "reply",
        },
    )
    graph.add_conditional_edges(
        "deep",
        _after_deep,
        {
            "gather": "gather",
            "compare": "compare",
            "brief": "brief",
            "math": "math",
            "finance": "finance",
            "frame": "frame",
            "model01": "model01",
            "reply": "reply",
        },
    )
    graph.add_edge("gather", "imagine")
    graph.add_conditional_edges(
        "imagine",
        _after_imagine,
        {
            "compare": "compare",
            "brief": "brief",
            "math": "math",
            "finance": "finance",
            "frame": "frame",
            "model01": "model01",
            "reply": "reply",
        },
    )
    graph.add_conditional_edges(
        "compare",
        _after_compare,
        {"brief": "brief", "math": "math", "finance": "finance", "frame": "frame", "model01": "model01", "reply": "reply"},
    )
    graph.add_conditional_edges(
        "brief",
        _after_brief,
        {"math": "math", "finance": "finance", "frame": "frame", "model01": "model01", "reply": "reply"},
    )
    graph.add_conditional_edges(
        "math", _after_math, {"finance": "finance", "frame": "frame", "model01": "model01", "reply": "reply"}
    )
    graph.add_conditional_edges(
        "finance", _after_finance, {"frame": "frame", "model01": "model01", "reply": "reply"}
    )
    graph.add_edge("frame", "model01")
    graph.add_edge("model01", "reply")
    graph.add_conditional_edges("reply", _after_reply, {"discover": "discover", "end": END})
    graph.add_edge("discover", END)
    return graph.compile()


def _guard(appliance: Appliance):
    def node(state: dict[str, Any]) -> dict[str, Any]:
        result = appliance.guard.check(state.get("message") or "")
        update: dict[str, Any] = {
            "guard_decision": result.decision,
            "guard_category": result.matched_category,
        }
        if result.decision != "allow":
            update["answer"] = "The prompt was blocked by PrismGuard."
        return update

    return node


def _after_guard(state: dict[str, Any]) -> str:
    if state.get("guard_decision") == "allow":
        return "retrieve"
    return "reply"


_CLEARED_STATUSES = frozenset({
    "insufficient_evidence",
    "conflicting",
    "evidence_quote",
    "unsupported",
    "missing",
    "ambiguous",
    "needs_clarification",
})


def _reply(state: dict[str, Any]) -> dict[str, Any]:
    """The composed reply is what the caller is told.

    An abstention or a refusal clears the earlier answer, its evidence, and
    the audit flag. A delivered sentence replaces that earlier answer.
    """
    reply = compose_reply(state)
    update: dict[str, Any] = {"reply": reply}
    status = reply.get("answer_status")
    if not status:
        return update
    update["answer_status"] = status
    update["verification_scope"] = reply.get("verification_scope")
    update["retrieved_candidates"] = list(reply.get("retrieved_candidates") or [])
    if status == "needs_clarification":
        update["needs_clarification"] = True
        update["clarification"] = {"slot": "sense", "text": str(reply.get("text") or reply.get("body") or "")}
    if status in _CLEARED_STATUSES:
        update["answer"] = None
        # A source quote may keep the audit of the sentence it quotes.
        # A refusal or a conflict must not.
        if status != "evidence_quote":
            update["audit_passed"] = False
        update["answer_evidence"] = [] if status != "evidence_quote" else list(reply.get("answer_evidence") or [])
        update["supporting_evidence"] = [] if status != "evidence_quote" else list(reply.get("supporting_evidence") or [])
        return update
    update["answer_evidence"] = list(reply.get("answer_evidence") or [])
    update["supporting_evidence"] = list(reply.get("supporting_evidence") or [])
    spoken = str(reply.get("supported_text") or reply.get("body") or "").strip()
    if status == "answered" and spoken:
        update["answer"] = spoken
    return update


def _after_shine(state: dict[str, Any]) -> str:
    """First optional agent. Later agents still run when the prompt names them."""
    from cpu_llm.flag_contract import next_optional
    return next_optional(state, 'shine')


def _after_deep(state: dict[str, Any]) -> str:
    from cpu_llm.flag_contract import next_optional
    return next_optional(state, 'deep')


def _after_imagine(state: dict[str, Any]) -> str:
    from cpu_llm.flag_contract import next_optional
    return next_optional(state, 'imagine')


def _after_compare(state: dict[str, Any]) -> str:
    from cpu_llm.flag_contract import next_optional
    return next_optional(state, 'compare')


def _after_brief(state: dict[str, Any]) -> str:
    from cpu_llm.flag_contract import next_optional
    return next_optional(state, 'brief')


def _after_math(state: dict[str, Any]) -> str:
    from cpu_llm.flag_contract import next_optional
    return next_optional(state, 'math')


def _after_finance(state: dict[str, Any]) -> str:
    from cpu_llm.flag_contract import next_optional
    return next_optional(state, 'finance')


def _delivery_rejected(state: dict[str, Any]) -> bool:
    """A Shine, audit, or grammar rejection is the final delivery decision."""
    from cpu_llm.flag_contract import delivery_held
    return delivery_held(state)


def _else_math(state: dict[str, Any], destination: str) -> str:
    """Run the math agent before the reply when the prompt asked for a calculation.

    The calculation does not read the retrieved sentence, so a Shine or audit rejection of that
    sentence does not cancel it. A guard block never reaches this point.
    """
    if destination == "reply" and state.get("math") is True and state.get("guard_decision", "allow") == "allow":
        return "math"
    return _else_finance(state, destination)


def _else_finance(state: dict[str, Any], destination: str) -> str:
    """Run the finance checks before the reply when the prompt asked for one.

    The check reads the fields in the question. A Shine or audit rejection of
    the retrieved sentence does not cancel it. A guard block never reaches it.
    """
    if destination == "reply" and state.get("finance") is True and state.get("guard_decision", "allow") == "allow":
        return "finance"
    return _else_frame(state, destination)


def _else_frame(state: dict[str, Any], destination: str) -> str:
    """Answer from a stored event frame, then let Model01 write the sentence."""
    if destination == "reply" and state.get("guard_decision") not in (None, "allow"):
        return "reply"
    if destination == "reply" and state.get("frame") is True and not _delivery_rejected(state):
        return "frame"
    if destination == "reply":
        return "model01"
    return destination


def _model01(state: dict[str, Any]) -> dict[str, Any]:
    """The sentence generator. It runs after the specialists and before the reply.

    A retrieved paragraph that shares no word with the prompt is not a source
    for this sentence. Math and finance still read the question.
    """
    from cpu_llm.model01.generator import generate

    rejected = _delivery_rejected(state)
    message = str(state.get("message") or "")
    related = _passages_for_sentence(message, list(state.get("related") or []))
    chunks = [
        (str(item.get("chunk_id") or ""), str(item.get("chunk_text") or ""))
        for item in related
        if item.get("chunk_id") and item.get("chunk_text")
    ]
    attributes = {
        str(item.get("chunk_id")): item["attributes"]
        for item in state.get("related") or []
        if item.get("chunk_id") and isinstance(item.get("attributes"), dict)
    }
    outcome = generate(
        message,
        chunks,
        attributes=attributes or None,
        math_result=state.get("math_result") if isinstance(state.get("math_result"), dict) else None,
        delivery_rejected=rejected,
    )
    entity = _prompt_entity(message)
    if entity:
        outcome["scoped_entity"] = entity
        outcome["scoped_passages"] = [
            {"chunk_id": str(item.get("chunk_id") or ""), "chunk_text": str(item.get("chunk_text") or "")}
            for item in related
            if item.get("chunk_text")
        ]
    return {"model01": outcome}


_MODEL01_SKIP = frozenset(
    """
    what which who how why when where this that these those with from into
    about there here best worst better worse highest lowest
    tell me please describe explain show give the a an of to and or in on for
    by as is are was were be
    """.split()
)
_ABOUT_ENTITY = re.compile(
    r"^(?:please\s+)?(?:tell\s+me\s+about|describe|explain)\s+(?P<entity>.+?)\s*[.?!]*$",
    re.IGNORECASE,
)


def _passages_for_sentence(question: str, related: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Passages that name the asked entity. The others stay on the turn for the other agents.

    A multi-word name has to appear as that name. ``harbor`` alone does not
    select a sentence about a harbor. A short name such as ``Ada`` is kept.
    """
    entity = _prompt_entity(question)
    if entity:
        return [item for item in related if _entity_in_text(entity, str(item.get("chunk_text") or ""))]
    words = _prompt_terms(question)
    if not words:
        return []
    return [
        item
        for item in related
        if words & _text_tokens(str(item.get("chunk_text") or ""))
    ]


def _prompt_entity(question: str) -> str:
    """The subject a supported question names, including a short proper name.

    Instruction words and a leading determiner are removed. Words inside the
    name, such as ``of`` and ``and``, stay part of the name.
    """
    text = " ".join((question or "").strip().split())
    about = _ABOUT_ENTITY.match(text)
    if about:
        return _named_entity(about.group("entity"))
    from cpu_llm.answerability import parse_query

    plan = parse_query(text)
    if plan is None:
        return ""
    return _named_entity(str(plan.get("subject") or plan.get("entity") or ""))


_LEADING_DETERMINER = re.compile(r"^(?:the|a|an)\s+", re.IGNORECASE)


def _named_entity(text: str) -> str:
    phrase = " ".join((text or "").strip().strip(" ?.!\"'").split())
    return _LEADING_DETERMINER.sub("", phrase).strip()


def _content_phrase(text: str) -> str:
    tokens = [
        token
        for token in re.findall(r"[A-Za-z][A-Za-z'-]*", text or "")
        if token.casefold() not in _MODEL01_SKIP and len(token) >= 2
    ]
    return " ".join(tokens)


def _prompt_terms(question: str) -> set[str]:
    return {token.casefold() for token in _content_phrase(question).split()}


def _text_tokens(text: str) -> set[str]:
    return {token.casefold() for token in re.findall(r"[A-Za-z][A-Za-z'-]*", text)}


def _entity_in_text(entity: str, text: str) -> bool:
    if not entity:
        return False
    return re.search(rf"(?<![A-Za-z]){re.escape(entity)}(?![A-Za-z])", text, re.IGNORECASE) is not None


def _wants_brief(state: dict[str, Any]) -> bool:
    from cpu_llm.flag_contract import node_requested
    return node_requested('brief', state)


def _after_reply(state: dict[str, Any]) -> str:
    if state.get("guard_decision") != "allow":
        return "end"
    if state.get("discover") is True:
        return "discover"
    return "end"


def _channel(appliance: Appliance, name: str):
    def node(state: dict[str, Any]) -> dict[str, Any]:
        turn = appliance._turn if appliance._turn is not None else {}
        # Related rows are stable across the six channel stages. Cache only
        # inside this turn; retrieval changes invalidate the preparation.
        signature = tuple((item.get('chunk_id'), item.get('chunk_text'), item.get('score'))
                          for item in state.get('related') or [])
        cached = turn.get('_channel_inputs')
        if cached is None or cached[0] != signature:
            cached = (signature, _passages(appliance, state), _identity_anchor(appliance))
            turn['_channel_inputs'] = cached
            appliance._turn = turn
        passages = cached[1]
        flags = appliance.index.pipeline.enabled_channels
        anchor_set, anchor = cached[2]
        propositions = {}
        if name == "relational":
            propositions = {
                passage["document_id"]: _stored_proposition(
                    appliance.memory,
                    passage["chunk_text"],
                    np.asarray(passage["tensor"], dtype=np.float32),
                )
                for passage in passages
            }
        query = (appliance._turn or {}).get("z_query")
        reading = read_channel(
            name,
            state.get("message") or "",
            passages,
            query_tensor=None if query is None else np.asarray(query, dtype=np.float64),
            propositions=propositions,
            enabled=bool(flags.get(name)),
            anchor_set=anchor_set,
            anchor=anchor,
        )
        reading["connections"] = [
            {"document_id": passage["document_id"], **edge}
            for passage in passages for edge in passage.get("graph_evidence") or []
            if name in edge.get("channels", [])
        ]
        readings = list(state.get("channel_readings") or [])
        readings.append(reading)
        return {"channel_readings": readings}

    return node


def _detail(state: dict[str, Any]) -> dict[str, Any]:
    report = judge_readings(
        state.get("message") or "",
        list(state.get("channel_readings") or []),
        [item.get("category") or "" for item in state.get("related") or []],
    )
    return {
        "channel_report": report,
        "discovery_suggested": report["discovery_suggested"],
        "discovery_reasons": report["discovery_reasons"],
    }


def _passages(appliance: Appliance, state: dict[str, Any]) -> list[dict[str, Any]]:
    hits = {hit["document_id"]: hit for hit in (appliance._turn or {}).get("hits") or []}
    passages: list[dict[str, Any]] = []
    for item in state.get("related") or []:
        hit = hits.get(item["chunk_id"])
        if hit is None:
            continue
        passages.append(
            {
                "document_id": item["chunk_id"],
                "chunk_text": item["chunk_text"],
                "tensor": np.asarray(hit["tensor_1024d"], dtype=np.float64).reshape(-1),
                "graph_evidence": list(hit.get("graph_evidence") or []),
            }
        )
    return passages


def _identity_anchor(appliance: Appliance) -> tuple[bool, np.ndarray]:
    raw = appliance.index.pipeline.adapter.identity_anchor_v0.detach().cpu().numpy()
    anchor = np.asarray(raw, dtype=np.float64).reshape(-1)
    return float(np.linalg.norm(anchor)) > 0.0, anchor


def _catalog(appliance: Appliance):
    def node(state: dict[str, Any]) -> dict[str, Any]:
        labeled = label_retrieval(
            state.get("message") or "",
            list(state.get("related") or []),
            tenant_id=str(state.get("tenant_id") or appliance.tenant_id),
        )
        return {
            "related": labeled["related"],
            "query_category": labeled["query_category"],
            "rag_hits": labeled["rag_hits"],
            "rag_retrieval_mode": labeled["rag_retrieval_mode"],
        }

    return node


def _shine(appliance: Appliance):
    def node(state: dict[str, Any]) -> dict[str, Any]:
        checked = verify_grounding(
            appliance.shine,
            question=state.get("message") or "",
            answer=state.get("answer"),
            related=list(state.get("related") or []),
            query_category=state.get("query_category"),
            abstention=bool(state.get("abstention_triggered")),
        )
        update = {
            "shine_decision": checked["shine_decision"],
            "shine_resolution_gate": checked["shine_resolution_gate"],
            "shine_signatures": checked["shine_signatures"],
            "shine_ok": checked["shine_ok"],
            "shine_enforced": checked["shine_enforced"],
            "shine_unmatched_measurements": checked["shine_unmatched_measurements"],
        }
        if checked["answer"] is not None:
            update["answer"] = checked["answer"]
        return update

    return node


def _payment_evaluator():
    from prismagenticpay.core.evaluator import PrismThinkerPaymentEvaluator
    from prismagenticpay.policies.corporate import default_corporate_policies

    return PrismThinkerPaymentEvaluator(default_corporate_policies())


def evaluate_payment(evaluator, proposal, authority):
    """Run the corporate policy with a fresh authority snapshot.

    PrismAgenticPay withholds a fact that has no source timestamp. The
    snapshot just taken is the source, with the library's own freshness record.
    """
    from datetime import datetime, timezone

    now = datetime.now(timezone.utc)
    facts = evaluator._structured_facts(proposal, authority)
    metadata = evaluator._fresh_metadata(facts, now)
    return evaluator.evaluate_proposal(proposal, authority, fact_metadata=metadata, now=now)


def _deep(appliance: Appliance):
    def node(state: dict[str, Any]) -> dict[str, Any]:
        from cpu_llm.agents.deep_search import collect_possibilities
        from cpu_llm.relations import load_edges

        sides = list(state.get("comparison_sides") or [])
        restricted = _restricted_rows(appliance, state)
        texts: dict[str, str] = {}
        tensors: dict[str, Any] = {}
        if restricted is not None:
            # Current word metadata and article lookups have no historical
            # validity or intermediate-edge authorization contract.
            gathered = dict(seeds=[], hands={}, possibilities=[])
            for row in restricted:
                document_id = str(row['document_id'])
                texts[document_id] = str(row.get('chunk_text') or '')
                if row.get('tensor_1024d') is not None:
                    tensors[document_id] = row['tensor_1024d']
                for side in sides or [None]:
                    if side is not None and not set(_content_words(side)).intersection(_content_words(texts[document_id])):
                        continue
                    gathered['possibilities'].append(dict(document_id=document_id,
                        article=article_slug(document_id), matched_words=[], via=['retrieved'], side=side))
        else:
            edges = load_edges(appliance.relations_path)
            gathered = (possibilities_by_side(sides, appliance.word_tags, edges, appliance.index) if sides
                        else collect_possibilities(state.get("message") or "", appliance.word_tags, edges))
        allowed = state.get("allowed_sources")
        gathered["possibilities"] = keep_allowed(list(gathered["possibilities"]), allowed)
        ids = [item["document_id"] for item in gathered["possibilities"]]
        if restricted is None and ids and hasattr(appliance.index.db, "get_by_ids"):
            for row in appliance.index.db.get_by_ids(ids):
                document_id = str(row["document_id"])
                texts[document_id] = str(row.get("chunk_text") or "")
                if row.get("tensor_1024d") is not None:
                    tensors[document_id] = row["tensor_1024d"]
        appliance._deep_tensors = tensors
        query = (getattr(appliance, "_turn", None) or {}).get("z_query")
        floor = getattr(appliance, "deep_min_similarity", None)
        possibilities = []
        for item in gathered["possibilities"]:
            copy = dict(item)
            document_id = str(item["document_id"])
            copy["chunk_text"] = texts.get(document_id, "")
            copy["similarity"] = _dense_similarity(query, tensors.get(document_id))
            possibilities.append(copy)
        reached = len(possibilities)
        # The relation walk keeps every paragraph it reaches. Rank them on the trained dense core and keep
        # the ones that read like the question, so a shared generic word does not bring in another topic.
        if floor is not None and query is not None:
            possibilities = [item for item in possibilities if (item["similarity"] or 0.0) >= floor]
        possibilities.sort(key=lambda item: -(item["similarity"] or 0.0))
        return {
            "deep_reasons": list(state.get("deep_reasons") or []),
            "possibilities": possibilities,
            "possibility_count": len(possibilities),
            "possibilities_reached": reached,
            "deep_seeds": gathered["seeds"],
            "deep_hands": gathered["hands"],
        }

    return node


def _namespace_slug(namespace: str) -> str:
    slug = re.sub(r"[^a-z0-9_]+", "_", namespace.lower()).strip("_")[:48]
    if not slug:
        raise ValueError("namespace must contain letters or digits")
    return slug


def _local_dsn() -> str:
    from cpu_llm.retrieval import LOCAL_PG_DSN

    return LOCAL_PG_DSN


def _namespace_dsn(dsn: str, namespace: str) -> str:
    """Same database, a schema of its own. The vector type stays in public."""
    import psycopg

    schema = f"ns_{namespace}"
    with psycopg.connect(dsn, autocommit=True) as conn:
        conn.execute(f'CREATE SCHEMA IF NOT EXISTS "{schema}"')
    sep = "&" if "?" in dsn else "?"
    return f"{dsn}{sep}options=-csearch_path%3D{schema}%2Cpublic"


def _dense_similarity(query: Any, tensor: Any) -> float | None:
    """Cosine on the trained dense core [16:384]. None when either vector is missing."""
    if query is None or tensor is None:
        return None
    left = np.asarray(query, dtype=np.float64).reshape(-1)[16:384]
    right = np.asarray(tensor, dtype=np.float64).reshape(-1)[16:384]
    denom = float(np.linalg.norm(left) * np.linalg.norm(right))
    return float(left @ right / denom) if denom else None


def _frame(appliance: Appliance):
    """Join stored event roles. The joined sentence is not a new proposition."""

    del appliance

    def node(state: dict[str, Any]) -> dict[str, Any]:
        from cpu_llm.memory.frames import SCHEMA, frame_from_chunk, resolve_frames

        frames = []
        seen: set[str] = set()
        rows = list(state.get("passages") or [])
        rows.extend(state.get("related") or [])
        for row in rows:
            document_id = str(row.get("document_id") or row.get("chunk_id") or "")
            text = str(row.get("chunk_text") or "")
            if not document_id or document_id in seen:
                continue
            if not text and not isinstance(row.get("event_frame"), dict):
                continue
            seen.add(document_id)
            stored = row.get("event_frame")
            if isinstance(stored, dict) and stored.get("schema") == SCHEMA:
                frame = stored
            else:
                frame = frame_from_chunk(document_id, text) if text else None
            if frame is not None:
                frames.append(frame)
        result = resolve_frames(state.get("message") or "", frames)
        return {
            "frame_reasons": list(state.get("frame_reasons") or []),
            "frame_result": result,
            "frame_verified": result.get("verified") is True,
        }

    return node


def _finance(appliance: Appliance):
    """Validate the finance fields in the prompt. The verdict is not a proposition."""

    del appliance

    def node(state: dict[str, Any]) -> dict[str, Any]:
        from cpu_llm.agents.finance import run_finance

        reasons = list(state.get("finance_reasons") or [])
        return {
            "finance_reasons": reasons,
            "finance_result": run_finance(state.get("message") or "", reasons=reasons),
        }

    return node


def _math(appliance: Appliance):
    """Evaluate the prompt's arithmetic. The number is not stored as a proposition."""

    del appliance

    def node(state: dict[str, Any]) -> dict[str, Any]:
        from cpu_llm.agents.math import solve_math

        return {
            "math_reasons": list(state.get("math_reasons") or []),
            "math_result": solve_math(state.get("message") or ""),
        }

    return node


def _compare(appliance: Appliance):
    def node(state: dict[str, Any]) -> dict[str, Any]:
        from cpu_llm.agents.gather import gather_article

        covered = []
        query = (appliance._turn or {}).get("z_query")
        for side in list(state.get("comparison_sides") or []):
            rows = _rows_for_agent(appliance, state, side)
            if not rows:
                covered.append({"label": side, "text": "", "articles": [], "links": []})
                continue
            pool = gather_article(side, rows, query)
            realized = _realize_pool(appliance, side, rows, pool)
            covered.append(
                {
                    "label": side,
                    "text": realized["text"],
                    "articles": list(pool.get("articles") or []),
                    "links": realized["links"],
                }
            )
        return {"comparison": {"sides": covered}}

    return node


def _brief(appliance: Appliance):
    def node(state: dict[str, Any]) -> dict[str, Any]:
        from cpu_llm.agents.summarize import LIST_KEEP, SUMMARY_KEEP, cause_first, rank_by_cognition, topic_words
        from cpu_llm.clauses import proposition_from_chunk
        from cpu_llm.manifest_spans import answer_numbers_allowed, build_span_grammar

        rows = _brief_rows(appliance, state)
        response_plan = state.get('response_plan') or {}
        sentence_budget = response_plan.get('sentence_budget', SUMMARY_KEEP)
        item_budget = response_plan.get('item_budget', LIST_KEEP)
        query = (appliance._turn or {}).get("z_query")
        if query is None:
            query = np.zeros(TENSOR_DIM, dtype=np.float32)
        propositions = []
        tensors = []
        texts: dict[str, str] = {}
        origins: dict[str, str] = {}
        for row in rows:
            tensor = row.get("tensor_1024d")
            if tensor is None:
                continue
            document_id = str(row["document_id"])
            text = str(row.get("chunk_text") or "")
            proposition = None
            if text:
                proposition = _stored_proposition(
                    appliance.memory,
                    text,
                    np.asarray(tensor, dtype=np.float32).reshape(-1),
                )
            if proposition is None:
                proposition = proposition_from_chunk(document_id, text)
            if proposition is None:
                continue
            propositions.append(proposition)
            tensors.append(np.asarray(tensor, dtype=np.float32).reshape(-1))
            texts[proposition.proposition_id] = text
            origins[proposition.proposition_id] = document_id
        ranked: list[Any] = []
        if propositions:
            result = appliance.cognition.deliberate(
                np.asarray(query, dtype=np.float32).reshape(-1),
                propositions,
                tensors,
                state.get("tenant_id") or "cpu-llm",
            )
            tensors_by_id = {
                proposition.proposition_id: tensor for proposition, tensor in zip(propositions, tensors)
            }
            ranked = rank_by_cognition(result, tensors_by_id)
        index, mask = build_span_grammar(
            [{"chunk_id": str(row["document_id"]), "chunk_text": str(row.get("chunk_text") or "")} for row in rows]
        )

        def speak(selected: list[Any], limit: int) -> tuple[str, list[str]]:
            sentences: list[str] = []
            sources: list[str] = []
            for proposition in selected:
                if len(sentences) >= limit:
                    break
                sentence, delivered = appliance.realizer.synthesize([proposition], [])
                if not sentence or not appliance.auditor.audit_delivered_output(delivered, [proposition]):
                    continue
                if not answer_numbers_allowed(sentence, index, mask):
                    continue
                sentences.append(sentence)
                document_id = origins.get(proposition.proposition_id)
                if document_id and document_id not in sources:
                    sources.append(document_id)
            return " ".join(sentences), sources

        summary, summary_sources = ("", [])
        explanation, explanation_sources = ("", [])
        listed, list_sources = ("", [])
        if state.get("summarize") is True:
            summary, summary_sources = speak(ranked, sentence_budget)
        if state.get("explain") is True:
            explanation, explanation_sources = speak(cause_first(ranked, texts), sentence_budget)
        if state.get("list") is True:
            spoken, list_sources = speak(ranked, item_budget)
            listed = "\n".join(_sentence_lines(spoken))
        source_ids: list[str] = []
        for document_id in summary_sources + explanation_sources + list_sources:
            if document_id not in source_ids:
                source_ids.append(document_id)
        if state.get("sources") is True and not source_ids:
            from cpu_llm.answerability import supporting_ids

            bound = supporting_ids(state.get("message") or "", list(state.get("related") or []))
            if bound is not None:
                source_ids = bound
            else:
                for item in state.get("related") or []:
                    document_id = str(item.get("chunk_id") or "")
                    if document_id and document_id not in source_ids:
                        source_ids.append(document_id)
        return {
            "brief": {
                "summary": summary,
                "explanation": explanation,
                "list": listed,
                "sources": source_ids,
                "weights": [float(item.epistemic_weight) for item in ranked[:max(sentence_budget, item_budget if state.get('list') else 0)]],
                "response_plan": response_plan,
            }
        }

    return node


def _sentence_lines(text: str) -> list[str]:
    parts = [part.strip() for part in text.split(". ") if part.strip()]
    lines = []
    for part in parts:
        lines.append(part if part.endswith(".") else f"{part}.")
    return lines


def _brief_rows(appliance: Appliance, state: dict[str, Any]) -> list[dict[str, Any]]:
    from cpu_llm.agents.summarize import topic_words

    restricted = _restricted_rows(appliance, state)
    if restricted is not None:
        return restricted
    rows = _possibility_rows(state, tensors=appliance._deep_tensors)
    if rows:
        return rows
    collected: list[dict[str, Any]] = []
    seen: set[str] = set()
    for side in list(state.get("comparison_sides") or []):
        for row in _rows_for_agent(appliance, state, side):
            document_id = str(row["document_id"])
            if document_id in seen:
                continue
            seen.add(document_id)
            collected.append(row)
    if collected:
        return collected
    if topic_words(state.get("message") or ""):
        cleaned = " ".join(topic_words(state.get("message") or ""))
        return rows_for_side(appliance.index, appliance.word_tags, cleaned)
    if appliance._previous_ids and hasattr(appliance.index.db, "get_by_ids"):
        return list(appliance.index.db.get_by_ids(appliance._previous_ids))
    return []


def _gather(appliance: Appliance):
    def node(state: dict[str, Any]) -> dict[str, Any]:
        from cpu_llm.agents.gather import gather_article

        restricted = _restricted_rows(appliance, state)
        rows = restricted
        if restricted is None:
            rows = _possibility_rows(state, tensors=appliance._deep_tensors)
        if not rows and restricted is None:
            related = list(state.get("related") or [])
            rows = appliance.index.chunks_for_articles([item["chunk_id"] for item in related])
            if not rows:
                rows = _shortlist_rows(appliance, related)
        turn = appliance._turn or {}
        turn["gathered_rows"] = rows
        appliance._turn = turn
        return {
            "creative_pool": gather_article(
                state.get("message") or "",
                rows,
                turn.get("z_query"),
            )
        }

    return node


def _realize_pool(
    appliance: Appliance,
    message: str,
    rows: list[dict[str, Any]],
    pool: dict[str, Any],
    *,
    vary: bool = False,
    avoid: set[str] | None = None,
) -> dict[str, Any]:
    from cpu_llm.agents.gather import realize_ranked_paragraphs
    from cpu_llm.clauses import proposition_from_chunk
    from cpu_llm.manifest_spans import answer_numbers_allowed, build_span_grammar

    index, mask = build_span_grammar(
        [{"chunk_id": str(row["document_id"]), "chunk_text": str(row.get("chunk_text") or "")} for row in rows]
    )

    def proposition_for(document_id: str, text: str, tensor: Any) -> Any:
        stored = None
        if tensor is not None:
            stored = _stored_proposition(
                appliance.memory,
                text,
                np.asarray(tensor, dtype=np.float32).reshape(-1),
            )
        if stored is not None:
            return stored
        return proposition_from_chunk(document_id, text)

    return realize_ranked_paragraphs(
        message,
        rows,
        pool,
        proposition_for,
        appliance.realizer,
        appliance.auditor,
        numbers_allowed=lambda sentence: answer_numbers_allowed(sentence, index, mask),
        vary=vary,
        avoid=avoid,
    )


def _imagine(appliance: Appliance):
    def node(state: dict[str, Any]) -> dict[str, Any]:
        from cpu_llm.agents.gather import gather_article

        sides = list(state.get("comparison_sides") or [])
        if sides:
            return _imagine_sides(appliance, state, sides)
        related = list(state.get("related") or [])
        if not related and not (appliance._turn or {}).get("gathered_rows"):
            return {
                "imagination": compose_imagination(state.get("message") or "", [], {}),
            }
        restricted = _restricted_rows(appliance, state)
        rows = restricted if restricted is not None else (
            _possibility_rows(state, tensors=appliance._deep_tensors) or (appliance._turn or {}).get("gathered_rows"))
        if not rows and restricted is None:
            rows = appliance.index.chunks_for_articles([item["chunk_id"] for item in related])
        if not rows and restricted is None:
            rows = _shortlist_rows(appliance, related)
        turn = appliance._turn or {}
        query = turn.get("z_query")
        scores = _resonate_article(appliance, rows, query)
        pool = state.get("creative_pool") or gather_article(state.get("message") or "", rows, query)
        seen = appliance._creative_seen
        key = (state.get("message") or "").strip().casefold()
        avoid = {seen[key]} if key in seen else set()
        answer = str(state.get("answer") or "")
        if answer:
            avoid.add(answer)
        realized = _realize_pool(
            appliance,
            state.get("message") or "",
            rows,
            pool,
            vary=True,
            avoid=avoid,
        )
        if realized["text"]:
            seen[key] = realized["text"]
        chunks = [
            {
                "document_id": row["document_id"],
                "chunk_text": row["chunk_text"],
                "tensor": np.asarray(row["tensor_1024d"], dtype=np.float32).reshape(-1),
            }
            for row in rows
            if row.get("tensor_1024d") is not None
        ]
        walked = compose_imagination(state.get("message") or "", chunks, scores)
        imagined = {
            "triggered": True,
            "articles": pool.get("articles") or walked["articles"],
            "loaded": pool.get("paragraph_count", walked["loaded"]),
            "links": realized["links"],
            "keywords": [word for link in realized["links"] for word in link["keywords"]],
            "text": realized["text"],
            "note": (
                "A fresh arrangement of the checked sentences was drawn for this run. "
                "Each sentence was checked against its proposition and the numbers in the group."
            ),
            "pool": pool,
            "walk": {"loaded": walked["loaded"], "links": walked["links"]},
        }
        return {"imagination": imagined}

    return node


def _possibility_rows(
    state: dict[str, Any],
    side: str | None = None,
    tensors: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Rows the deep-search agent already kept, optionally for one topic."""
    items = list(state.get("possibilities") or [])
    if side is not None:
        items = [item for item in items if item.get("side") == side]
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    held = tensors or {}
    for item in items:
        document_id = str(item.get("document_id") or "")
        text = str(item.get("chunk_text") or "")
        if not document_id or not text or document_id in seen:
            continue
        seen.add(document_id)
        row = {"document_id": document_id, "chunk_text": text}
        tensor = held.get(document_id, item.get("tensor_1024d"))
        if tensor is not None:
            row["tensor_1024d"] = tensor
        rows.append(row)
    return rows


def _restricted_rows(appliance: Appliance, state: dict[str, Any]) -> list[dict[str, Any]] | None:
    """Use only this turn's scoped/time-filtered retrieval for legacy agents.

    None permits the ordinary current, unscoped article expansion. An empty
    list explicitly prohibits a fallback to other sessions or current rows.
    """
    turn = getattr(appliance, '_turn', None) or {}
    allowed = turn.get('allowed_sources', state.get('allowed_sources'))
    if allowed is None and turn.get('as_of') is None:
        return None
    return keep_allowed(list(turn.get('hits') or []), allowed)


def _rows_for_agent(appliance: Appliance, state: dict[str, Any], side: str) -> list[dict[str, Any]]:
    """Prefer the chunks deep search already returned for this topic."""
    restricted = _restricted_rows(appliance, state)
    if restricted is not None:
        words = set(_content_words(side))
        return [row for row in restricted if not words or words.intersection(_content_words(row.get('chunk_text') or ''))]
    rows = _possibility_rows(state, side, appliance._deep_tensors)
    if rows:
        return rows
    return rows_for_side(appliance.index, appliance.word_tags, side)


def _imagine_sides(appliance: Appliance, state: dict[str, Any], sides: list[str]) -> dict[str, Any]:
    from cpu_llm.agents.gather import gather_article

    parts: list[str] = []
    links: list[dict[str, Any]] = []
    articles: list[str] = []
    loaded = 0
    query = (appliance._turn or {}).get("z_query")
    seen = appliance._creative_seen
    answer = str(state.get("answer") or "")
    for side in sides:
        rows = _rows_for_agent(appliance, state, side)
        loaded += len(rows)
        if not rows:
            parts.append(f"{side}:\nNo stored sentence for this side.")
            continue
        pool = gather_article(side, rows, query)
        for slug in pool.get("articles") or []:
            if slug not in articles:
                articles.append(slug)
        key = f"{(state.get('message') or '').strip().casefold()}::{side.casefold()}"
        avoid = {seen[key]} if key in seen else set()
        if answer:
            avoid.add(answer)
        realized = _realize_pool(appliance, side, rows, pool, vary=True, avoid=avoid)
        if realized["text"]:
            seen[key] = realized["text"]
            parts.append(f"{side}:\n{realized['text']}")
            links.extend(realized["links"])
        else:
            parts.append(f"{side}:\nNo stored sentence for this side.")
    return {
        "imagination": {
            "triggered": True,
            "articles": articles,
            "loaded": loaded,
            "links": links,
            "keywords": [word for link in links for word in link["keywords"]],
            "text": "\n\n".join(parts),
            "note": (
                "Each topic was drawn on its own. "
                "A later run draws another arrangement for every topic that has more than one sentence."
            ),
            "sides": list(sides),
        }
    }


def _shortlist_rows(appliance: Appliance, related: list[dict[str, Any]]) -> list[dict[str, Any]]:
    hits = {hit["document_id"]: hit for hit in (appliance._turn or {}).get("hits") or []}
    rows: list[dict[str, Any]] = []
    for item in related:
        hit = hits.get(item["chunk_id"])
        if hit is None or hit.get("tensor_1024d") is None:
            continue
        rows.append(
            {
                "document_id": item["chunk_id"],
                "chunk_text": item["chunk_text"],
                "tensor_1024d": hit["tensor_1024d"],
            }
        )
    return rows


def _resonate_article(appliance: Appliance, rows: list[dict[str, Any]], query: Any) -> dict[str, float]:
    if query is None or not rows:
        return {}
    kept: list[tuple[str, np.ndarray]] = []
    for row in rows:
        try:
            amplitude = resonance_amplitude(row["tensor_1024d"])
        except ValueError:
            continue
        kept.append((row["document_id"], amplitude))
    if not kept:
        return {}
    try:
        query_amplitude = resonance_amplitude(query)
    except ValueError:
        return {}
    for chunk_id, amplitude in kept:
        appliance.resonance.ingest(chunk_id, amplitude, frequency=FrequencyFamily.NEUTRAL)
    ranked = appliance.resonance.query(
        query_amplitude,
        FrequencyFamily.NEUTRAL,
        [chunk_id for chunk_id, _amplitude in kept],
        np.stack([amplitude for _chunk_id, amplitude in kept]),
        flat=True,
    )
    scores: dict[str, float] = {}
    for hit in ranked:
        score = float(hit.score)
        if math.isfinite(score):
            scores[hit.chunk_id] = score
    return scores


def _discover(appliance: Appliance):
    def node(state: dict[str, Any]) -> dict[str, Any]:
        return {"discovery": run_discovery(state)}

    return node


def _bind_stored_words(appliance: Appliance, chunks: list[tuple[str, str]], tensors: list[np.ndarray]) -> None:
    """Record the word index and checkpoint resonance. Relation tails are already stored."""
    bound = bind_word_taxonomy(
        appliance.resonance,
        chunks,
        tensors,
        tags_path=appliance.word_tags_path,
        tenant_id=appliance.tenant_id,
        consolidate=not getattr(appliance, "_defer_consolidation", False),
    )
    appliance.word_tags = bound["index"]


def _passage_edges(appliance: Appliance, chunks: list[tuple[str, str]]):
    from cpu_llm.relations import merge_passage_edges

    return merge_passage_edges(appliance.relations_path, chunks, appliance.word_tags)


def _term_relations(appliance: Appliance, chunks: list[tuple[str, str]]) -> int:
    """Typed term relations of ``chunks``, appended to the tenant's relation table with each chunk id."""
    path = getattr(appliance, "term_relations_path", None)
    if path is None:
        return 0
    from cpu_llm.term_relations import merge_chunks

    return merge_chunks(path, chunks, save=not getattr(appliance, "_defer_consolidation", False))


def _signed_row(db, document_id: str, text: str, tensor: np.ndarray, edges):
    # Word associations are metadata, not learned relational coordinates.
    from cpu_llm.relations import hands_for_text

    return tensor, hands_for_text(edges, text)


def _resonance_store(appliance):
    """The tag store when this appliance is using resonance tags."""
    if not getattr(appliance, "resonance_tags_enabled", False):
        return None
    return getattr(appliance, "resonance_tags", None)


def _store_resonance_tags(appliance, chunks, replace_prefix=None) -> int:
    tags = _resonance_store(appliance)
    if tags is None:
        return 0
    return tags.add_chunks(list(chunks), replace_prefix=replace_prefix, consolidate=False)


def _correct_resonance_tags(appliance, document_id: str, prior_sentence: str, new_id: str, new_sentence: str) -> None:
    tags = _resonance_store(appliance)
    if tags is None:
        return
    tags.replace_sentence(document_id, prior_sentence, new_id, new_sentence)


def _open_sense_question(chosen: str, *, as_of, allowed: bool) -> bool:
    """Ask which meaning only when this turn has not already selected one.

    A resumed ``1`` restores the original question so the definition can be
    parsed. The ambiguity gate must not run on that restored question, or the
    same choices are offered again before the selected meaning is applied.
    """
    return as_of is None and allowed and not chosen


def _class_clarification(appliance, message: str, result: dict[str, Any], session_key):
    """Store a numbered class choice so the next turn can resume it.

    The reply can already ask. Without this record, replying ``1`` is a new
    question and the passages look insufficient.
    """
    from cpu_llm.answerability import assess
    from cpu_llm.evidence_judge import sense_decision

    loop = getattr(appliance, "clarifications", None)
    if loop is None or session_key is None or not hasattr(loop, "need_sense"):
        return None
    rows = []
    seen: set[str] = set()
    for item in list(result.get("passages") or []) + list(result.get("related") or []):
        document_id = str(item.get("document_id") or item.get("chunk_id") or "")
        text = str(item.get("chunk_text") or item.get("text") or "").strip()
        if not text or document_id in seen:
            continue
        seen.add(document_id)
        rows.append({"document_id": document_id or f"passage-{len(rows)}", "text": text})
    decision = assess(message, rows)
    if (decision and decision.get("answer_status") == "insufficient_evidence"
            and result.get("guard_decision") in (None, "allow")):
        from cpu_llm.semantic import request_contract

        request = request_contract(message)
        if request and request.relation == "has_color":
            decision = assess(f"What is {request.entity}?", rows)
    classes = list((decision or {}).get("classes") or [])
    if not decision or decision.get("reason") != "unlinked_classes" or len(classes) < 2:
        return None
    senses = []
    for label in classes:
        sentence = next(
            (row["text"] for row in rows if label.casefold() in row["text"].casefold()),
            "",
        )
        senses.append({"words": label.split(), "texts": [sentence] if sentence else [], "size": 1})
    asked = loop.need_sense(message, senses, key=session_key)
    asked["judgment"] = sense_decision(message, senses)["judgment"]
    return asked


def _sense_clarification(appliance, message: str, session_key):
    """Ask on ambiguity, storing the follow-up only when a session is supplied."""
    tags = _resonance_store(appliance)
    loop = getattr(appliance, "clarifications", None)
    if tags is None or loop is None or not hasattr(loop, "need_sense"):
        return None
    allowed = (getattr(appliance, "_turn", None) or {}).get("allowed_sources")
    result = tags.recall_spread(message, allowed=allowed)
    if result.get("status") != "ambiguous" or not result.get("senses"):
        return None
    from cpu_llm.evidence_judge import sense_decision

    decision = sense_decision(message, result["senses"])
    if not decision["ask"]:
        return None
    asked = loop.need_sense(message, result["senses"], key=session_key, omitted=int(result.get("omitted") or 0))
    asked["judgment"] = decision["judgment"]
    return asked


def _with_resonance_paragraphs(appliance, message: str, hits: list[dict[str, Any]], *, allowed) -> list[dict[str, Any]]:
    """Add sense-specific chunks the dense shortlist missed.

    Hub-only overlaps stay out. Added rows do not outrank a dense hit: their
    score is zero and they are appended. At most eight new chunks are loaded.
    """
    tags = _resonance_store(appliance)
    database = getattr(getattr(appliance, "index", None), "db", None)
    if tags is None or not hasattr(database, "get_by_ids"):
        return hits
    result = tags.recall_candidates(message, allowed=allowed)
    if result.get("status") != "ok":
        return hits
    have = {str(hit.get("document_id")) for hit in hits}
    missing: list[str] = []
    seen: set[str] = set()
    evidence: dict[str, dict] = {}
    ranked = sorted(result["units"], key=lambda unit: (-float(unit["score"]), unit["unit_id"]))
    for unit in ranked:
        doc_id = str(unit["doc_id"])
        evidence.setdefault(doc_id, unit)
        if doc_id in have or doc_id in seen:
            continue
        seen.add(doc_id)
        missing.append(doc_id)
        if len(missing) >= 8:
            break
    if not missing:
        return hits
    added = list(hits)
    loader = getattr(appliance.index, 'current_chunks_by_ids', database.get_by_ids)
    for row in keep_allowed(list(loader(missing)), allowed):
        if "tensor_1024d" not in row:
            continue
        unit = evidence.get(str(row["document_id"]), {})
        added.append(
            {
                "document_id": row["document_id"],
                "chunk_text": row["chunk_text"],
                "tensor_1024d": np.asarray(row["tensor_1024d"], dtype=np.float32).reshape(-1),
                "final_score": 0.0,
                "resonance_tag": {
                    "shared": list(unit.get("shared") or []),
                    "expanded": bool(unit.get("expanded")),
                    "score": float(unit.get("score") or 0.0),
                },
            }
        )
    return added


def _passage(hit: dict) -> dict:
    passage = {
        "document_id": hit["document_id"],
        "chunk_text": hit["chunk_text"],
        "final_score": float(hit["final_score"]),
        "graph_evidence": list(hit.get("graph_evidence") or []),
    }
    if hit.get("resonance_tag"):
        passage["resonance_tag"] = dict(hit["resonance_tag"])
    return passage


def _with_tagged_paragraphs(
    appliance: Appliance,
    message: str,
    hits: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Add a tagged paragraph when the shortlist missed the query word.

    An empty shortlist stays empty. A word already written in a retrieved
    paragraph is not used to pull in another article.
    """
    if not hits:
        return hits
    present = {word for hit in hits for word in _content_words(str(hit.get("chunk_text") or ""))}
    allowed = {article_slug(str(hit["document_id"])) for hit in hits}
    wanted = recall_document_ids(
        appliance.resonance,
        appliance.word_tags,
        message,
        skip_words=present,
        allowed_slugs=allowed,
    )
    have = {str(hit["document_id"]) for hit in hits}
    missing = [document_id for document_id in wanted if document_id not in have]
    if not missing or not hasattr(appliance.index.db, "get_by_ids"):
        return hits
    added = list(hits)
    for row in appliance.index.db.get_by_ids(missing):
        added.append(
            {
                "document_id": row["document_id"],
                "chunk_text": row["chunk_text"],
                "tensor_1024d": np.asarray(row["tensor_1024d"], dtype=np.float32).reshape(-1),
                "final_score": 0.0,
            }
        )
    return added


def _with_graph_paragraphs(appliance, message, hits, *, allowed=None, as_of=None, intent=None):
    """Load bounded, authorized evidence discovered through typed relations.

    Historical queries retain their existing temporal retrieval path; this
    graph contains only current facts. Paths are discovery hints, not proofs.
    """
    graph = getattr(appliance, "knowledge_graph", None)
    if graph is None or as_of is not None or not hasattr(appliance.index.db, "get_by_ids"):
        # Historical lookups may use already time-filtered rows only, never
        # the current sidecar.
        if as_of is not None and (intent or {}).get("foundation"):
            from cpu_llm.foundation_store import bundled_foundation
            from cpu_llm.qualified_relations import extract_qualified, relevance
            profile=intent["foundation"].get("qualified") or {}
            store=bundled_foundation()
            return [dict(row,qualified_evidence=[r for r in extract_qualified(row["document_id"],str(row.get("chunk_text","")),store)
                if relevance(r,profile)][:8]) for row in keep_allowed(hits,allowed)]
        return hits
    profile=(intent or {}).get("foundation") or {}
    typed = []
    if profile and hasattr(graph,"foundation_neighborhood"):
        for request in [profile.get("requested"), *profile.get("lookups",[])[:4]]:
            typed.extend(graph.foundation_neighborhood(request,allowed=allowed,limit=6))
    facts = list(dict.fromkeys([*typed,*graph.neighborhood(message, allowed=allowed, hops=2, limit=24, intent=intent)]))[:24]
    from cpu_llm.qualified_relations import valid_record
    qualified = graph.qualified_neighborhood(profile.get("qualified"),allowed=allowed,limit=12) if hasattr(graph,"qualified_neighborhood") else []
    have = {str(hit["document_id"]) for hit in hits}
    wanted = list(dict.fromkeys([fact.document_id for fact in facts if fact.document_id not in have]+
                                [record["document_id"] for record in qualified if record["document_id"] not in have]))[:24]
    candidates = list(hits)
    if wanted:
        fetch = getattr(appliance.index,"current_chunks_by_ids",appliance.index.db.get_by_ids)
        candidates.extend(keep_allowed(list(fetch(wanted)), allowed))
    added = []
    for row in candidates:
        text = str(row.get("chunk_text") or "")
        evidence = [fact for fact in facts if fact.document_id == row["document_id"] and fact.sentence in text]
        candidates_for_row = [r for r in qualified if valid_record(r,row["document_id"],text,profile.get("release"))]
        if not evidence and not candidates_for_row:
            if row["document_id"] in have:
                added.append(row)
            continue
        added.append({**row, "qualified_evidence":candidates_for_row, "final_score": row.get("final_score", 0.0), "graph_evidence": [
            {"subject": f.subject, "relation": f.relation, "object": f.object, "sentence": f.sentence,
             "channels": sorted(f.channels), "channel_assessment": f.channel_assessment}
            for f in evidence]})
    return added


def _retrieve(appliance: Appliance):
    def node(state: dict[str, Any]) -> dict[str, Any]:
        message = state.get("message") or ""
        turn = appliance._turn or {}
        z_query = turn.get("z_query")
        if z_query is None:
            z_query = np.asarray(appliance.index.encode_query(message), dtype=np.float32).reshape(TENSOR_DIM)
            turn["z_query"] = z_query
        from cpu_llm.prompt_intent import route_prompt, rank_channel_hits
        intent = appliance.index.intent_for(message, query_tensor=z_query) if hasattr(appliance.index, 'intent_for') else route_prompt(message)
        turn['prompt_intent'] = intent
        allowed = (appliance._turn or {}).get("allowed_sources")
        as_of = (appliance._turn or {}).get("as_of")
        retrieval_budget = (turn.get('response_plan') or {}).get('retrieval_budget', 5)
        if allowed is None:
            hits = appliance.index.search(message, top_k=retrieval_budget, query_tensor=z_query, as_of=as_of)
        else:
            hits = appliance.index.search_allowed(
                message, set(allowed), top_k=retrieval_budget, query_tensor=z_query, as_of=as_of
            )
        # Keep original ranking inputs. A dictionary variant and, on a
        # dedicated retry, one rewrite can add scoped candidates.
        seen = {str(hit['document_id']) for hit in hits}
        variants = intent.get('dictionary', {}).get('variants', [])[:1]
        profile = intent.get("foundation") or {}
        for variant in profile.get("variants",[])[:1]:
            if variant not in variants and variant != message:
                variants.append(variant)
        hint = turn.get("retrieval_hint")
        if isinstance(hint, str) and hint != message and hint not in variants:
            variants = [*variants, hint]
        for variant in variants:
            variant_tensor = appliance.index.encode_query(variant)
            if allowed is None:
                extra = appliance.index.search(variant, top_k=5, query_tensor=variant_tensor, as_of=as_of)
            else:
                extra = appliance.index.search_allowed(variant, set(allowed), top_k=5, query_tensor=variant_tensor, as_of=as_of)
            for hit in extra:
                if str(hit['document_id']) not in seen:
                    hits.append(hit)
                    seen.add(str(hit['document_id']))
        if isinstance(hint, tuple):
            fused = {}
            scores = {}
            for phrase in hint:
                if allowed is None:
                    ranked = appliance.index.search(phrase, top_k=5, as_of=as_of)
                else:
                    ranked = appliance.index.search_allowed(phrase, set(allowed), top_k=5, as_of=as_of)
                for rank, hit in enumerate(ranked, 1):
                    key = str(hit['document_id'])
                    if key not in seen:
                        fused.setdefault(key, hit)
                        scores[key] = scores.get(key, 0) + 1 / (60 + rank)
            for key in sorted(scores, key=scores.get, reverse=True)[:retrieval_budget]:
                hits.append(fused[key])
        from cpu_llm.policy_vector_retry import PolicyVectorShift, shifted_tensor

        if isinstance(hint, PolicyVectorShift):
            tensor = shifted_tensor(appliance.index, z_query, hint)
            if tensor is not None:
                if allowed is None:
                    extra = appliance.index.search(hint.target, top_k=5, query_tensor=tensor, as_of=as_of)
                else:
                    extra = appliance.index.search_allowed(
                        hint.target, set(allowed), top_k=5, query_tensor=tensor, as_of=as_of)
                hits.extend(hit for hit in extra if str(hit["document_id"]) not in seen)
        hits = keep_allowed(hits, allowed)
        # These legacy lookup helpers read current rows without a validity
        # predicate. Historical turns must use only time-filtered searches.
        if as_of is None:
            named = _hits_for_named_article(appliance.index, message, hits, allowed)
            if named:
                hits = named
            hits = _with_tagged_paragraphs(appliance, message, hits)
            hits = _with_resonance_paragraphs(appliance, message, hits, allowed=allowed)
        hits = _with_graph_paragraphs(appliance, message, hits, allowed=allowed, as_of=as_of, intent=intent)
        hits = keep_allowed(hits, allowed)
        from cpu_llm.attribute_search import retrieve_missing_attribute
        hits, attribute_search = retrieve_missing_attribute(
            appliance.index, message, hits, intent, allowed=allowed, as_of=as_of)
        hits = rank_channel_hits(hits, intent)
        if (retained := turn.get("retained_hits")) is not None:
            # This list belongs to one recursive request. Reapply source scope
            # before using any hit from a previous round.
            prior = keep_allowed(retained, allowed)
            by_id = {hit["document_id"]: hit for hit in prior}
            by_id.update((hit["document_id"], hit) for hit in hits)
            hits = list(by_id.values())[:15]
            retained[:] = hits[:10]
        from cpu_llm.corrections import conflict_among

        conflict = conflict_among(appliance.memory, hits)
        turn["hits"] = hits
        if profile:
            from cpu_llm.semantic_foundation import relation_context
            turn["relation_context"] = relation_context(hits, profile, allowed)
        appliance._turn = turn
        return {
            "correction_conflict": conflict,
            "prompt_intent": intent,
            "attribute_search": attribute_search,
            "passages": [_passage(hit) for hit in hits]
        }

    return node


def _hits_for_named_article(index, message: str, hits: list[dict[str, Any]], allowed=None) -> list[dict[str, Any]] | None:
    """Keep every article the question names, once that article's lead is stored.

    Neighbors from unnamed articles are left out. Each lead is added when the
    scan missed it. Leads come first, then the other stored hits from those
    articles, in the order the scan returned them.
    """
    matched: list[dict[str, Any]] = []
    seen: set[str] = set()
    found = False
    for slug in title_slugs(message):
        lead = index.lead_for_slug(slug)
        if lead is None or not keep_allowed([lead], allowed):
            continue
        found = True
        kept = [hit for hit in hits if article_slug(str(hit["document_id"])) == slug]
        if str(lead["document_id"]) not in {str(hit["document_id"]) for hit in kept}:
            kept.insert(0, lead)
        for hit in kept:
            document_id = str(hit["document_id"])
            if document_id in seen:
                continue
            seen.add(document_id)
            matched.append(hit)
    if not found:
        return None
    return matched


def _resonate(appliance: Appliance):
    def node(state: dict[str, Any]) -> dict[str, Any]:
        turn = appliance._turn or {}
        hits = turn.get("hits") or []
        if not hits:
            return {"related": []}
        ids = [hit["document_id"] for hit in hits]
        amplitudes = np.stack(
            [
                resonance_amplitude(hit["tensor_1024d"])
                for hit in hits
            ]
        )
        query_amplitude = resonance_amplitude(turn["z_query"])
        for chunk_id, amplitude in zip(ids, amplitudes):
            appliance.resonance.ingest(chunk_id, amplitude, frequency=FrequencyFamily.NEUTRAL)
        ranked = appliance.resonance.query(
            query_amplitude,
            FrequencyFamily.NEUTRAL,
            ids,
            amplitudes,
            flat=True,
        )
        by_id = {hit["document_id"]: hit for hit in hits}
        related = []
        for hit in ranked:
            source = by_id.get(hit.chunk_id)
            if source is None:
                continue
            score = float(hit.score)
            if not math.isfinite(score):
                raise RuntimeError(f"resonance score for {hit.chunk_id} is not finite")
            related.append(
                {
                    "chunk_id": hit.chunk_id,
                    "score": score,
                    "chunk_text": source["chunk_text"],
                }
            )
        turn["related_ids"] = [item["chunk_id"] for item in related]
        appliance._turn = turn
        return {"related": related}

    return node


def _structure_metadata(related: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Numeric attributes from VectorPrism's offline extractor.

    A causal graph is not inferred from the paragraph. The caller passes one
    to ``Appliance.ask``.
    """
    if len(related) < 1:
        return {}
    documents = {item["chunk_id"]: item["chunk_text"] for item in related}
    extracted = _extract_structure(documents)
    metadata: dict[str, dict[str, Any]] = {}
    for item in related:
        metadata[item["chunk_id"]] = {}
    rows = extracted.relational_attrs if extracted is not None else []
    for row in rows:
        claims = {
            key: float(value)
            for key, value in row.get("attributes", {}).items()
            if isinstance(value, (int, float)) and not isinstance(value, bool) and key != "amount_min"
        }
        if not claims:
            continue
        meta = metadata.setdefault(str(row["doc_id"]), {})
        meta["numeric_claims"] = claims
        meta["facts"] = claims
    _attach_money_amounts(metadata, related)
    _attach_literal_measurements(metadata, related)
    return metadata


def _extract_structure(documents: dict[str, str]):
    """Heuristic structure for the batch.

    VectorPrism's amount pattern treats a lone ``.`` as a number and raises
    ValueError. One such paragraph must not drop the other paragraphs.
    """
    from vectorprism.structure_extract import extract_structure

    try:
        return extract_structure(documents, backend="heuristic")
    except ValueError:
        if len(documents) == 1:
            return None
    kept = {}
    for doc_id, text in documents.items():
        try:
            extract_structure({doc_id: text}, backend="heuristic")
        except ValueError:
            continue
        kept[doc_id] = text
    if not kept:
        return None
    return extract_structure(kept, backend="heuristic")


def _attach_money_amounts(
    metadata: dict[str, dict[str, Any]],
    related: list[dict[str, Any]],
) -> None:
    """Set amount_min from a money span. A metre or a counted noun does not qualify."""
    for item in related:
        amount = stated_million_amount(item["chunk_text"])
        if amount is None:
            continue
        meta = metadata.setdefault(item["chunk_id"], {})
        claims = dict(meta.get("numeric_claims") or {})
        facts = dict(meta.get("facts") or {})
        claims["amount_min"] = amount
        facts["amount_min"] = amount
        meta["numeric_claims"] = claims
        meta["facts"] = facts


def _attach_literal_measurements(
    metadata: dict[str, dict[str, Any]],
    related: list[dict[str, Any]],
) -> None:
    """Copy stated measurements onto the chunk that contains them."""
    for item in related:
        claims, provenance = extract_stated_measurements(item["chunk_text"])
        if not claims:
            continue
        meta = metadata.setdefault(item["chunk_id"], {})
        numeric = dict(meta.get("numeric_claims") or {})
        facts = dict(meta.get("facts") or {})
        kept: dict[str, Any] = {}
        for key, value in claims.items():
            if key in numeric:
                continue
            numeric[key] = value
            facts.setdefault(key, value)
            kept[key] = provenance[key]
        if not kept:
            continue
        meta["numeric_claims"] = numeric
        meta["facts"] = facts
        qualifiers = dict(meta.get("numeric_qualifiers") or {})
        qualifiers.update(kept)
        meta["numeric_qualifiers"] = qualifiers


def _spans(appliance: Appliance):
    def node(state: dict[str, Any]) -> dict[str, Any]:
        related = [
            {"chunk_id": item["chunk_id"], "chunk_text": item["chunk_text"]}
            for item in state.get("related") or []
        ]
        index, mask = build_span_grammar(related)
        turn = appliance._turn or {}
        turn["span_index"] = index
        turn["span_mask"] = mask
        appliance._turn = turn
        return {
            "grammar_span_ids": list(mask.allowed_ids),
            "grammar_values": canonical_values(index),
        }

    return node


def _withhold(state: dict[str, Any], reason: str) -> dict[str, Any]:
    """Drop the sentence from delivery and keep it for the caller."""
    return {
        "grammar_ok": False,
        "answer": None,
        "rejected_answer": state.get("rejected_answer") or state.get("answer"),
        "delivery_blocked": state.get("delivery_blocked") or reason,
    }


def _with_caller_context(context: ReasoningContext, turn: dict[str, Any]) -> ReasoningContext:
    """Attach an objective, hypothesis, or causal graph the caller supplied."""
    update = {
        key: turn[key]
        for key in ("objective", "hypothesis", "causal_graph")
        if turn.get(key) is not None
    }
    if not update:
        return context
    return context.model_copy(update=update)


def _grammar(appliance: Appliance):
    def node(state: dict[str, Any]) -> dict[str, Any]:
        answer = state.get("answer")
        if not answer:
            return {"grammar_ok": True}
        turn = appliance._turn or {}
        index = turn.get("span_index")
        mask = turn.get("span_mask")
        if index is None or mask is None:
            return _withhold(state, "grammar")
        if answer_numbers_allowed(answer, index, mask):
            return {"grammar_ok": True}
        return _withhold(state, "grammar")

    return node


def _descriptive_turn(message: str, context: ReasoningContext) -> bool:
    """A stated measurement on a what-is question is a formal check.

    A why, how, or cause question keeps the Thinker's own directive. Incidental
    numbers in a neighbor do not turn that question into a descriptive answer.
    """
    if not _observation_without_target(context):
        return False
    reasons = set(complexity_reasons(message, []))
    explanatory = {"the prompt asks why or how", "the prompt asks about a cause"}
    return reasons.isdisjoint(explanatory)


def _observation_without_target(context: ReasoningContext) -> bool:
    """A stated number is not an optimization unless the caller supplied a test.

    Height, length, and weight on a descriptive question stay observations.
    An objective target, a numeric hypothesis payload, or a caller causal
    graph is what engages the empirical and causal heads.
    """
    observed = any(item.numeric_claims for item in context.evidence)
    if not observed:
        observed = any(
            isinstance(fact.value, (int, float)) and not isinstance(fact.value, bool)
            for fact in context.structured_facts.values()
        )
    if not observed:
        return False
    if context.causal_graph is not None and context.causal_graph.edges:
        return False
    if context.objective is not None and any(term.target is not None for term in context.objective.terms):
        return False
    payload = {}
    if context.hypothesis is not None and context.hypothesis.action is not None:
        payload = context.hypothesis.action.payload
    return not any(isinstance(value, (int, float)) and not isinstance(value, bool) for value in payload.values())


def _descriptive_config(base: EngineConfig) -> EngineConfig:
    """Formal check only. The lattice's extra-head fill would re-open empirical."""
    optional = dict(base.selector.regime_optional)
    optional["closed_formal"] = []
    selector = base.selector.model_copy(update={"regime_optional": optional})
    return base.model_copy(update={"min_heads": 1, "selector": selector})


def _directive_after_descriptive(graph: Any, directive: str, descriptive: bool) -> str:
    """One approving formal head is the descriptive result.

    PrismThinker's lattice calls a single determined head insufficient and
    emits gather. That gather has no question once empirical and causal are
    not selected. The sentence is the answer to the descriptive question.
    """
    if not descriptive or directive != "gather":
        return directive
    if "empirical" in graph.selected_evaluators or "causal" in graph.selected_evaluators:
        return directive
    formal = graph.evaluators.get("formal")
    if formal is None or formal.unresolved_questions:
        return directive
    if formal.verdict.value != "approve":
        return directive
    return "answer"


def _turn_chunk_ids(result: dict[str, Any]) -> list[str]:
    """Every passage, related row, and deep-search id on the turn. Not capped at five."""
    ids: list[str] = []
    seen: set[str] = set()
    for key in ("passages", "related", "possibilities"):
        for item in result.get(key) or []:
            if not isinstance(item, dict):
                continue
            document_id = str(item.get("document_id") or item.get("chunk_id") or "")
            if document_id and document_id not in seen:
                seen.add(document_id)
                ids.append(document_id)
    return ids


def _think(appliance: Appliance):
    def node(state: dict[str, Any]) -> dict[str, Any]:
        related = list(state.get("related") or [])
        metadata = _structure_metadata(related)
        relation_packet=(appliance._turn or {}).get("relation_context") or {}
        for claim in relation_packet.get("source_statements",[]):
            for item in related:
                if item["chunk_id"] == claim["document_id"] and claim["quote"] in item["chunk_text"]:
                    metadata.setdefault(item["chunk_id"],{}).setdefault("source_relations",[]).append(claim)
        documents = [
            RetrievedDocument(
                id=item["chunk_id"],
                text=item["chunk_text"],
                source="vectorprism",
                score=float(item["score"]),
                metadata=metadata.get(item["chunk_id"], {}),
            )
            for item in related
        ]
        context = from_vectorprism(state.get("message") or "", documents)
        context = _with_caller_context(context, appliance._turn or {})
        descriptive = _descriptive_turn(state.get("message") or "", context)
        if descriptive:
            context = context.model_copy(update={"force_regime": EpistemicRegime.CLOSED_FORMAL})
            thinker = appliance.active_thinker()
            graph = thinker.evaluate(context, config=_descriptive_config(thinker.config))
        else:
            graph = appliance.active_thinker().evaluate(context)
        envelope = to_chorusgraph(graph)
        update: dict[str, Any] = {
            "thinker_directive": _directive_after_descriptive(graph, envelope.directive.value, descriptive),
            "thinker_regime": graph.regime.value,
            "thinker_regime_reasons": [str(code) for code in graph.classifier.reason_codes],
            "thinker_turn_kind": "descriptive" if descriptive else "classified",
            "thinker_regime_forced": bool(descriptive),
            "thinker_evaluators": list(graph.selected_evaluators),
            "gather_questions": list(envelope.gather_questions),
            "numeric_claims": {
                chunk_id: meta["numeric_claims"]
                for chunk_id, meta in metadata.items()
                if meta.get("numeric_claims")
            },
            "numeric_qualifiers": {
                chunk_id: meta["numeric_qualifiers"]
                for chunk_id, meta in metadata.items()
                if meta.get("numeric_qualifiers")
            },
        }
        turn = appliance._turn or {}
        proposal = turn.get("payment")
        authority = turn.get("authority")
        if proposal is not None and authority is not None:
            from prismagenticpay.policies.corporate import CORPORATE_POLICY_VERSION

            outcome = evaluate_payment(appliance.payment_policy, proposal, authority)
            update["payment_directive"] = outcome.directive
            update["payment_allowed_tools"] = list(outcome.allowed_tools)
            update["payment_gather_fact_keys"] = list(outcome.gather_fact_keys)
            update["policy_version"] = CORPORATE_POLICY_VERSION
        return update

    return node


def _lexical_evidence(store: SqliteGraphStore, message: str):
    from cpu_llm.consolidation.sleep import lexical_evidence

    return lexical_evidence(store, message)


def _cognize(appliance: Appliance):
    def node(state: dict[str, Any]) -> dict[str, Any]:
        turn = appliance._turn or {}
        propositions: list[EIRProposition] = list(turn.get("propositions") or [])
        related_ids = list(turn.get("related_ids") or [])
        hits = {hit["document_id"]: hit for hit in turn.get("hits") or []}
        if not propositions and related_ids:
            from cpu_llm.assembly import realization_order

            ordered_hits: list[dict[str, Any]] = []
            stored_by_id: dict[str, EIRProposition] = {}
            for chunk_id in related_ids:
                hit = hits.get(chunk_id)
                if hit is None:
                    continue
                ordered_hits.append(hit)
                stored = _stored_proposition(
                    appliance.memory,
                    hit["chunk_text"],
                    np.asarray(hit["tensor_1024d"], dtype=np.float32).reshape(-1),
                )
                if stored is not None:
                    stored_by_id[chunk_id] = stored
            paired_ids = realization_order(state.get("message") or "", ordered_hits, stored_by_id)
            paired = [stored_by_id[chunk_id] for chunk_id in paired_ids]
            if not paired:
                if _restricted_rows(appliance, state) is not None:
                    return {"cognition_status": "needs_evidence_propositions"}
                lexical = _lexical_evidence(appliance.memory, state.get("message") or "")
                if not lexical:
                    return {"cognition_status": "needs_evidence_propositions"}
                propositions = [item[0] for item in lexical]
                tensors = [item[1] for item in lexical]
            else:
                propositions = paired
                related_ids = paired_ids
                turn["related_ids"] = paired_ids
                appliance._turn = turn
                tensors = None
        else:
            tensors = None
        if tensors is None:
            if propositions and len(related_ids) != len(propositions):
                return {
                    "cognition_status": "proposition_tensor_mismatch",
                    "proposition_count": len(propositions),
                    "tensor_count": len(related_ids),
                }
            hits = {hit["document_id"]: hit for hit in turn.get("hits") or []}
            tensors = [
                np.asarray(hits[chunk_id]["tensor_1024d"], dtype=np.float32).reshape(-1) for chunk_id in related_ids
            ]
        query = turn.get("z_query")
        if query is None:
            query = np.zeros(TENSOR_DIM, dtype=np.float32)
        result = appliance.cognition.deliberate(
            query,
            propositions,
            tensors,
            state.get("tenant_id") or "cpu-llm",
        )
        sentence, delivered = appliance.realizer.synthesize(result.grounded_propositions, result.graph_edges)
        audited = appliance.auditor.audit_delivered_output(delivered, result.grounded_propositions)
        update = {
            "cognition_status": "deliberated",
            "answer": sentence,
            "audit_passed": audited,
            "abstention_triggered": result.abstention_triggered,
            "ruin_distance": result.ruin_distance,
            "audit_trace_id": result.audit_trace_id,
        }
        if not audited:
            update["rejected_answer"] = sentence
            update["answer"] = None
            update["delivery_blocked"] = "audit"
        return update

    return node


def _warn_unsupported_child_safety(*, child_safety=None, grade=None, on_escalate=None):
    """Compatibility controls are not an applied pipeline safety policy."""
    if child_safety is not None and type(child_safety) is not bool:
        raise ValueError('child_safety must be a boolean or None')
    if child_safety is True or grade is not None or on_escalate is not None:
        import warnings
        warnings.warn('Child-safety controls are not applied by Appliance; use ChildSafetyGate explicitly. '
                      'The standalone gate is unvalidated.', RuntimeWarning, stacklevel=3)
