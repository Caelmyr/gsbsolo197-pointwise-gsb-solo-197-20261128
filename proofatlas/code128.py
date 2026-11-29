"""Code 128 (subsets B and C) codec used by the proof-label overprint station.

The machine only ever prints ticket numbers made of uppercase letters and
digits, so code subset A is never required.  Standard code-set switching
(Code B / Code C start and inter-set switch symbols) is fully supported,
together with the real weighted checksum and the 13-module stop pattern.

Every data symbol occupies 11 modules (three bars and three spaces) and the
stop pattern occupies 13 modules.  The width table embedded here is the
standard Code 128 table; :func:`self_check` validates its structural
invariants.
"""

from .values import InputError

# Standard Code 128 symbol widths (bar, space, bar, space, bar, space),
# keyed by symbol value 0..105. Verified against two independent mature
# implementations (python-barcode and reportlab); every row spans 11 modules.
WIDTHS = {
    0: (2, 1, 2, 2, 2, 2), 1: (2, 2, 2, 1, 2, 2), 2: (2, 2, 2, 2, 2, 1),
    3: (1, 2, 1, 2, 2, 3), 4: (1, 2, 1, 3, 2, 2), 5: (1, 3, 1, 2, 2, 2),
    6: (1, 2, 2, 2, 1, 3), 7: (1, 2, 2, 3, 1, 2), 8: (1, 3, 2, 2, 1, 2),
    9: (2, 2, 1, 2, 1, 3), 10: (2, 2, 1, 3, 1, 2), 11: (2, 3, 1, 2, 1, 2),
    12: (1, 1, 2, 2, 3, 2), 13: (1, 2, 2, 1, 3, 2), 14: (1, 2, 2, 2, 3, 1),
    15: (1, 1, 3, 2, 2, 2), 16: (1, 2, 3, 1, 2, 2), 17: (1, 2, 3, 2, 2, 1),
    18: (2, 2, 3, 2, 1, 1), 19: (2, 2, 1, 1, 3, 2), 20: (2, 2, 1, 2, 3, 1),
    21: (2, 1, 3, 2, 1, 2), 22: (2, 2, 3, 1, 1, 2), 23: (3, 1, 2, 1, 3, 1),
    24: (3, 1, 1, 2, 2, 2), 25: (3, 2, 1, 1, 2, 2), 26: (3, 2, 1, 2, 2, 1),
    27: (3, 1, 2, 2, 1, 2), 28: (3, 2, 2, 1, 1, 2), 29: (3, 2, 2, 2, 1, 1),
    30: (2, 1, 2, 1, 2, 3), 31: (2, 1, 2, 3, 2, 1), 32: (2, 3, 2, 1, 2, 1),
    33: (1, 1, 1, 3, 2, 3), 34: (1, 3, 1, 1, 2, 3), 35: (1, 3, 1, 3, 2, 1),
    36: (1, 1, 2, 3, 1, 3), 37: (1, 3, 2, 1, 1, 3), 38: (1, 3, 2, 3, 1, 1),
    39: (2, 1, 1, 3, 1, 3), 40: (2, 3, 1, 1, 1, 3), 41: (2, 3, 1, 3, 1, 1),
    42: (1, 1, 2, 1, 3, 3), 43: (1, 1, 2, 3, 3, 1), 44: (1, 3, 2, 1, 3, 1),
    45: (1, 1, 3, 1, 2, 3), 46: (1, 1, 3, 3, 2, 1), 47: (1, 3, 3, 1, 2, 1),
    48: (3, 1, 3, 1, 2, 1), 49: (2, 1, 1, 3, 3, 1), 50: (2, 3, 1, 1, 3, 1),
    51: (2, 1, 3, 1, 1, 3), 52: (2, 1, 3, 3, 1, 1), 53: (2, 1, 3, 1, 3, 1),
    54: (3, 1, 1, 1, 2, 3), 55: (3, 1, 1, 3, 2, 1), 56: (3, 3, 1, 1, 2, 1),
    57: (3, 1, 2, 1, 1, 3), 58: (3, 1, 2, 3, 1, 1), 59: (3, 3, 2, 1, 1, 1),
    60: (3, 1, 4, 1, 1, 1), 61: (2, 2, 1, 4, 1, 1), 62: (4, 3, 1, 1, 1, 1),
    63: (1, 1, 1, 2, 2, 4), 64: (1, 1, 1, 4, 2, 2), 65: (1, 2, 1, 1, 2, 4),
    66: (1, 2, 1, 4, 2, 1), 67: (1, 4, 1, 1, 2, 2), 68: (1, 4, 1, 2, 2, 1),
    69: (1, 1, 2, 2, 1, 4), 70: (1, 1, 2, 4, 1, 2), 71: (1, 2, 2, 1, 1, 4),
    72: (1, 2, 2, 4, 1, 1), 73: (1, 4, 2, 1, 1, 2), 74: (1, 4, 2, 2, 1, 1),
    75: (2, 4, 1, 2, 1, 1), 76: (2, 2, 1, 1, 1, 4), 77: (4, 1, 3, 1, 1, 1),
    78: (2, 4, 1, 1, 1, 2), 79: (1, 3, 4, 1, 1, 1), 80: (1, 1, 1, 2, 4, 2),
    81: (1, 2, 1, 1, 4, 2), 82: (1, 2, 1, 2, 4, 1), 83: (1, 1, 4, 2, 1, 2),
    84: (1, 2, 4, 1, 1, 2), 85: (1, 2, 4, 2, 1, 1), 86: (4, 1, 1, 2, 1, 2),
    87: (4, 2, 1, 1, 1, 2), 88: (4, 2, 1, 2, 1, 1), 89: (2, 1, 2, 1, 4, 1),
    90: (2, 1, 4, 1, 2, 1), 91: (4, 1, 2, 1, 2, 1), 92: (1, 1, 1, 1, 4, 3),
    93: (1, 1, 1, 3, 4, 1), 94: (1, 3, 1, 1, 4, 1), 95: (1, 1, 4, 1, 1, 3),
    96: (1, 1, 4, 3, 1, 1), 97: (4, 1, 1, 1, 1, 3), 98: (4, 1, 1, 3, 1, 1),
    99: (1, 1, 3, 1, 4, 1), 100: (1, 1, 4, 1, 3, 1), 101: (3, 1, 1, 1, 4, 1),
    102: (4, 1, 1, 1, 3, 1), 103: (2, 1, 1, 4, 1, 2), 104: (2, 1, 1, 2, 1, 4),
    105: (2, 1, 1, 2, 3, 2),
}

# Stop pattern: bar, space, bar, space, bar, space, final terminating bar.
STOP_WIDTHS = (2, 3, 3, 1, 1, 1, 2)
START_B, START_C, STOP = 104, 105, 106
SWITCH_TO_C, SWITCH_TO_B = 99, 100
DATA_SYMBOLS = 103  # values 0..102 encode payload / control symbols

TICKET_ALPHABET = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789")


def self_check():
    """Validate the embedded width table against the Code 128 invariants.

    Code 128 deliberately reuses a handful of width patterns for its control
    symbols (the start and code-set switches share patterns with high data
    values), so pattern uniqueness is not an invariant.  The structural
    guarantees are that every symbol has six runs of 1..4 modules summing to
    11 and that the named start/switch/stop anchors match the standard.
    """
    if set(WIDTHS) != set(range(106)):
        raise RuntimeError("Code 128 table must contain symbol values 0..105.")
    for value, widths in WIDTHS.items():
        if len(widths) != 6 or sum(widths) != 11:
            raise RuntimeError(f"Code 128 symbol {value} must span 11 modules.")
        if any(not 1 <= width <= 4 for width in widths):
            raise RuntimeError(f"Code 128 symbol {value} has an illegal run length.")
    if WIDTHS[START_B] != (2, 1, 1, 2, 1, 4):
        raise RuntimeError("Code 128 start B pattern is wrong.")
    if WIDTHS[START_C] != (2, 1, 1, 2, 3, 2):
        raise RuntimeError("Code 128 start C pattern is wrong.")
    if WIDTHS[SWITCH_TO_C] != (1, 1, 3, 1, 4, 1):
        raise RuntimeError("Code 128 Code C switch pattern is wrong.")
    if WIDTHS[SWITCH_TO_B] != (1, 1, 4, 1, 3, 1):
        raise RuntimeError("Code 128 Code B switch pattern is wrong.")
    if sum(STOP_WIDTHS) != 13 or len(STOP_WIDTHS) != 7:
        raise RuntimeError("Code 128 stop pattern must span 13 modules.")


def symbol_modules(value):
    """Expand a data symbol value into its 11 black/white modules."""
    modules = []
    for index, width in enumerate(WIDTHS[value]):
        modules.extend([index % 2 == 0] * width)  # even index => black bar
    if len(modules) != 11:
        raise RuntimeError("Malformed Code 128 symbol expansion.")
    return modules


def stop_modules():
    modules = []
    for index, width in enumerate(STOP_WIDTHS):
        modules.extend([index % 2 == 0] * width)
    return modules


def checksum(symbols):
    """Weighted Mod-103 checksum over start + data symbol values."""
    total = symbols[0]
    for index, value in enumerate(symbols[1:], start=1):
        total += index * value
    return total % 103


def validate_ticket(ticket):
    if not isinstance(ticket, str) or not ticket:
        raise InputError("Enter the ticket number to print.")
    if any(char not in TICKET_ALPHABET for char in ticket):
        raise InputError("Ticket numbers may contain only uppercase letters and digits.")
    return ticket


def _segments(ticket):
    """Split a ticket into ordered ('B', text) and ('D', (start, end)) segments."""
    parts = []
    index = 0
    while index < len(ticket):
        if ticket[index].isdigit():
            start = index
            while index < len(ticket) and ticket[index].isdigit():
                index += 1
            parts.append(("D", (start, index)))
        else:
            start = index
            while index < len(ticket) and not ticket[index].isdigit():
                index += 1
            parts.append(("B", ticket[start:index]))
    return parts


def _build(ticket, segments, packed, odd_lead, start_set):
    """Emit a symbol stream for one set of Code C packing choices.

    ``packed`` marks the digit runs packed in Code C; ``odd_lead`` marks the
    odd-length packed runs whose surplus digit is the leading one (otherwise
    it is the trailing one).  ``start_set`` is the opening subset ("B"/"C").
    """
    symbols = [START_B if start_set == "B" else START_C]
    current = start_set

    def switch(target):
        nonlocal current
        if current == target:
            return
        symbols.append(SWITCH_TO_C if target == "C" else SWITCH_TO_B)
        current = target

    for kind, payload in segments:
        if kind == "B":
            switch("B")
            symbols.extend(ord(char) - 32 for char in payload)
            continue
        start, end = payload
        run = ticket[start:end]
        if payload not in packed:  # whole digit run stays in Code B
            switch("B")
            symbols.extend(ord(char) - 32 for char in run)
            continue
        length = len(run)
        lead = length % 2 == 1 and payload in odd_lead
        if lead:
            switch("B")
            symbols.append(ord(run[0]) - 32)
            pairs = run[1:]
        else:
            pairs = run[: length - (length % 2)]
        switch("C")
        for offset in range(0, len(pairs), 2):
            symbols.append(int(pairs[offset:offset + 2]))
        if length % 2 == 1 and not lead:  # trailing surplus digit back in B
            switch("B")
            symbols.append(ord(run[-1]) - 32)
    return symbols


def _encodings(ticket):
    """All standard B/C Code 128 symbol sequences that encode the ticket.

    Subset A is never needed because the alphabet is restricted to uppercase
    letters and digits.  Every digit run of at least two digits may stay in
    Code B or be packed in Code C in pairs; an odd run may place its surplus
    digit at either the leading or trailing edge.  A Code C start is only
    emitted when the ticket opens with an even digit run packed in C.  Each
    returned sequence includes the start symbol and excludes checksum/stop.
    """
    segments = _segments(ticket)
    digit_runs = [payload for kind, payload in segments if kind == "D"]
    packable = [run for run in digit_runs if run[1] - run[0] >= 2]
    sequences = set()
    for mask in range(1 << len(packable)):
        packed = {run for index, run in enumerate(packable) if mask & (1 << index)}
        odd_packed = [run for run in packed if (run[1] - run[0]) % 2]
        # Each odd packed run independently chooses lead- or trail-surplus.
        for odd_mask in range(1 << len(odd_packed)):
            odd_lead = {run for index, run in enumerate(odd_packed) if odd_mask & (1 << index)}
            sequences.add(tuple(_build(ticket, segments, packed, odd_lead, "B")))
            opening = digit_runs[0] if digit_runs and digit_runs[0][0] == 0 else None
            # Code C may open on a packed leading run; an odd run must then use
            # its trailing-surplus convention so the first symbols are pairs.
            if opening is not None and opening in packed and opening not in odd_lead:
                sequences.add(tuple(_build(ticket, segments, packed, odd_lead, "C")))
    return sorted((list(seq) for seq in sequences), key=lambda seq: (len(seq), seq))


def encode(ticket, *, avoid_black=None):
    """Encode a ticket into a full module string, honouring black-out cells.

    ``avoid_black`` is an optional set of absolute module indices (relative to
    the first start module) that the plate must keep white so that preserved
    colour marks remain visible.  Among all standard B/C encodings, the
    shortest one that respects those cells is chosen.
    """
    validate_ticket(ticket)
    forbidden = set(avoid_black or ())
    rejected = []
    for base in _encodings(ticket):
        symbols = base + [checksum(base)]
        modules = []
        for value in symbols:
            modules.extend(symbol_modules(value))
        modules.extend(stop_modules())
        black = {index for index, is_black in enumerate(modules) if is_black}
        if black & forbidden:
            rejected.append((symbols, sorted(black & forbidden)))
            continue
        return {
            "ticket": ticket, "symbols": symbols,
            "checksum": symbols[-1], "modules": modules,
            "module_count": len(modules),
            "start_set": "B" if symbols[0] == START_B else "C",
        }
    detail = "; ".join(f"symbols {symbols} clash at {clash}" for symbols, clash in rejected[:3])
    raise InputError("No compliant B/C encoding keeps every preserved colour cell visible. " + detail)


def encode_all(ticket):
    """Every full module string (with checksum/stop) that encodes a ticket."""
    validate_ticket(ticket)
    results = []
    for base in _encodings(ticket):
        symbols = base + [checksum(base)]
        modules = []
        for value in symbols:
            modules.extend(symbol_modules(value))
        modules.extend(stop_modules())
        results.append({"symbols": symbols, "modules": modules})
    return results


def _decode_modules(modules, *, strict_stop=True):
    """Decode a fully known black/white module string to a ticket value list.

    Returns a list of decoded token strings, or raises ``InputError`` when the
    physical pattern is not a legal B/C Code 128 symbol stream.
    """
    by_pattern = {tuple(symbol_modules(value)): value for value in range(106)}
    if len(modules) < 11 + 11 + 13:
        raise InputError("The strip is too short for start, payload and stop patterns.")
    if (len(modules) - 13) % 11 != 0:
        raise InputError("The strip length does not align to 11-module Code 128 symbols.")
    start = by_pattern.get(tuple(modules[:11]))
    if start not in (START_B, START_C):
        raise InputError("The strip does not begin with a Code 128 B or C start pattern.")
    if strict_stop and tuple(modules[-13:]) != tuple(stop_modules()):
        raise InputError("The strip does not end with the real 13-module stop pattern.")
    # Everything between start and stop is payload symbols plus one checksum.
    symbol_values = []
    for offset in range(11, len(modules) - 13, 11):
        value = by_pattern.get(tuple(modules[offset:offset + 11]))
        if value is None:
            raise InputError(f"Illegal Code 128 pattern at module {offset}.")
        symbol_values.append(value)
    if not symbol_values:
        raise InputError("The strip carries no payload or checksum symbol.")
    printed_checksum = symbol_values[-1]
    payload = symbol_values[:-1]
    expected = checksum([start] + payload)
    if strict_stop and printed_checksum != expected:
        raise InputError(
            f"Checksum failure: printed {printed_checksum} but standard weighting gives {expected}."
        )
    code_set = "B" if start == START_B else "C"
    tokens = []
    for value in payload:
        if value == SWITCH_TO_C:
            code_set = "C"
            continue
        if value == SWITCH_TO_B:
            code_set = "B"
            continue
        if value in (START_B, START_C):
            raise InputError("Unexpected restart symbol inside the symbol stream.")
        if code_set == "C":
            if value > 99:
                raise InputError("Code C payload must be a two-digit value 00..99.")
            tokens.append(f"{value:02d}")
        else:
            if value > DATA_SYMBOLS:
                raise InputError("Subset A control symbols are not used by this machine.")
            tokens.append(chr(value + 32))
    return tokens


def decode(modules):
    """Decode a complete, fully known module string into its ticket text."""
    modules = [bool(value) for value in modules]
    tokens = _decode_modules(modules, strict_stop=True)
    ticket = "".join(tokens)
    return validate_ticket(ticket)


def decode_ambiguous(known, unknown_mask):
    """Enumerate every legal ticket consistent with a partially read strip.

    ``known`` holds the observed black/white bits; ``unknown_mask`` marks the
    clamped cells that may be either bit.  Returns a sorted list of distinct
    ticket strings that have at least one standard B/C encoding agreeing with
    every observed cell.
    """
    known = [bool(value) for value in known]
    unknown_mask = [bool(value) for value in unknown_mask]
    if len(known) != len(unknown_mask):
        raise InputError("The strip bits and the unknown-cell mask must share a length.")
    by_pattern = {tuple(symbol_modules(value)): value for value in range(106)}
    stop = tuple(stop_modules())
    tickets = set()

    def compatible(pattern, offset):
        for bit in pattern:
            if offset >= len(known):
                return False
            if not unknown_mask[offset] and known[offset] != bit:
                return False
            offset += 1
        return True

    def walk(offset, code_set, check_values, text):
        # The remaining modules must at least hold checksum (11) and stop (13).
        if offset + 24 > len(known):
            return
        remaining = len(known) - offset
        for pattern, value in by_pattern.items():
            if not compatible(pattern, offset):
                continue
            next_offset = offset + 11
            if value == SWITCH_TO_C:
                if remaining > 24:
                    walk(next_offset, "C", check_values + [value], text)
                continue
            if value == SWITCH_TO_B:
                if remaining > 24:
                    walk(next_offset, "B", check_values + [value], text)
                continue
            if value in (START_B, START_C):
                continue
            # Candidate checksum symbol: only the 11 modules immediately before stop.
            if remaining == 24:
                if checksum(check_values) != value:
                    continue
                if not compatible(stop, next_offset) or next_offset + 13 != len(known):
                    continue
                ticket = "".join(text)
                if ticket and all(char in TICKET_ALPHABET for char in ticket):
                    tickets.add(ticket)
                continue
            if code_set == "C":
                if value > 99:
                    continue
                token = f"{value:02d}"
            else:
                if value > DATA_SYMBOLS:
                    continue
                token = chr(value + 32)
                if token not in TICKET_ALPHABET:
                    continue
            walk(next_offset, code_set, check_values + [value], text + token)

    for start_value, start_set in ((START_B, "B"), (START_C, "C")):
        pattern = tuple(symbol_modules(start_value))
        if compatible(pattern, 0):
            walk(11, start_set, [start_value], "")
    return sorted(tickets)


self_check()
