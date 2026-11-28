import sys
sys.path.insert(0,'/workspace/.scratch')
from nets import fold, FACENAME
base=((0,0,1),(1,0,0),(0,1,0))  # Front, r=+x, u=+y
for name,d in [("right",(1,0)),("left",(-1,0)),("up",(0,-1)),("down",(0,1))]:
    n,r,u=fold(base,d)
    print(f"{name:5} normal={FACENAME[n]:6} r={r} u={u}")
