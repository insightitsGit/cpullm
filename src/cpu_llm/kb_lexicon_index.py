"""Optional derived scoped lexical postings in the existing knowledge graph.

No independent store or semantic admission. Index keys are exact observed
words/action lemmas; every result must be hydrated and hash-checked.
"""
import os
import re
import sqlite3

from cpu_llm.access import source_allowed

FLAG="CPU_LLM_KB_LEXICON_INDEX"
_STOP=set("the this that these those which what when where who whom whose why how did does can could should would will must may might have has had are was were been being and or not if then only for from with into about your their our its you she him her they them his also".split())
_TOKEN=re.compile(r"[A-Za-z][A-Za-z0-9'-]{2,63}")

def enabled():
    return os.getenv(FLAG)=="1"

def terms(text):
    return list(dict.fromkeys(m[0].casefold() for m in _TOKEN.finditer(text)
                              if m[0].casefold() not in _STOP))[:16]

def ensure(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS foundation_kb_lexicon (
        term TEXT NOT NULL, document_id TEXT NOT NULL REFERENCES foundation_documents(document_id) ON DELETE CASCADE,
        source_sha256 TEXT NOT NULL, foundation_release TEXT NOT NULL, model_version TEXT,
        PRIMARY KEY(term,document_id))""")
    conn.execute("CREATE INDEX IF NOT EXISTS foundation_kb_lexicon_doc ON foundation_kb_lexicon(document_id)")

def insert(conn,doc,graph,release,model):
    obs=graph.get("kb_lexicon") or {}
    if not obs or obs.get("source_sha256")!=graph.get("source_sha256"):return
    keys={r["key"] for r in obs.get("terms",[]) if _TOKEN.fullmatch(r["key"]) and r["key"] not in _STOP}
    keys.update(a["lemma"] for a in obs.get("actions",[]) if _TOKEN.fullmatch(a["lemma"]) and a["lemma"] not in _STOP)
    conn.executemany("INSERT INTO foundation_kb_lexicon VALUES (?,?,?,?,?)",
                     [(term,doc,graph["source_sha256"],release,model) for term in sorted(keys)])

def lookup(conn,query,*,allowed,release,model,limit=4):
    keys=terms(query)
    if not keys or (allowed is not None and not allowed) or limit<=0:return []
    conn.create_function("sun_source_allowed",1,lambda doc:int(source_allowed(doc,allowed)),deterministic=True)
    # Bound even very frequent postings, without returning partial ACL counts.
    calls=0
    def progress():
        nonlocal calls
        calls+=1
        return int(calls>=200)
    conn.set_progress_handler(progress,1000)
    try:
        marks=",".join("?" for _ in keys)
        rows=conn.execute(f"""SELECT document_id,source_sha256,COUNT(*) AS matches
            FROM foundation_kb_lexicon WHERE term IN ({marks}) AND foundation_release=?
            AND model_version IS ? AND sun_source_allowed(document_id)=1
            GROUP BY document_id,source_sha256 ORDER BY matches DESC,document_id,source_sha256
            LIMIT ?""",(*keys,release,model,min(limit,4))).fetchall()
        return [dict(document_id=doc,source_sha256=digest,matched_terms=n) for doc,digest,n in rows
                if source_allowed(doc,allowed)]
    except sqlite3.OperationalError as error:
        if "no such table" in str(error) or "interrupted" in str(error):return []
        raise
    finally:
        conn.set_progress_handler(None,0)
