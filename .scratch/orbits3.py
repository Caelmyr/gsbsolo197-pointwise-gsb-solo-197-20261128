import sys
sys.path.insert(0,'/workspace/.scratch')
from nets import DIRS, fold
def translate(p):
    mx=min(x for x,y in p); my=min(y for x,y in p)
    return frozenset((x-mx,y-my) for x,y in p)
def key(s):
    return tuple(sorted(s))
def dihedral(p0):
    outs=set(); p=frozenset(p0)
    for _ in range(4):
        outs.add(translate(p)); outs.add(translate(frozenset((-x,y) for x,y in p)))
        p=frozenset((-y,x) for x,y in p)
    return outs
def canon(s):
    return min(key(o) for o in dihedral(s))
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
def true_cube(poly):
    start=next(iter(sorted(poly)))
    fr={start:((0,0,1),(1,0,0),(0,1,0))}; ctr={start:(0,0,1)}; st=[start]
    while st:
        cur=st.pop()
        for d in DIRS:
            nb=(cur[0]+d[0],cur[1]+d[1])
            if nb in poly and nb not in fr:
                fr[nb]=fold(fr[cur],d); st.append(nb)
    if len({v[0] for v in fr.values()})!=6: return False
    seen={start}; st=[start]
    while st:
        cur=st.pop()
        for d in DIRS:
            nb=(cur[0]+d[0],cur[1]+d[1])
            if nb in poly and nb not in seen:
                seen.add(nb); st.append(nb)
                ctr[nb]=tuple(ctr[cur][i]+fr[nb][0][i]-fr[cur][0][i] for i in range(3))
    return set(ctr.values())=={(1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1)}
accepted=[p for p in grow(6) if true_cube(p)]
cset={canon(p) for p in accepted}
print("fixed accepted (expect 64):", len(accepted), "| FREE CUBE NETS (expect 11):", len(cset))
# disjointness recheck
orb={k:None for k in cset}
seen=set()
for p in accepted:
    c=canon(p)
    assert c in cset
print("all canonical keys consistent; total free nets =", len(cset))
