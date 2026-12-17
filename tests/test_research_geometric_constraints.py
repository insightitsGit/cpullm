import pytest
from cpu_llm.research_geometric_constraints import evaluate_geometry,verify_geometric

def q(op,a,b,n=2): return evaluate_geometry(op,a,b,"local","m",n)
def test_lines():
    a=[[0,0],[2,2]]
    b=[[0,1],[2,0]]
    r=q("line_intersection",a,b)
    assert r["result"]=={"kind":"point","point":["2/3","2/3"]}
    assert verify_geometric(r)
    assert q("parallel",a,[[1,0],[3,2]])["result"]["value"]
    assert q("perpendicular",a,[[0,0],[1,-1]])["result"]["value"]
    assert q("line_intersection",a,[[1,1],[3,3]])["result"]["kind"]=="coincident"
    assert q("line_intersection",a,[[1,0],[3,2]])["result"]["kind"]=="parallel_disjoint"
    with pytest.raises(ValueError): q("parallel",[[0,0],[0,0]],b)

def test_boxes():
    a=[[0,0,0],[3,3,3]]
    assert q("box_contains",a,[[1,1,1],[2,2,2]],3)["result"]["value"]
    assert q("box_intersects",a,[[3,3,3],[4,4,4]],3)["result"]["value"]
    assert not q("box_intersects",a,[[4,4,4],[5,5,5]],3)["result"]["value"]
    assert not q("box_contains",a,[[2,2,2],[4,4,4]],3)["result"]["value"]
