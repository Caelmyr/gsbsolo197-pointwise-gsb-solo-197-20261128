import sys
sys.path.insert(0,'/workspace/.scratch')
from nets import DIRS, fold

def translate(p):
    mx=min(x for x,y in p); my=min(y for x,y in p)
    return frozenset((x-mx,y-my) for x,y in p)
def dihedral(p):
    outs=set()
    for _ in range(4):
        outs.add(translate(p)); outs.add(translate(frozenset((-x,y) for x,y in p)))
        p=frozenset((-y,x) for x,y in p)
    return outs
def grow(n):
    shapes={frozenset({(0,0)})}
    for _ in range(n-1):
        nxt=set()
        for s in shapes:
            for x,y in s:
                for dx,dy in DIRS:
                    q=(x+dx,y+dy)
                    if q not in s: nxt.add(translate(s|{q}))
        shapes=nxt
    return shapes
def add(a,b): return tuple(x+y for x,y in zip(a,b))
def sub(a,b): return tuple(x-y for x,y in zip(a,b))
def half(a): return tuple(x/2 for x in a)

def true_cube(poly):
    start=next(iter(sorted(poly)))
    fr={start:((0,0,1),(1,0,0),(0,1,0))}; ctr={start:(0,0,1)}; st=[start]
    while st:
        cur=st.pop()
        for d in DIRS:
            nb=(cur[0]+d[0],cur[1]+d[1])
            if nb in poly and nb not in fr:
                fr[nb]=fold(fr[cur],d)
                ctr[nb]=add(ctr[cur], sub(fr[nb][0],fr[cur][0]))
                st.append(nb)
    EXP={(1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1)}
    return set(ctr.values())==EXP and len({v[0] for v in fr.values()})==6

orbits=set()
for p in grow(6):
    if true_cube(p): orbits.add(next(iter(dihedral(p))))
print("free cube nets via full geometric closure (expect 11):", len(orbits))
for name,poly in [("P1",frozenset({(0,1),(1,1),(2,0),(2,1),(2,2),(3,1)})),
                  ("P2",frozenset({(0,1),(1,1),(2,0),(2,1),(2,2),(3,0)}))]:
    print(name,"closed cube:",true_cube(poly))
