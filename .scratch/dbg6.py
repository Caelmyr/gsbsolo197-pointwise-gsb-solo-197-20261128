import sys
sys.path.insert(0,'/workspace/.scratch')
from nets import DIRS, fold, FACENAME
def add(a,b): return tuple(x+y for x,y in zip(a,b))
def sub(a,b): return tuple(x-y for x,y in zip(a,b))
def half(a): return tuple(x/2 for x in a)
# known good net: 4-bar row y=1 at x=0..3, cap above x=1, cap below x=2
poly={(0,1),(1,1),(2,1),(3,1),(1,0),(2,2)}
start=(0,1)
fr={start:((0,0,1),(1,0,0),(0,1,0))}; ctr={start:(0,0,1)}; st=[start]
while st:
    cur=st.pop()
    for d in DIRS:
        nb=(cur[0]+d[0],cur[1]+d[1])
        if nb in poly and nb not in fr:
            fr[nb]=fold(fr[cur],d)
            ctr[nb]=add(ctr[cur], sub(fr[nb][0],fr[cur][0]))
            st.append(nb)
for k in sorted(fr): print(k,FACENAME[fr[k][0]],"center",ctr[k])
EXP={(1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1)}
print("closed:",set(ctr.values())==EXP, "got", sorted(ctr.values()))
