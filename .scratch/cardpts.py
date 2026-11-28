CELLS = {
 'H': (1,0),
 'E': (0,1), 'I': (1,1), 'F': (2,1),
 'A': (0,2), 'B': (1,2), 'C': (2,2), 'D': (3,2),
 'G': (1,3),
}
inv = {v:k for k,v in CELLS.items()}
def cell_of(x,y):
    return ((x-14)//12, (y-12)//12)
print("cell centers:")
for k,(c,r) in sorted(CELLS.items(), key=lambda kv:(kv[1][1],kv[1][0])):
    print("  ", k, (14+12*c, 12+12*r))
print("\nsix card photos:")
pts = [(20,24),(42,24),(64,24),(20,42),(42,42),(64,42)]
for (x,y) in pts:
    g = cell_of(x,y)
    print("  point", (x,y), "grid", g, "label", inv.get(g, "EMPTY (no printed cell)"))
