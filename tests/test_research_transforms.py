import pytest
from cpu_llm.research_transforms import transform_point,verify_transform

def fact(i,a,b,r,t,unit="m"):
    return dict(id=str(i),source=a,target=b,rotation=r,translation=t,unit=unit)

def test_transforms():
    identity=[[1,0],[0,1]]
    facts=[fact(1,"A","B",[[0,-1],[1,0]],[2,3]),fact(2,"B","C",identity,[4,5])]
    r=transform_point(facts,[1,0],"A","C","m")
    assert r["point"]==["6","9"]
    assert verify_transform(r,facts)
    assert r==transform_point(list(reversed(facts)),[1,0],"A","C","m")
    assert transform_point(facts,[6,9],"C","A","m")["point"]==["1","0"]
    assert transform_point(facts,[1,0],"A","C","cm")["verdict"]=="INSUFFICIENT_SUPPORT"
    facts.append(fact(3,"A","C",identity,[0,0]))
    assert transform_point(facts,[1,0],"A","C","m")["verdict"]=="CONFLICT"

def test_rational_and_3d():
    facts=[fact(1,"A","B",[["3/5","-4/5",0],["4/5","3/5",0],[0,0,1]],[0,0,2])]
    assert transform_point(facts,[5,0,1],"A","B","m")["point"]==["3","4","3"]
    with pytest.raises(ValueError):
        transform_point([fact(1,"A","B",[[2,0],[0,1]],[0,0])],[1,0],"A","B","m")
    with pytest.raises(ValueError):
        transform_point([fact(1,"A","B",[[-1,0],[0,1]],[0,0])],[1,0],"A","B","m")
