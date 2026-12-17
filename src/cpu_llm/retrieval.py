"""VectorPrism encode and search, as the README specifies it.

The caller supplies chunk_text. This module does not split documents and does
not accept a foreign embedding. Ingest and query both use one frozen
sentence-transformer and one VectorPrism checkpoint, then
PSMRetrievalEngine.search.
"""

from __future__ import annotations

import os
import re
import time
from contextlib import nullcontext
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pyarrow  # noqa: F401  # must load before torch; otherwise pyarrow faults on this machine

import numpy as np
from vectorprism.base_encoder import SentenceTransformerEncoder
from vectorprism.tensor_contract import PSMTensorContract
from vectorprism.db_client import _as_float32_vector
from vectorprism.checkpointing import load_checkpoint
from vectorprism.db_client import PgVectorClient
from vectorprism.db_factory import make_db
from vectorprism.ingest_pipeline import IngestDocument, VectorPrismIngestPipeline
from vectorprism.retrieval_engine import PSMRetrievalEngine

ENCODER_NAME = "sentence-transformers/all-mpnet-base-v2"
_PARAGRAPH = re.compile(r"-p\d+$")
LOCAL_PG_DSN = "postgresql://vectorprism:vectorprism@localhost:5433/vectorprism"
# Deep search and Nammade prose admission keep a paragraph at or above this dense-core cosine.
DENSE_CORE_FLOOR = 0.62


def default_checkpoint() -> Path:
    """Trained projection shipped inside the package.

    A checkout that still keeps the file at the repository root is accepted
    so older layouts keep working.
    """
    packaged = Path(__file__).resolve().parent / "checkpoints" / "vectorprism.pt"
    if packaged.is_file():
        return packaged
    return Path(__file__).resolve().parents[2] / "checkpoints" / "vectorprism.pt"


class VectorPrismIndex:
    def chunk_inventory(self, allowed=None, *, prefix=None, limit=50, offset=0):
        """Count current chunks and list a page of IDs within the same snapshot."""
        if type(limit) is not int or not 1 <= limit <= 200 or type(offset) is not int or not 0 <= offset <= 2**31 - 1:
            raise ValueError("Use a limit from 1 to 200 and a nonnegative 32-bit offset.")
        if allowed is not None and not allowed:
            return 0, []
        scope, params = ("TRUE", []) if allowed is None else _allowed_clause(frozenset(allowed))
        source, source_param = ("TRUE", None) if prefix is None else _prefix_predicate(prefix)
        if source_param is not None:
            params = [*params, source_param]
        when = _as_of(self, None)
        with self.db.conn.cursor() as cursor:
            cursor.execute(
                f"""WITH matching AS (
                    SELECT document_id FROM psm_document_embeddings
                    WHERE ({scope}) AND ({source}) AND valid_timestamp <= %s
                    AND (valid_to_timestamp IS NULL OR valid_to_timestamp > %s)
                )
                SELECT (SELECT count(*) FROM matching),
                       ARRAY(SELECT document_id FROM matching ORDER BY document_id LIMIT %s OFFSET %s)""",
                (*params, when, when, limit, offset),
            )
            return cursor.fetchone()

    def strict_source_rows(self, allowed=None, *, as_of=None, max_rows=10000):
        """One scoped, time-valid snapshot; overflow must never yield an answer."""
        when = _as_of(self, as_of)
        if allowed is not None and not allowed:
            return [], when
        clause, params = ('TRUE', []) if allowed is None else _allowed_clause(frozenset(allowed))
        with self.db.conn.cursor() as cursor:
            cursor.execute(
                'SELECT document_id, chunk_text FROM psm_document_embeddings '
                f'WHERE ({clause}) AND valid_timestamp <= %s '
                'AND (valid_to_timestamp IS NULL OR valid_to_timestamp > %s) '
                'ORDER BY document_id, valid_timestamp LIMIT %s',
                (*params, when, when, max_rows + 1))
            rows = cursor.fetchall()
        if len(rows) > max_rows:
            raise ValueError('strict evidence scan limit exceeded')
        return [dict(document_id=row[0], chunk_text=row[1]) for row in rows], when

    def __init__(
        self,
        checkpoint: Path,
        store: Path | None = None,
        *,
        backend: str = "memory",
        dsn: str | None = None,
    ) -> None:
        loaded = load_checkpoint(checkpoint, map_location="cpu")
        encoder = SentenceTransformerEncoder(ENCODER_NAME, device="cpu")
        self.dsn = None
        if backend == "pgvector":
            target = dsn or os.environ.get("VECTORPRISM_PG_DSN") or LOCAL_PG_DSN
            # Keep the authenticated string. conn.info.dsn omits the password.
            self.dsn = target
            _enable_pgvector(target)
            self.db = PgVectorClient(target)
            self.db.ensure_schema()
            _widen_dense_beam(self.db)
        elif backend == "memory":
            if store is None:
                raise ValueError("a memory backend needs a store path")
            self.db = make_db("memory", store=str(store), autoload=False)
        else:
            raise ValueError(f"backend must be memory or pgvector, not {backend}")
        self.pipeline = VectorPrismIngestPipeline(
            encoder=encoder,
            adapter=loaded["adapter"],
            db=self.db,
            model_version=loaded["model_version"],
            enabled_channels=loaded.get("enabled_channels"),
        )
        self.engine = PSMRetrievalEngine(
            db_client=self.db,
            causal_matrix=loaded["causal_matrix"],
            hard_truth_filter=False,
            model_version=loaded["model_version"],
        )

    def upsert(self, document_id: str, chunk_text: str) -> int:
        return self.pipeline.upsert_documents(
            [IngestDocument(document_id=document_id, chunk_text=chunk_text)]
        )

    def encode_chunk(self, chunk_text: str):
        return self.pipeline.encode_texts([chunk_text])[0]

    def encode_query(self, query: str):
        return self.pipeline.encode_query(query)

    def intent_for(self, query: str, *, query_tensor=None):
        """Reuse the prompt tensor and lazily cache six routing prototypes."""
        from cpu_llm.prompt_intent import PROTOTYPE_TEXTS, route_prompt
        if not hasattr(self, '_intent_prototypes'):
            vectors = self.pipeline.encode_texts(list(PROTOTYPE_TEXTS.values()))
            self._intent_prototypes = dict(zip(PROTOTYPE_TEXTS, vectors))
        vector = self.encode_query(query) if query_tensor is None else query_tensor
        return route_prompt(query, query_tensor=vector, enabled_channels=self.pipeline.enabled_channels,
                            prototypes=self._intent_prototypes, causal_matrix=self.engine.causal_matrix,
                            foundation=getattr(self,"foundation",None))

    def search(self, query: str, top_k: int = 5, *, query_tensor: object | None = None, as_of: int | None = None):
        """Nearest chunks for ``query``.

        Pass ``query_tensor`` when the caller already encoded ``query``. The
        scan then uses that 1024-d vector instead of encoding again.
        """
        vector = self.encode_query(query) if query_tensor is None else query_tensor
        if top_k <= 0:
            return []
        query_vector = np.asarray(vector, dtype=np.float32).reshape(-1)
        dense = PSMTensorContract.DENSE_CORE
        hits = self.db.query_dense_slice(
            vector_slice=query_vector[dense.start:dense.end],
            min_truth=0.0, max_anchor_dist=0.85,
            limit=max(top_k, 100),
            model_version=getattr(self.pipeline, "model_version", None),
            as_of=_as_of(self, as_of),
        )
        return self._rank_eligible(hits, query_vector, query, top_k)

    def _rank_eligible(self, hits, vector, query, top_k):
        from cpu_llm.eligible_retrieval import rank_eligible
        weights, _ = self.engine.classifier.classify(query)
        return rank_eligible(hits, vector, flags=self.pipeline.enabled_channels,
                             weights=weights, causal_matrix=self.engine.causal_matrix,
                             top_k=top_k)

    def search_allowed(
        self,
        query: str,
        allowed: frozenset[str] | set[str],
        top_k: int = 5,
        *,
        query_tensor: object | None = None,
        as_of: int | None = None,
    ) -> list[dict]:
        """Nearest chunks whose document id is inside ``allowed``.

        The installed ``RetrievalEngine.search`` cannot take a document-id
        predicate. This query adds that predicate to the WHERE clause, then
        orders by the dense-core distance and applies LIMIT. A forbidden row
        therefore cannot fill the five. ``allowed`` empty returns nothing and
        does not scan.
        """
        scope = frozenset(allowed)
        if not scope:
            return []
        if not hasattr(self.db, "conn"):
            raise ValueError("a source scope requires the pgvector backend")
        vector = self.encode_query(query) if query_tensor is None else query_tensor
        clause, clause_params = _allowed_clause(scope)
        _widen_dense_beam(self.db)
        query_vector = np.asarray(vector, dtype=np.float32).reshape(-1)
        dense = PSMTensorContract.DENSE_CORE
        dense_slice = query_vector[dense.start : dense.end]
        if top_k <= 0:
            return []
        fetch = max(top_k, 100)
        where = "epistemic_truth >= %s AND anchor_dist <= %s AND " + clause
        params: list[object] = [0.0, 0.85, *clause_params]
        model_version = getattr(self.pipeline, "model_version", None)
        if model_version is not None:
            where += " AND model_version = %s"
            params.append(int(model_version))
        when = _as_of(self, as_of)
        if when is not None:
            where += " AND valid_timestamp <= %s AND (valid_to_timestamp IS NULL OR valid_to_timestamp > %s)"
            params.extend([when, when])
        params.extend([dense_slice, fetch])
        with self.db.conn.cursor() as cursor:
            cursor.execute(
                f"""
                SELECT document_id, chunk_text, tensor_1024d
                FROM psm_document_embeddings
                WHERE {where}
                ORDER BY dense_core_slice <=> %s
                LIMIT %s
                """,
                tuple(params),
            )
            rows = cursor.fetchall()
        hits = [_chunk_row(row) for row in rows]
        hits = [hit for hit in hits if _row_in_scope(str(hit["document_id"]), scope)]
        return self._rank_eligible(hits, query_vector, query, top_k)

    def current_chunks_by_ids(self, document_ids: list[str]) -> list[dict]:
        """Load candidate rows only if their validity interval is open now."""
        if not document_ids:
            return []
        if not hasattr(self.db, 'conn'):
            retired = getattr(self, '_retired', {})
            return [row for row in self.db.get_by_ids(document_ids)
                    if row['document_id'] not in retired]
        when = _as_of(self, None)
        with self.db.conn.cursor() as cursor:
            cursor.execute(
                '''SELECT document_id, chunk_text, tensor_1024d
                   FROM psm_document_embeddings
                   WHERE document_id = ANY(%s) AND valid_timestamp <= %s
                     AND (valid_to_timestamp IS NULL OR valid_to_timestamp > %s)''',
                (document_ids, when, when))
            return [_chunk_row(row) for row in cursor.fetchall()]

    def retire_document(self, document_id: str, timestamp: int) -> None:
        """Close the open validity interval of one vector row.

        Later searches pass ``as_of`` so a closed row drops out of the current
        interval. The row stays in the table.
        """
        self._history = True
        if not hasattr(self.db, "conn"):
            retired = getattr(self, "_retired", None)
            if retired is None:
                self._retired = {}
            self._retired[document_id] = int(timestamp)
            return
        with self.db.conn.cursor() as cursor:
            cursor.execute(
                """
                UPDATE psm_document_embeddings
                SET valid_to_timestamp = %s
                WHERE document_id = %s AND valid_to_timestamp IS NULL
                """,
                (int(timestamp), document_id),
            )
        self.db.conn.commit()

    def chunks_for_articles(self, document_ids: list[str]) -> list[dict]:
        """Every stored paragraph of the articles named by ``document_ids``.

        A paragraph id such as ``wikitext2-homarus-gammarus-p0001`` loads every
        row with that article stem. An id with no paragraph suffix loads that
        row alone. This does not scan the rest of the index.
        """
        if not hasattr(self.db, "conn"):
            return []
        exact: list[str] = []
        prefixes: list[str] = []
        for document_id in document_ids:
            if _PARAGRAPH.search(document_id):
                stem = _PARAGRAPH.sub("-p", document_id)
                if stem not in prefixes:
                    prefixes.append(stem)
            elif document_id not in exact:
                exact.append(document_id)
        found: dict[str, dict] = {}
        with self.db.conn.cursor() as cursor:
            for document_id in exact:
                cursor.execute(
                    """
                    SELECT document_id, chunk_text, tensor_1024d
                    FROM psm_document_embeddings
                    WHERE document_id = %s
                    """,
                    (document_id,),
                )
                for row in cursor.fetchall():
                    found[row[0]] = _chunk_row(row)
            for stem in prefixes:
                cursor.execute(
                    """
                    SELECT document_id, chunk_text, tensor_1024d
                    FROM psm_document_embeddings
                    WHERE document_id LIKE %s ESCAPE '\\'
                    ORDER BY document_id
                    """,
                    (_like_prefix(stem),),
                )
                for row in cursor.fetchall():
                    found[row[0]] = _chunk_row(row)
        return [found[key] for key in sorted(found)]

    def lead_for_slug(self, slug: str) -> dict | None:
        """The stored lead paragraph whose article slug is ``slug``.

        Validation ids and test-split ids are both accepted. A slug that is
        not a stored title returns nothing.
        """
        if not hasattr(self.db, "conn"):
            return None
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
            return None
        document_ids = [f"wikitext2-{slug}-p0001", f"wikitext2test-{slug}-p0001"]
        with self.db.conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT document_id, chunk_text, tensor_1024d
                FROM psm_document_embeddings
                WHERE document_id = ANY(%s)
                ORDER BY document_id
                LIMIT 1
                """,
                (document_ids,),
            )
            row = cursor.fetchone()
        if row is None:
            return None
        hit = _chunk_row(row)
        hit["final_score"] = 1.0
        return hit

    def save_chunks(self, chunks: list[tuple[str, str]], *, replace_prefix: str | None = None,
                    timestamp: int | None = None) -> int:
        """Encode chunk_text with VectorPrism and store the 1024-d rows.

        ``replace_prefix`` deletes previous rows for that source before insert,
        so a second training run replaces the old chunks instead of leaving them.
        """
        if replace_prefix:
            if not hasattr(self.db, "conn"):
                raise ValueError("replacing a source requires the pgvector backend")
            predicate, parameter = _prefix_predicate(replace_prefix)
            with self.db.conn.cursor() as cursor:
                cursor.execute(
                    f"DELETE FROM psm_document_embeddings WHERE {predicate}",
                    (parameter,),
                )
        if not chunks:
            return 0
        documents = [
            IngestDocument(document_id=document_id, chunk_text=chunk_text, timestamp=timestamp)
            for document_id, chunk_text in chunks
        ]
        return self.pipeline.upsert_documents(documents, batch_size=32)

    def save_catalog_chunks(self, chunks: list[tuple[str, str]], *, replace_prefix: str | None = None,
                            encoder_workers: int = 1):
        """Store freshly encoded tensors and return those same tensors in source order."""
        from cpu_llm.word_taxonomy import write_stamped_tensor

        if type(encoder_workers) is not int or not 1 <= encoder_workers <= 4:
            raise ValueError("encoder_workers must be an integer from 1 to 4")
        conn = getattr(self.db, "conn", None)
        vectors = []
        executor = ThreadPoolExecutor(max_workers=encoder_workers) if encoder_workers > 1 else nullcontext()
        with conn.transaction() if conn is not None else nullcontext(), executor as pool:
            if replace_prefix:
                self.save_chunks([], replace_prefix=replace_prefix)
            # Encode in length order: a batch is padded to its longest text, so mixing a long chunk with short ones
            # makes the encoder pay for padding (one 32-chunk batch took 3.7 s or 10.3 s depending on the mix).
            # Each text's vector does not depend on its batch; rows are written and returned in source order.
            order = sorted(range(len(chunks)), key=lambda i: (len(chunks[i][1]), i))
            encoded_at: dict = {}
            window_size = 32 * encoder_workers
            for start in range(0, len(order), window_size):
                batches = [order[offset:min(offset + 32, len(order))]
                           for offset in range(start, min(start + window_size, len(order)), 32)]
                texts = [[chunks[i][1] for i in batch] for batch in batches]
                encodings = (pool.map(self.pipeline.encode_texts, texts) if pool is not None
                             else map(self.pipeline.encode_texts, texts))
                for batch, encoded in zip(batches, encodings, strict=True):
                    for i, tensor in zip(batch, encoded, strict=True):
                        encoded_at[i] = tensor
            for i, (document_id, text) in enumerate(chunks):
                write_stamped_tensor(self.db, document_id, text, encoded_at[i])
                vectors.append(encoded_at[i])
        return vectors

    def save_version(self, document_id: str, text: str, timestamp: int) -> int:
        """Use the correction's valid-from time for its new vector interval."""
        return self.save_chunks([(document_id, text)], timestamp=int(timestamp))

    def delete_prefix(self, prefix: str) -> int:
        """Delete stored rows whose document id starts with ``prefix``.

        ``prefix`` is the ingest id prefix, such as ``notes-p``. The match is
        that prefix plus a paragraph number of at least four digits, and an optional
        correction version. A prefix that is not that shape is refused before
        the database is touched.
        """
        from cpu_llm.source_ids import is_source_prefix

        if not is_source_prefix(prefix):
            raise ValueError("source prefix must look like a document id prefix ending in -p")
        if not hasattr(self.db, "conn"):
            raise ValueError("deleting a source requires the pgvector backend")
        predicate, parameter = _prefix_predicate(prefix)
        with self.db.conn.cursor() as cursor:
            cursor.execute(
                f"DELETE FROM psm_document_embeddings WHERE {predicate}",
                (parameter,),
            )
            deleted = cursor.rowcount
        return int(deleted or 0)


def ensure_namespace_vectors(index: VectorPrismIndex, namespace: str) -> None:
    """Copy the vector table into ``ns_<namespace>`` when it is not there yet.

    ``search_path`` lists the tenant schema first and ``public`` second. An
    unqualified ``CREATE TABLE IF NOT EXISTS`` finds the public table and
    does not make a tenant table. Inserts would then land in ``public`` and
    both tenants would read one index. This creates the tenant table from
    the public table's shape so later reads and writes stay in the tenant schema.
    """
    schema = f"ns_{namespace}"
    with index.db.conn.cursor() as cursor:
        cursor.execute(
            """
            SELECT 1 FROM information_schema.tables
            WHERE table_schema = %s AND table_name = 'psm_document_embeddings'
            """,
            (schema,),
        )
        if cursor.fetchone():
            return
        cursor.execute(
            f'CREATE TABLE "{schema}".psm_document_embeddings '
            "(LIKE public.psm_document_embeddings INCLUDING ALL)"
        )
    index.db.conn.commit()


def _as_of(index: VectorPrismIndex, as_of: int | None) -> int | None:
    if as_of is not None:
        return int(as_of)
    # Validity is persistent storage state. A restarted index must not expose
    # retired versions just because it did not perform the original correction.
    return int(time.time())


def _allowed_clause(allowed: frozenset[str]) -> tuple[str, list[object]]:
    """A bound predicate for document ids. It belongs in WHERE, before LIMIT."""
    from cpu_llm.source_ids import is_source_prefix, postgres_id_pattern

    exact: list[str] = []
    patterns: list[str] = []
    for item in sorted(allowed):
        if is_source_prefix(item):
            patterns.append(postgres_id_pattern(item))
        elif re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", item):
            exact.append(item)
        else:
            raise ValueError("an allowed source must be a document id or an id prefix ending in -p")
    parts: list[str] = []
    params: list[object] = []
    if exact:
        parts.append("document_id = ANY(%s)")
        params.append(exact)
    for pattern in patterns:
        parts.append("document_id ~ %s")
        params.append(pattern)
    if not parts:
        raise ValueError("an allowed source must be a document id or an id prefix ending in -p")
    return "(" + " OR ".join(parts) + ")", params


def _row_in_scope(document_id: str, allowed: frozenset[str]) -> bool:
    from cpu_llm.access import source_allowed

    return source_allowed(document_id, allowed)


def _prefix_predicate(prefix: str) -> tuple[str, str]:
    """SQL predicate and bound value for rows belonging to ``prefix``."""
    from cpu_llm.source_ids import is_source_prefix, postgres_id_pattern

    if is_source_prefix(prefix):
        return "document_id ~ %s", postgres_id_pattern(prefix)
    return "document_id LIKE %s ESCAPE '\\'", _like_prefix(prefix)


def _like_prefix(stem: str) -> str:
    escaped = stem.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return escaped + "%"


def _chunk_row(row) -> dict:
    return {
        "document_id": row[0],
        "chunk_text": row[1],
        "tensor_1024d": _as_float32_vector(row[2]),
    }


def _widen_dense_beam(db) -> None:
    """Ask HNSW to visit enough dense neighbors to return the true one.

    The default beam omitted a stored paragraph whose dense core was the
    nearest match. Only that core is a trained channel, so the beam has to
    be wide enough for the later dense ordering to see it.
    """
    conn = getattr(db, "conn", None)
    if conn is None:
        return
    with conn.cursor() as cursor:
        cursor.execute("SET hnsw.ef_search = 400")


def _channel_on(flags, name: str) -> bool:
    if isinstance(flags, dict):
        return bool(flags.get(name))
    return bool(getattr(flags, name, False))


def _order_by_dense_core(hits: list, query) -> list:
    """Rank by the trained dense core. Untrained channel slices do not vote."""
    query_vector = np.asarray(query, dtype=np.float64).reshape(-1)
    dense = PSMTensorContract.DENSE_CORE
    query_slice = query_vector[dense.start : dense.end]
    query_norm = float(np.linalg.norm(query_slice)) or 1.0

    def score(hit) -> float:
        tensor = hit.get("tensor_1024d")
        if tensor is None:
            return 0.0
        vector = np.asarray(tensor, dtype=np.float64).reshape(-1)
        if vector.size < dense.end:
            return 0.0
        part = vector[dense.start : dense.end]
        part_norm = float(np.linalg.norm(part)) or 1.0
        value = float(np.dot(part, query_slice) / (part_norm * query_norm))
        return value if np.isfinite(value) else 0.0

    return sorted(hits, key=score, reverse=True)


def _enable_pgvector(dsn: str) -> None:
    """Install pgvector in ``public`` before a tenant schema can claim it.

    An unqualified ``CREATE EXTENSION`` uses the first schema on
    ``search_path``. The first namespaced appliance would otherwise install
    ``vector`` into ``ns_<tenant>``, and later tenants could not see the type.
    """
    import psycopg

    with psycopg.connect(dsn, autocommit=True) as conn:
        conn.execute("SET search_path TO public")
        found = conn.execute(
            """
            SELECT n.nspname
            FROM pg_extension AS e
            JOIN pg_namespace AS n ON n.oid = e.extnamespace
            WHERE e.extname = 'vector'
            """
        ).fetchone()
        if found is None:
            conn.execute("CREATE EXTENSION vector SCHEMA public")
        elif found[0] != "public":
            # IF NOT EXISTS leaves an extension that an older tenant schema
            # already installed. The type has to live in public.
            conn.execute("ALTER EXTENSION vector SET SCHEMA public")

