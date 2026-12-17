"""Research PrismCortex storage-profile adapter.

Indexed generic data lookup only: no parsing, rationale, confidence upgrades
or execution of formulas. The packaged seed is public and immutable. Build
an indexed SQLite snapshot once in memory; freeze queries after loading.
Can be upstreamed to PrismCortex without moving semantic policy there.
"""
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from threading import RLock


class FoundationStore:
    def __init__(self, path):
        raw = Path(path).read_bytes()
        data = json.loads(raw)
        if data.get("schema") != "semantic-foundation-v1":
            raise ValueError("Unsupported foundation schema")
        self.release = data["release"] + ":" + sha256(raw).hexdigest()
        self._lock = RLock()
        self._db = sqlite3.connect(":memory:", check_same_thread=False)
        self._db.executescript("""
        CREATE TABLE concepts(id TEXT PRIMARY KEY,payload TEXT NOT NULL);
        CREATE TABLE aliases(alias TEXT, concept TEXT REFERENCES concepts(id), PRIMARY KEY(alias,concept));
        CREATE TABLE predicates(id TEXT PRIMARY KEY,payload TEXT NOT NULL);
        CREATE TABLE predicate_alias(alias TEXT,predicate TEXT REFERENCES predicates(id),PRIMARY KEY(alias,predicate));
        CREATE TABLE edges(subject TEXT,predicate TEXT,object TEXT,payload TEXT,PRIMARY KEY(subject,predicate,object));
        CREATE INDEX edges_object ON edges(object,predicate);
        CREATE TABLE rules(id TEXT PRIMARY KEY,payload TEXT NOT NULL);
        CREATE TABLE rule_concepts(concept TEXT,rule TEXT,PRIMARY KEY(concept,rule));
        """)
        concepts = {c["id"] for c in data["concepts"]}
        predicates = {p["id"] for p in data["predicates"]}
        with self._db:
            for c in data["concepts"]:
                self._db.execute("INSERT INTO concepts VALUES (?,?)",(c["id"],json.dumps(c)))
                self._db.executemany("INSERT INTO aliases VALUES (?,?)",[(a.casefold(),c["id"]) for a in c["aliases"]])
            for p in data["predicates"]:
                self._db.execute("INSERT INTO predicates VALUES (?,?)",(p["id"],json.dumps(p)))
                self._db.executemany("INSERT INTO predicate_alias VALUES (?,?)",[(a.casefold(),p["id"]) for a in p["aliases"]])
            for e in data["edges"]:
                if e["subject"] not in concepts or e["object"] not in concepts or e["predicate"] not in predicates:
                    raise ValueError("Unresolved foundation edge")
                self._db.execute("INSERT INTO edges VALUES (?,?,?,?)",(e["subject"],e["predicate"],e["object"],json.dumps(e)))
            for r in data["rules"]:
                if not set(r["concepts"]) <= concepts or r["status"] != "draft_rule":
                    raise ValueError("Invalid pilot rule")
                self._db.execute("INSERT INTO rules VALUES (?,?)",(r["id"],json.dumps(r)))
                self._db.executemany("INSERT INTO rule_concepts VALUES (?,?)",[(c,r["id"]) for c in r["concepts"]])
        self._db.execute("PRAGMA query_only=ON")

    def _records(self, sql, args):
        with self._lock:
            return tuple(json.loads(row[0]) for row in self._db.execute(sql,args))

    def senses(self, alias, limit=8):
        return self._records("SELECT c.payload FROM aliases a JOIN concepts c ON c.id=a.concept WHERE a.alias=? ORDER BY c.id LIMIT ?",(alias.casefold(),min(max(limit,0),16)))

    def predicate_types(self, alias, limit=8):
        return self._records("SELECT p.payload FROM predicate_alias a JOIN predicates p ON p.id=a.predicate WHERE a.alias=? ORDER BY p.id LIMIT ?",(alias.casefold(),min(max(limit,0),16)))

    def predicate(self, name):
        rows = self._records("SELECT payload FROM predicates WHERE id=?",(name,))
        return rows[0] if rows else None

    def neighbors(self, concept, limit=16):
        return self._records("SELECT payload FROM edges WHERE subject=? OR object=? ORDER BY subject,predicate,object LIMIT ?",(concept,concept,min(max(limit,0),16)))

    def rule_candidates(self, concepts, limit=8):
        ids = sorted(set(concepts))[:32]
        if not ids:
            return ()
        markers = ",".join("?" for _ in ids)
        return self._records(f"SELECT DISTINCT r.payload FROM rule_concepts c JOIN rules r ON r.id=c.rule WHERE c.concept IN ({markers}) ORDER BY r.id LIMIT ?",(*ids,min(max(limit,0),16)))


@lru_cache(maxsize=1)
def bundled_foundation():
    return FoundationStore(Path(__file__).parent / "data" / "semantic_foundation.json")
