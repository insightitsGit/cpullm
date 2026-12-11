"""Experimental SQLite relational memory; not a production authorization boundary."""
import sqlite3
from collections import deque
from cpu_llm.inference import PreparedInference, _family
from cpu_llm.access import source_allowed

class RelationalMemory:
    def __init__(self, path, tenant):
        if not isinstance(tenant,str) or not tenant:
            raise ValueError("tenant required")
        self.tenant=tenant
        self.db=sqlite3.connect(path)
        self.db.executescript("""
        PRAGMA foreign_keys=ON;
        CREATE TABLE IF NOT EXISTS sources(
            tenant TEXT, id TEXT, text TEXT NOT NULL, PRIMARY KEY(tenant,id));
        CREATE TABLE IF NOT EXISTS edges(
            tenant TEXT, id TEXT, subject TEXT, relation TEXT, object TEXT, negative INTEGER,
            FOREIGN KEY(tenant,id) REFERENCES sources(tenant,id) ON DELETE CASCADE);
        CREATE INDEX IF NOT EXISTS edge_subject ON edges(tenant,subject,relation);
        CREATE INDEX IF NOT EXISTS edge_object ON edges(tenant,object,relation);
        CREATE INDEX IF NOT EXISTS edge_source ON edges(tenant,id);
        CREATE TABLE IF NOT EXISTS revisions(tenant TEXT PRIMARY KEY, version INTEGER NOT NULL);
        """)
    def close(self):
        self.db.close()
    def _bump(self):
        self.db.execute("INSERT INTO revisions VALUES(?,1) ON CONFLICT(tenant) DO UPDATE SET version=version+1",(self.tenant,))
    def put(self, document_id, text):
        facts=PreparedInference([dict(document_id=document_id,chunk_text=text)]).facts
        with self.db:
            self.db.execute("DELETE FROM sources WHERE tenant=? AND id=?",(self.tenant,document_id))
            self.db.execute("INSERT INTO sources VALUES(?,?,?)",(self.tenant,document_id,text))
            self.db.executemany("INSERT INTO edges VALUES(?,?,?,?,?,?)",[(self.tenant,document_id,f["subject"],f["relation"],f["object"],int(f["negative"])) for f in facts])
            self._bump()
    def delete(self, document_id):
        with self.db:
            self.db.execute("DELETE FROM sources WHERE tenant=? AND id=?",(self.tenant,document_id))
            self._bump()
    def query(self, request, *, scope=None):
        self.db.execute("BEGIN")
        try:
            revision=self.db.execute("SELECT version FROM revisions WHERE tenant=?",(self.tenant,)).fetchone()
            version=revision[0] if revision else 0
            family=sorted(_family(request.relation))
            marks=",".join("?" for _ in family)
            queue=deque([request.subject,request.object])
            seen=set()
            ids=set()
            examined=0
            while queue:
                node=queue.popleft()
                if node in seen: continue
                seen.add(node)
                if len(seen)>10000: raise ValueError("node budget exceeded")
                for field in ("subject","object"):
                    sql=f"SELECT id,subject,object FROM edges WHERE tenant=? AND {field}=? AND relation IN ({marks})"
                    for identifier,s,o in self.db.execute(sql,(self.tenant,node,*family)):
                        if not source_allowed(identifier,scope): continue
                        examined+=1
                        if examined>100000: raise ValueError("edge budget exceeded")
                        ids.add(identifier)
                        for endpoint in (s,o):
                            if endpoint not in seen: queue.append(endpoint)
            rows=[]
            chars=0
            for identifier in sorted(ids):
                text=self.db.execute("SELECT text FROM sources WHERE tenant=? AND id=?",(self.tenant,identifier)).fetchone()[0]
                chars+=len(text)
                if chars>8000000 or len(rows)>=10000: raise ValueError("source budget exceeded")
                rows.append(dict(document_id=identifier,chunk_text=text))
            receipt=PreparedInference(rows,scope=scope,snapshot={"revision":version}).deduce(request)
            return dict(result=receipt,selected_ids=sorted(ids),revision=version,examined_edges=examined,evidence_scope="persistent_connected_subset")
        finally:
            self.db.rollback()
