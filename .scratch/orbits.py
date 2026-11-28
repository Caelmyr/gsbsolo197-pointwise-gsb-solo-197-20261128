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
def true_cube(poly):
    start=next(iter(sorted(poly)))
    fr={start:((0,0,1),(1,0,0),(0,1,0))}; ctr={start:(0,0,1)}; seen={start}; st=[start]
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
canon=sorted({min(dihedral(p)) for p in grow(6) if true_cube(p)}, key=lambda s:(max(y for x,y in s),sorted(s)))
print("count",len(canon))
for idx,s in enumerate(canon):
    xs=[x for x,y in s]; ys=[y for x,y in s]
    print(f"--- net {idx}: rows={max(ys)-min(ys)+1} cols={max(xs)-min(xs)+1}")
    for y in range(min(ys),max(ys)+1):
        print("   ", "".join("#" if (x,y) in s else "." for x in range(min(xs),max(xs)+1)))

print("\n=== diagnostics ===")
allshapes=list(grow(6))
accepted=[p for p in allshapes if true_cube(p)]
print("fixed-orientation accepted (expect 64):", len(accepted))
canon={min(dihedral(p)) for p in accepted}
orbitsizes=[len(dihedral(k)) for k in canon]
print("sum orbit sizes:", sum(orbitsizes), "| distinct orbit count:", len(canon))
def has2x2(s):
    return any((x,y) in s and (x+1,y) in s and (x,y+1) in s and (x+1,y+1) in s for x,y in s)
for k in sorted(canon,key=lambda s:sorted(s)):
    print("has2x2:",has2x2(k), sorted(k))
# pairwise orbit disjointness
keys=list(canon)
for i in range(len(keys)):
    for j in range(i+1,len(keys)):
        if dihedral(keys[i]) & dihedral(keys[j]):
            print("OVERLAP", keys[i], keys[j])
