"""Experimental SQLite metric fact store; caller supplies authorized tenant."""
import sqlite3,json
from cpu_llm.research_metric_spatial import metric_deduce
from cpu_llm.research_spatial_verifier import verify_metric_certificate

class SpatialMemory:
    def __init__(self,path,tenant):
        if not isinstance(tenant,str) or not tenant.strip(): raise ValueError("Tenant required")
        self.tenant=tenant
        self.db=sqlite3.connect(path)
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS spatial_facts(tenant TEXT,id TEXT,frame TEXT,axis TEXT,unit TEXT,payload TEXT,PRIMARY KEY(tenant,id));
        CREATE INDEX IF NOT EXISTS spatial_lookup ON spatial_facts(tenant,frame,axis,unit);
        CREATE TABLE IF NOT EXISTS spatial_revisions(tenant TEXT PRIMARY KEY,revision INTEGER NOT NULL);
        """)
    def bump(self):
        self.db.execute("INSERT INTO spatial_revisions VALUES(?,1) ON CONFLICT(tenant) DO UPDATE SET revision=revision+1",(self.tenant,))
    def put(self,fact):
        metric_deduce([fact],fact["subject"],fact["object"],fact["axis"],fact["frame"],fact["unit"])
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO spatial_facts VALUES(?,?,?,?,?,?)",(self.tenant,fact["id"],fact["frame"],fact["axis"],fact["unit"],json.dumps(fact,sort_keys=True)))
            self.bump()
    def delete(self,id):
        with self.db:
            self.db.execute("DELETE FROM spatial_facts WHERE tenant=? AND id=?",(self.tenant,id))
            self.bump()
    def query(self,subject,object_,axis,frame,unit,scope=None):
        self.db.execute("BEGIN")
        try:
            revision=self.db.execute("SELECT revision FROM spatial_revisions WHERE tenant=?",(self.tenant,)).fetchone()
            rows=self.db.execute("SELECT id,payload FROM spatial_facts WHERE tenant=? AND frame=? AND axis=? AND unit=? ORDER BY id",(self.tenant,frame,axis,unit))
            allowed=None if scope is None else set(scope)
            facts=[]
            for i,payload in rows:
                if allowed is not None and i not in allowed: continue
                facts.append(json.loads(payload))
                if len(facts)>10000: raise ValueError("Fact budget exceeded")
            result=metric_deduce(facts,subject,object_,axis,frame,unit)
            return dict(revision=revision[0] if revision else 0,receipt=result,certificate_verified=verify_metric_certificate(result,facts),selected_ids=[f["id"] for f in facts])
        finally: self.db.rollback()
    def close(self): self.db.close()
