# ProofAtlas

ProofAtlas documents registered printed sample cards. It retains original detector photos, measured support and saved measurements separately.

Open F-15 or import registered photos. **Print sampling ledger** shows a two-pass numeric overview and a native two-cell detail strip. It can save the selected sampling geometry with the original record. **Printed proof receipt** reopens that actual saved record on an independently imported print image and its support map. It reports the original positions and the measured status of the two printed cells. **Native proof row** shows original detector values and unavailable sites. Independent proof-stock tools measure the surface material.

## Barcode label overprint station

The **Barcode label overprint** group adds a Code 128 (subsets B and C) station for exhibition-label tickets containing only uppercase letters and digits:

- **Barcode label original reading** reads the factory sample strip ticket directly from the photo, decodes the 0..106 black/white width ruler (11 modules per value from the first black module, real 13-module stop), reads the two green registration dots that bound the usable paper modules, and records the red/blue old print cells. The scanner treats both red and blue ink as white.
- **Barcode overprint plate** composes a real, scannable print of the same ticket with a genuine weighted Mod-103 checksum and stop pattern, using the fixed 10-module left margin and at least a 10-module right margin. When a preserved colour mark sits on the print row, the encoder selects an alternative standard B/C encoding that keeps that module white.
- **Barcode overprint receipt verdict** decodes the actual printed strip under the green ruler. A ticket is only *proven* when every legal ticket consistent with the observed modules is the same one; clamped cells are enumerated rather than guessed, giving **pending** when multiple legal tickets remain and **rejected** when none fit. The original signature is only *proven* when both colour marks still show their original colour — a mark faded to paper white fails the signature even if the ticket reads.

The embedded Code 128 width table is verified against two independent mature implementations, and `tests/test_overprint_station.py` covers round-trips, checksum, colour preservation, unknown-cell adjudication and the full frame-operation contract.

F-15 is procedural. A numeric preview can show a background value at an unobserved detector site. Run docker compose and open http://127.0.0.1:8289/.
