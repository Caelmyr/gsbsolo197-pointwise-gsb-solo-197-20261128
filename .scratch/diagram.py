import sys
sys.path.insert(0,'/workspace/.scratch')
from nets import CELLS
combo = ['A','B','C','D','E','G']
sel = {CELLS[k] for k in combo}
print("Recommended net ABCDEG (grid view, rows top->bottom):")
for r in range(4):
    line=""
    for c in range(4):
        line += ("#" if (c,r) in sel else ".") + " "
    print("  row",r,":",line)
# count shared edges (must be n-1 = 5 for a tree -> single outer contour, no internal cut)
edges=0; pairs=[]
for i,k in enumerate(combo):
    for j in range(i+1,len(combo)):
        (c1,r1),(c2,r2)=CELLS[k],CELLS[combo[j]]
        if abs(c1-c2)+abs(r1-r2)==1:
            edges+=1; pairs.append((k,combo[j]))
print("shared (fold) edges:",edges,pairs,"-> tree:",edges==len(combo)-1)
# original pixel center and cell pixel bounds (12px squares, centers given)
print("\ncut cells with original center and 12px bounds (x0,y0,x1,y1):")
for k in combo:
    c,r=CELLS[k]; cx,cy=14+12*c,12+12*r
    print(f"  {k}: center=({cx},{cy}) bounds=({cx-6},{cy-6},{cx+5},{cy+5})")
# overall outer bounding contour of the union (grid units then px)
cs=[CELLS[k][0] for k in combo]; rs=[CELLS[k][1] for k in combo]
print("\nunion grid span cols",min(cs),max(cs),"rows",min(rs),max(rs))
print("note: union is not a rectangle; cut follows the stepped outline only.")
