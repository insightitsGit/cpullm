import sqlite3
import unittest
from hashlib import sha256
from cpu_llm.kb_lexicon import observe
from cpu_llm.kb_lexicon_index import ensure,insert,lookup
from cpu_llm.semantic_relation_grounding import build
from cpu_llm.semantic_query_graph import prompt_graph,source_graph

class GroundingTests(unittest.TestCase):
    def test_role_first_not_bag_of_words(self):
        q="Does the alloy cause the deformation?"
        texts=["The alloy causes cracking.","The deformation causes the alloy.","The alloy supports deformation."]
        rows=[dict(document_id=f"public-p{i:04d}",chunk_text=t) for i,t in enumerate(texts,1)]
        stored=[dict(source_graph(r["chunk_text"]),document_id=r["document_id"]) for r in rows]
        result=build(q,"",prompt_graph(q,None),stored,rows,scope={"public-p"})
        self.assertEqual([x["document_id"] for x in result["candidates"]],["public-p0001"])
        self.assertEqual(result["candidates"][0]["exact_roles"],["subject"])
        self.assertTrue(result["search_targets"])
        self.assertFalse(result["reasoning_admission"])
        self.assertNotIn("cracking",result["search_targets"][0]["query"])
        self.assertEqual(build(q,"",prompt_graph(q,None),stored,rows,scope={"secret-p"})["candidates"],[])
        rows[0]["chunk_text"]="Changed"
        self.assertEqual(build(q,"",prompt_graph(q,None),stored,rows,scope={"public-p"})["candidates"],[])

    def test_postings_scope_and_lifecycle(self):
        conn=sqlite3.connect(":memory:")
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("CREATE TABLE foundation_documents(document_id TEXT PRIMARY KEY,payload TEXT NOT NULL)")
        ensure(conn)
        for doc,txt in (("public-p0001","Annealing alloy"),("private-p0001","Annealing alloy"),("public-p0002","Annealing copper")):
            conn.execute("INSERT INTO foundation_documents VALUES (?,?)",(doc,"{}"))
            g=dict(source_sha256=sha256(txt.encode()).hexdigest(),kb_lexicon=observe(txt,[]))
            insert(conn,doc,g,"v1","m1")
        def search(scope={"public-p"},release="v1"):
            return lookup(conn,"annealing alloy",allowed=scope,release=release,model="m1")
        self.assertEqual([x["document_id"] for x in search()],["public-p0001","public-p0002"])
        self.assertEqual(search(set()),[])
        self.assertEqual(search(release="new"),[])
        conn.execute("DELETE FROM foundation_documents WHERE document_id='public-p0001'")
        self.assertEqual([x["document_id"] for x in search()],["public-p0002"])
        self.assertEqual(search({"public-p0001"}),[])
        conn.close()
