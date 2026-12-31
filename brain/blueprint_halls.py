"""B14 checks after the blueprint format checks. Mirror ai-blueprints-halls.lua."""

from __future__ import annotations

import blueprint

GALLERY_ITEMS = {"Chair", "Statue", "Bookcase"}
SPAN_LIMIT = 5  # a guess: a longer run needs a pillar


def _gallery_reasons(rows, legend, level, reason, at, walk):
    """Every rim reached from an opening has a use and a stair of its own."""
    rim = set()
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch == "O" and any(at(x + dx, y + dy) == "*" for dx, dy in blueprint.N8):
                rim.update((x + dx, y + dy) for dx, dy in blueprint.N8 if walk(at(x + dx, y + dy)))
    if not rim:
        reason("GALLERY", level, None, None, "this upper level needs an opening and a walkable gallery")
        return
    seen = set()
    for x, y in sorted(rim, key=lambda tile: (tile[1], tile[0])):
        if (x, y) in seen:
            continue
        seen.add((x, y))
        queue = [(x, y)]
        stairs = used = False
        for px, py in queue:
            ch = at(px, py)
            stairs |= ch in "<>X"
            used |= legend.get(ch) in GALLERY_ITEMS
            for dx, dy in blueprint.N8:
                nx, ny = px + dx, py + dy
                neighbor = at(nx, ny)
                used |= legend.get(neighbor) == "Statue"
                if (nx, ny) not in seen and walk(neighbor):
                    seen.add((nx, ny))
                    queue.append((nx, ny))
        if not stairs:
            reason("GALLERY", level, x, y, "this gallery needs a stair to another level")
        if not used:
            reason("GALLERY", level, x, y, "this gallery needs a chair, statue or bookcase")


def _span_reasons(rows, below, level, reason, at, walk):
    """A plain rock deck between rails with open space on both sides."""
    h, w = len(rows), len(rows[0])

    def under(x, y):
        return below[y][x] in "#_"

    def held_bank(x, y, span):
        if at(x, y) in (None, "*"):
            return False
        seen = span | {(x, y)}
        queue = [(x, y)]
        for px, py in queue:
            if px in (0, w - 1) or py in (0, h - 1) or at(px, py) == "_" or under(px, py):
                return True
            for dx, dy in blueprint.N4:
                nx, ny = px + dx, py + dy
                ch = at(nx, ny)
                if (nx, ny) not in seen and ch is not None and ch != "*":
                    seen.add((nx, ny))
                    queue.append((nx, ny))
        return False

    for dx, dy in ((1, 0), (0, 1)):
        decks = {}
        for y in range(h):
            for x in range(w):
                # Cross the span from the first rail to the second.
                if at(x, y) not in ("O", "#") or at(x - dy, y - dx) != "*":
                    continue
                nx, ny = x + dy, y + dx
                cross = [(x, y)]
                while walk(at(nx, ny)):
                    cross.append((nx, ny))
                    nx, ny = nx + dy, ny + dx
                if len(cross) > 1 and at(nx, ny) in ("O", "#") and at(nx + dy, ny + dx) == "*":
                    supported = any(under(px, py) for px, py in (*cross, (nx, ny)))
                    for point in cross[1:]:
                        decks[point] = (cross[0], (nx, ny), supported)

        for y in range(h):
            for x in range(w):
                if (x, y) not in decks or (x - dx, y - dy) in decks:
                    continue
                span = set()
                nx, ny = x, y
                unsupported = 0
                while (nx, ny) in decks:
                    (lo_x, lo_y), (hi_x, hi_y), supported = decks[nx, ny]
                    span.update((px, py) for py in range(lo_y, hi_y + 1) for px in range(lo_x, hi_x + 1))
                    unsupported = 0 if supported else unsupported + 1
                    if unsupported == SPAN_LIMIT + 1:
                        reason("SPAN", level, nx, ny, "more than 5 unsupported tiles in this rock span; leave a pillar below")
                    nx, ny = nx + dx, ny + dy
                if not held_bank(x - dx, y - dy, span):
                    reason("SPAN", level, x, y, "this end of the rock span needs a held bank")
                if not held_bank(nx, ny, span):
                    reason("SPAN", level, nx - dx, ny - dy, "this end of the rock span needs a held bank")


def applies(bp, purpose=None):
    """A hall drawn across levels or an atrium cut into rock."""
    if bp.get("tall_hall") is True:
        return True
    levels = bp["levels"]
    if bp["ground"] != "rock" or len(levels) < 2:
        return False
    kinds = (purpose, bp.get("kind"), bp.get("purpose"))
    return any(isinstance(k, str) and k.endswith("_hall") for k in kinds) or any(
        "*" in row for level in levels for row in level["grid"])


def check(bp, purpose=None):
    """Return B14 faults for a format-valid drawing, in drawing coordinates."""
    grids = [lv["grid"] for lv in bp["levels"]]
    if not applies(bp, purpose):
        return []
    reasons = []

    def reason(code, level, x, y, words):
        if len(reasons) < blueprint.MAX_REASONS:
            prefix = f"L{level} x{x} y{y}: " if x is not None else f"L{level}: " if level is not None else ""
            reasons.append(dict(code=code, level=level, x=x, y=y, words=prefix + words))

    if bp["ground"] != "rock" or len(grids) < 2:
        reason("HALL", None, None, None, "a tall hall needs at least two levels of rock")
        return reasons
    legend = bp.get("legend")
    legend = legend if isinstance(legend, dict) else {}
    finish, zone = bp.get("finish") or {}, bp.get("zone") or {}
    all_engraved = finish.get("engrave") == "all"
    zone_level = (zone.get("level") or 1) if zone.get("kind", "none") != "none" else None
    bottom = len(grids)
    if not all_engraved and (finish.get("smooth") or 0) < 2:
        reason("FINISH", 1, None, None, "finish the walls of each upper level before digging below it")

    def walk(ch):
        return ch in blueprint.ROCK_WALK or (ch in legend and legend[ch] != "Statue")

    for i, rows in enumerate(grids, 1):
        first_value = next(((x, y) for y, row in enumerate(rows) for x, ch in enumerate(row)
                            if ch == "," or (all_engraved and ch in ".@")), (None, None))
        has_value = first_value[0] is not None or zone_level == i
        if i == bottom:
            if not has_value:
                reason("VALUE", i, None, None, "keep the hall's one valued floor on this level")
            break
        if has_value:
            reason("VALUE", i, *first_value, "only the bottom floor may be engraved or zoned")

        def at(x, y):
            return rows[y][x] if 0 <= y < len(rows) and 0 <= x < len(rows[y]) else None

        _gallery_reasons(rows, legend, i, reason, at, walk)
        _span_reasons(rows, grids[i], i, reason, at, walk)
    return reasons
