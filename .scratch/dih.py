import sys
sys.path.insert(0,'/workspace/.scratch')
def translate(p):
    mx=min(x for x,y in p); my=min(y for x,y in p)
    return frozenset((x-mx,y-my) for x,y in p)
def dihedral(p0):
    outs=set(); p=frozenset(p0)
    for _ in range(4):
        outs.add(translate(p)); outs.add(translate(frozenset((-x,y) for x,y in p)))
        p=frozenset((-y,x) for x,y in p)
    return outs
pa=frozenset({(0,1),(1,2),(2,1),(3,1),(1,1),(2,0)})
pb=frozenset({(0,1),(2,1),(3,1),(1,1),(2,2),(1,0)})
da,db=dihedral(pa),dihedral(pb)
print("orbit sizes", len(da), len(db))
print("equal orbits:", da==db, "| intersection size:", len(da&db))
print("pb in da:", pb in da, "| pa in db:", pa in db)
for s in sorted(da&db): print("  shared:", sorted(s))
