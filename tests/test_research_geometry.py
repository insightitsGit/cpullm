from cpu_llm.research_geometry import geometry_deduce,verify_geometry

def fact(i,axis,delta,a="B",b="A"):
    return dict(id=str(i),axis=axis,delta=delta,subject=a,object=b,frame="cartesian",unit="m")

def test_geometry():
    facts=[fact(1,"x",3),fact(2,"y",4)]
    def query(d=2): return geometry_deduce(facts,"B","A","cartesian","m",d)
    r=query()
    assert r["coordinates"]=={"x":"3","y":"4"}
    assert r["distance_squared"]=="25" and r["distance_exact"]=="5"
    assert verify_geometry(r,facts)
    assert r==geometry_deduce(list(reversed(facts)),"B","A","cartesian","m",2)
    assert query(3)["verdict"]=="INSUFFICIENT_SUPPORT"
    facts.append(fact(3,"z",12))
    assert query(3)["distance_exact"]=="13"
    facts.append(fact(4,"x",4))
    assert query()["verdict"]=="CONFLICT"
    assert not verify_geometry(r,facts)

def test_irrational_distance():
    facts=[fact(1,"x",1),fact(2,"y",1)]
    r=geometry_deduce(facts,"B","A","cartesian","m",2)
    assert r["distance_exact"]=="sqrt(2)"
    assert r["distance_squared"]=="2"
