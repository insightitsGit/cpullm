import hashlib
from cpu_llm.predicate_clause_verify import verify_clause

def test_embedded():
    def check(body,subject="Norman Jewison",relation="directed"):
        rows=[dict(document_id="a",chunk_text=body)]
        c=dict(subject=subject,relation=relation,object="Moonstruck",source=dict(document_id="a",start=0,end=len(body),text=body,sha256=hashlib.sha256(body.encode()).hexdigest()))
        return verify_clause(c,rows)
    body="Moonstruck is a 1987 American romantic comedy film directed by Norman Jewison and written by John Patrick Shanley."
    assert check(body)
    assert check(body,"John Patrick Shanley","authored")
    assert not check(body,"John Patrick Shanley")
    assert not check(body.replace("directed","not directed"))
    assert not check(body.replace("is a","is a proposed"))
