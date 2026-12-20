"""Scoped derived postings in the existing knowledge graph transaction."""
import json
import sqlite3
from cpu_llm.access import source_allowed
from cpu_llm.semantic_blueprint import SCHEMA,MAX_LOOKUP,enabled,taxonomy,digest,_terms


def ensure(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS foundation_blueprint_occurrences (
        occurrence_id TEXT NOT NULL, document_id TEXT NOT NULL REFERENCES foundation_documents(document_id) ON DELETE CASCADE,
        signature TEXT NOT NULL, blueprint_id TEXT NOT NULL, source_sha256 TEXT NOT NULL,
        foundation_release TEXT NOT NULL, taxonomy_release TEXT NOT NULL, model_version TEXT,
        term_hashes TEXT NOT NULL, payload TEXT NOT NULL,
        PRIMARY KEY(document_id,occurrence_id))""")
    conn.execute("""CREATE INDEX IF NOT EXISTS foundation_blueprint_signature
        ON foundation_blueprint_occurrences(signature,foundation_release,taxonomy_release,model_version,document_id)""")


def insert(conn,doc,graph,release,model):
    p=graph.get("semantic_blueprint") or {};_,version=taxonomy()
    if (p.get("schema")!=SCHEMA or p.get("source_sha256")!=graph.get("source_sha256")
        or p.get("foundation_release")!=release or p.get("taxonomy_release")!=version):return
    for r in p["occurrences"]:
        # Full original bindings persist in the scoped graph; lookup uses only
        # hashed literal terms and shape keys. Never share prompt postings.
        if r["origin"]!="source_candidate" or r.get("reasoning_admission") is not False:continue
        conn.execute("""INSERT INTO foundation_blueprint_occurrences VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (r["occurrence_id"],doc,r["signature"],r["blueprint_id"],p["source_sha256"],release,version,model,
             json.dumps([digest(t) for t in _terms(r)]),json.dumps(r,sort_keys=True,ensure_ascii=False)))


def lookup(conn,target,*,allowed,release,model,limit=MAX_LOOKUP):
    if not target or target.get("kind")!="semantic_blueprint_lookup" or target.get("reasoning_admission") is not False:return []
    signature=target.get("signature");terms=target.get("terms",[])
    if not isinstance(signature,str) or len(signature)!=64 or not isinstance(terms,list) or not 1<=len(terms)<=8 or any(not isinstance(t,str) or len(t)>120 for t in terms):return []
    if allowed is not None and not allowed or limit<=0:return []
    _,version=taxonomy();wanted={digest(t) for t in terms}
    # Scope and exact literal agreement BEFORE limit; a generic type match
    # alone cannot outrank an exact match in a large KB.
    conn.create_function("sun_blueprint_allowed",1,lambda doc:int(source_allowed(doc,allowed)),deterministic=True)
    conn.create_function("sun_blueprint_terms",1,lambda raw:len(wanted.intersection(json.loads(raw))),deterministic=True)
    calls=0
    def progress():
        nonlocal calls
        calls+=1
        return int(calls>=200)
    conn.set_progress_handler(progress,1000)
    try:
        rows=conn.execute("""SELECT document_id,source_sha256,MAX(sun_blueprint_terms(term_hashes)) AS score
            FROM foundation_blueprint_occurrences
            WHERE signature=? AND foundation_release=? AND taxonomy_release=? AND model_version IS ?
            AND sun_blueprint_allowed(document_id)=1 GROUP BY document_id,source_sha256
            HAVING score>0 ORDER BY score DESC,document_id,source_sha256 LIMIT ?""",
            (signature,release,version,model,min(limit,MAX_LOOKUP))).fetchall()
        return [dict(document_id=doc,source_sha256=h,exact_surface_matches=score,reasoning_admission=False)
                for doc,h,score in rows if source_allowed(doc,allowed)]
    except sqlite3.OperationalError as e:
        if "no such table" in str(e) or "interrupted" in str(e):return []
        raise
    finally:conn.set_progress_handler(None,0)
