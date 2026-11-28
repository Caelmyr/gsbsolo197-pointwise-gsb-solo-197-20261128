import sys
sys.path.insert(0,'/workspace/.scratch')
from nets import DIRS, fold, FACENAME

def add(a,b): return tuple(x+y for x,y in zip(a,b))
def half(a): return tuple(x/2 for x in a)

def fold3(poly):
    start=next(iter(sorted(poly)))
    fr={start:((0,0,1),(1,0,0),(0,1,0))}; ctr={start:(0,0,1)}
    st=[start]
    while st:
        cur=st.pop()
        for d in DIRS:
            nb=(cur[0]+d[0],cur[1]+d[1])
            if nb in poly and nb not in fr:
                fr[nb]=fold(fr[cur],d)
                # adjacent folded faces: center_nb - center_cur = (n_cur + n_nb)/2
                ctr[nb]=add(ctr[cur], half(add(fr[cur][0], fr[nb][0])))
                st.append(nb)
    return fr,ctr

EXP={(1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1)}
for name,poly in [("P1",frozenset({(0,1),(1,1),(2,0),(2,1),(2,2),(3,1)})),
                  ("P2",frozenset({(0,1),(2,1),(1,1),(2,0),(2,2),(3,0)}))]:
    fr,ctr=fold3(poly)
    print("==",name, "closed true cube:", set(ctr.values())==EXP)
    for k in sorted(fr): print("  cell",k,FACENAME[fr[k][0]],"center",ctr[k])
