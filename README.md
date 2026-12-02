# ProofAtlas

ProofAtlas documents registered printed sample cards. It retains original detector photos, measured support and saved measurements separately.

Open F-15 or import registered photos. **Print sampling ledger** shows a two-pass numeric overview and a native two-cell detail strip. It can save the selected sampling geometry with the original record. **Printed proof receipt** reopens that actual saved record on an independently imported print image and its support map. It reports the original positions and the measured status of the two printed cells. **Native proof row** shows original detector values and unavailable sites. Independent proof-stock tools measure the surface material.

F-15 is procedural. A numeric preview can show a background value at an unobserved detector site. Run docker compose and open http://127.0.0.1:8289/.

## Conductive strip station (C-197)

The **Conductive strip** group runs one reusable conductive-ink band that serves the
numbered-folder read head (`R = 0.40 kΩ`) and the stockroom low-voltage probe
(`R = 0.80 kΩ`) on the same source setting, so the two instruments can never each get
their own band width. The band follows `r = 0.20 / w` kilo-ohm for a print width
`w` in `0.25–1.00 mm`, the source `E` spans `0.95–1.05 V`, and the terminal voltage is
`V = E·R / (R + r)`.

- **Conductive strip station plan** reads an original trial-strip dial photo by native
  colour only. The engraved zero, half-volt and one-volt marks (row 14, columns 18, 118,
  218) fix the scale from the photo's own zero-to-one column difference, and the three
  pointer rows (30, 46, 62) are open circuit, read head and probe in that order. The open
  pointer is the real `E`; both loaded pointers must imply one shared band resistance
  (within each pointer's half-column allowance) before any width is saved. It reports the
  full-source-range guarantee windows for both purposes, and because no single width can
  satisfy both, it records one committed purpose, one yielded purpose, the adopted print
  width, the origin label RGB and the reusable geometry as the finding guidance.
- **Conductive strip receipt verify** reopens a separately imported reprint dial against
  the saved plan. It recognises the current specimen from the strip number (28, 80) and
  load label (236, 80) RGB, re-reads all three pointers from the current photo (a changed
  real source setting is allowed, but a planned width or a previous open-circuit voltage
  is never substituted), and only returns `verified` when every state still compatible
  with the photo honours the original purpose. A photo that excludes a common explanation
  or misses an original promise is `rejected`; a missing native cue is left `pending`.

The teaching dials are procedural 272×96 photographs opened with **Open conductive strip
C-197**. Real dial photos are imported through the normal capture upload, and the
advanced-parameter example carries the row/column geometry. Ordinary plate statistics,
the original photo archive and older re-read photos remain unchanged.
