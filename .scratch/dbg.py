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
def folds(poly):
    start=next(iter(poly)); fr={start:((0,0,1),(1,0,0),(0,1,0))}; st=[start]
    while st:
        cur=st.pop()
        for d in DIRS:
            nb=(cur[0]+d[0],cur[1]+d[1])
            if nb in poly and nb not in fr: fr[nb]=fold(fr[cur],d); st.append(nb)
    return fr

orbits={}
for p in grow(6):
    fr=folds(p)
    if len({v[0] for v in fr.values()})==6:
        key=next(iter(dihedral(p)))
        orbits.setdefault(key,[]).append(p)
print("orbits:",len(orbits))
for key,members in orbits.items():
    print(sorted(key), "orbit size", len(dihedral(key)))

p1=frozenset({(0,1),(1,1),(2,0),(2,1),(2,2),(3,1)})
p2=frozenset({(0,1),(1,1),(2,0),(2,1),(2,2),(3,0)})
print("\np1 orbit == p2 orbit ?", dihedral(p1)==dihedral(p2))
print("p2 in p1 orbit:", p2 in dihedral(p1))
print("p1 dihedral:")
for s in sorted(dihedral(p1)): print("  ", sorted(s))
print("p2 dihedral:")
for s in sorted(dihedral(p2)): print("  ", sorted(s))
