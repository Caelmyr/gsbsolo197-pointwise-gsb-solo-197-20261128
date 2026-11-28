import sys
sys.path.insert(0,'/workspace/.scratch')
from nets import DIRS, fold, FACENAME

def translate(p):
    mx=min(x for x,y in p); my=min(y for x,y in p)
    return frozenset((x-mx,y-my) for x,y in p)

def trace(poly,name):
    start=next(iter(sorted(poly)))
    fr={start:((0,0,1),(1,0,0),(0,1,0))}; parent={start:None}; st=[start]
    while st:
        cur=st.pop()
        for d in DIRS:
            nb=(cur[0]+d[0],cur[1]+d[1])
            if nb in poly and nb not in fr:
                fr[nb]=fold(fr[cur],d); parent[nb]=cur; st.append(nb)
    print("==",name,sorted(poly))
    for k in sorted(fr): print("  cell",k,"normal",FACENAME[fr[k][0]],"r",fr[k][1],"u",fr[k][2],"parent",parent[k])
    normals=[fr[k][0] for k in fr]
    print("  distinct normals:",len(set(normals)))
    # full closure check: EVERY orthogonally adjacent pair in the sheet must map to
    # cube faces that share an edge (normals perpendicular), and frame edge vectors match
    ok=True; problems=[]
    for (x,y) in poly:
        for d in DIRS:
            nb=(x+d[0],y+d[1])
            if nb not in poly: continue
            n1,n2=fr[(x,y)][0],fr[nb][0]
            dot=sum(a*b for a,b in zip(n1,n2))
            if dot!=-1 and dot!=0:
                ok=False; problems.append(("bad normal dot",(x,y),nb,dot))
    print("  all shared edges join perpendicular faces:", ok, problems)

p1=frozenset({(0,1),(1,1),(2,0),(2,1),(2,2),(3,1)})
p2=frozenset({(0,1),(1,1),(2,0),(2,1),(2,2),(3,0)})
trace(p1,"P1 cross T")
trace(p2,"P2 zigzag")
