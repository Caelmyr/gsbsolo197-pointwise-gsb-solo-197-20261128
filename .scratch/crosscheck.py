import json, sys
sys.path.insert(0,'/workspace/.scratch')
from nets import is_valid, face_of
rec=json.load(open('/workspace/proof_stock_cube/盒样记录_ABCDEG.json'))
# every listed feasible net truly validates and fold labels match
for item in rec['feasible_sheet_nets']:
    fr=is_valid(item['cut']); assert fr is not None, item['cut']
    got={k:face_of(fr,k) for k in item['cut']}
    assert got==item['fold'], (item['cut'],got,item['fold'])
print("all", len(rec['feasible_sheet_nets']), "listed nets validate and fold labels match JSON")
# selected box
sel=rec['selected_box']; fr=is_valid(sel['cut_cells'])
got={k:face_of(fr,k) for k in sel['cut_cells']}
assert got==sel['fold_face']
assert sel['panorama_preserved_fully']
assert set(sel['stamps']['kept'])=={'E'} and set(sel['stamps']['dropped'])=={'F'}
# card verdict present and grounded
cv=rec['card_verification']
assert cv['verdict']=='reject_mismatch' and cv['color_independent']
assert cv['conflicts_use_only_photographed_cells']
print("selected box and card verdict cross-checked OK")
print("JSON valid,", len(rec['feasible_sheet_nets']), "nets; verdict =", cv['verdict'])
