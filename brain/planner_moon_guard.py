"""(R37 item4) A squad stands at a cursed dwarf's door-room cell over the change.

F, 5 Dec: the cursed were held in rooms with a door (no drawbridge cell
ready); each changed, broke the door and killed 1-3 within ~3-5 s, while
every free squad was sent only after the change (squad_attack) and killed
the beast seconds later. Now, close to the change (moon_change_close), one
able squad is stationed at the cell of each cursed dwarf whose cell is a
fallback (not a drawbridge cell, the bridge's `cell_kind` "were"), so the
beast is met as it comes out.

The owner's rules: the cursed are never attacked in dwarf form and never
cured; the squad only stands by (a station order, no kill order). The beast
form is squad_attack's: a stationed squad is "sheltering" in the report, so
its every-free-squad order on a were in beast form takes it (priority 0 over
this rule's 1), and no station is sent while a were is in its beast form.

On and off on the planner's Switch (planner_switch), one per cursed dwarf:
on in the change window with a fallback cell and a place to stand; off once
the moon is clearly past (moon_clearly_past, no beast, nobody fighting) or
the dwarf is in a drawbridge cell (or gone); between the two it stays as it
is, and the Switch's hold keeps a flip back from coming at once. The squad
kept in Memory.moon_guard is "no more threats"' to leave be
(planner_military) while it stands there. Never a squad the cavern beast's
hunt has (planner_beast_hold), nor one on the player's orders.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import Proposal, abs_tick, can_fight
from util import int_or_none as _int

__all__ = ["guard_spot", "moon_guard_rule", "moon_guard_squads", "MOON_GUARD_RULE"]

MOON_GUARD_RULE = "moon_guard"
DRAWBRIDGE_KIND = "were"            # the bridge's cell kind for a cell behind a drawbridge


def _pos(v) -> dict | None:
    if not isinstance(v, dict):
        return None
    p = {k: _int(v.get(k)) for k in ("x", "y", "z")}
    return p if all(x is not None for x in p.values()) else None


def guard_spot(row: dict, cell: dict | None) -> tuple[str, dict | None]:
    """Where a squad stands for this cursed dwarf: ("fallback", {x, y, z}),
    ("fallback", None) with no position known, ("bridge", None) for a
    drawbridge cell, ("none", None) with no cell. The bridge's `cell_kind`
    and `cell_pos` first, else the cell record's kind and position."""
    cell = _d(cell)
    kind = row.get("cell_kind") if row.get("cell_kind") is not None else cell.get("kind")
    if kind == DRAWBRIDGE_KIND or cell.get("were") is True or row.get("sealed") is True:
        return "bridge", None
    if not (row.get("cell") or cell):
        return "none", None
    # (R37 merge) the tile outside the door first: cell_pos is the room's middle, behind its lock
    for v in (row.get("guard_pos"), row.get("cell_pos"), cell.get("cell_pos"), cell.get("pos"), cell):
        p = _pos(v)
        if p:
            return "fallback", p
    return "fallback", None


def _book(memory) -> dict:
    if memory is None:
        return {}
    b = getattr(memory, "moon_guard", None)
    if not isinstance(b, dict):
        b = {}
        try:
            memory.moon_guard = b
        except AttributeError:
            pass
    return b


def _at(q: dict, spot) -> bool:
    return isinstance(spot, dict) and {k: _d(q.get("stationed")).get(k) for k in ("x", "y", "z")} == \
        {k: spot.get(k) for k in ("x", "y", "z")}


def moon_guard_squads(s: dict, memory) -> set:
    """The squads standing at a cursed dwarf's cell for this rule (each on
    its record's tile, on no kill order): planner_military's recall leaves them."""
    book = _d(getattr(memory, "moon_guard", None)) if memory is not None else {}
    sq = {q.get("id"): q for q in _l(_d(s.get("military")).get("squads")) if isinstance(q, dict)}
    out = set()
    for rec in book.values():
        q = sq.get(_d(rec).get("squad_id"))
        if q and q.get("ai_orders") and not q.get("kill_ids") and _at(q, rec):
            out.add(q["id"])
    return out


def _release(q, rec, why, proposals) -> None:
    proposals.append(Proposal(MOON_GUARD_RULE, {"type": "squad_orders", "squad_id": q["id"], "clear": True},
                              f"{q.get('name') or 'the squad'} stood at {rec.get('name') or 'a cursed dwarf'}'s cell "
                              f"over the change: {why}: called back", 1))


def moon_guard_rule(s: dict, cfg: dict, w: dict, enabled: bool, memory, proposals: list, notes: list) -> None:
    """(R37 item4) See the module's text. `w`: the threats report's were section;
    `enabled`: the Rules tab's moon cells (off: every guard called back)."""
    from planner_holdfast import _players
    from planner_switch import Switch
    from planner_threats import WERE_LEAD_PHASES, _c, moon_change_close, moon_clearly_past
    book = _book(memory)
    rows = [x for x in _l(w.get("list")) if isinstance(x, dict) and _int(x.get("id")) is not None]
    if not rows and not book:
        return
    squads = [q for q in _l(_d(s.get("military")).get("squads")) if isinstance(q, dict) and q.get("id") is not None]
    sq = {q["id"]: q for q in squads}
    cells = {c.get("unit_id"): c for c in _l(w.get("cells")) if isinstance(c, dict)}
    wcfg = dict(cfg, moon_before_days=max(_c(cfg, "moon_before_days"), WERE_LEAD_PHASES))
    changes, phase = _l(w.get("changes")), w.get("moon_phase")
    from planner_moon import moon_state, weres_on      # (0.106 weres) by the formula
    ms = moon_state(s, w) if weres_on(cfg) else None
    if ms is not None and ms["phase"] is None:
        ms = None
    close = ms["close"] if ms else moon_change_close(changes, phase, wcfg)
    beast = [x for x in rows if x.get("changed")]
    from planner_military_weres import were_beasts
    loose = bool(beast) or bool(were_beasts(s))
    past = ((ms["past"] if ms else moon_clearly_past(changes, phase, wcfg)) and not beast
            and not any(x.get("fighting") for x in rows))
    by_id = {x["id"]: x for x in rows}
    # the guards of cursed dwarves no longer on the list (dead, gone): called back
    for k in [k for k in book if not (str(k).lstrip("-").isdigit() and int(k) in by_id)]:
        rec = _d(book.pop(k))
        q = sq.get(rec.get("squad_id"))
        if q and _at(q, rec) and q.get("ai_orders") and not q.get("kill_ids"):
            _release(q, rec, "they are no longer among the cursed", proposals)
    from planner_beast_hold import beast_hunt_squads
    hunt = beast_hunt_squads(s, memory, cfg)
    cursed = set(by_id)
    for r in rows:
        uid, name = r["id"], str(r.get("name") or f"unit {r['id']}")
        kind, spot = guard_spot(r, cells.get(uid))
        rec = _d(book.get(str(uid)))
        q0 = sq.get(rec.get("squad_id"))
        if q0 is not None and (q0["id"] in hunt or _players(q0)):
            book.pop(str(uid), None)          # the beast hunt's or the player's now: theirs
            rec, q0 = {}, None
        posted = bool(q0 and q0.get("ai_orders") and not q0.get("kill_ids") and _at(q0, rec))
        moved = posted and kind == "fallback" and spot is not None and not _at(q0, spot)   # another cell now
        if not enabled or kind in ("bridge", "none") or past:
            sig = False
        elif close and kind == "fallback" and spot:
            sig = True
        else:
            sig = None
            if close and kind == "fallback" and not posted:
                notes.append(f"{name}'s cell has no drawbridge and its place is not known: no squad can stand at it")
        sw = Switch(memory, MOON_GUARD_RULE, uid, cfg=cfg)
        state = sw.decide(sig, s, observed=posted)
        if state is False:
            if posted:
                why = ("the moon cells are off on the Rules tab" if not enabled else
                       "they are in a drawbridge cell now" if kind == "bridge" else
                       "the full moon is clearly past")
                sw.expect(MOON_GUARD_RULE, {"type": "squad_orders", "squad_id": q0["id"], "clear": True})
                _release(q0, rec, why, proposals)
                book.pop(str(uid), None)
            elif rec:
                book.pop(str(uid), None)
            elif sig is True and sw.held:
                notes.append(f"{name}'s cell has no drawbridge: a squad stands at it once the hold is over "
                             f"({sw.held_words()})")
            continue
        if state is not True or (posted and not moved):
            if posted and state is True:
                notes.append(f"{q0.get('name') or 'a squad'} stands at {name}'s cell (no drawbridge) over the change")
            continue
        if not spot:
            continue                      # (a guard posted before, its cell's place lost: kept till the off)
        if loose:
            notes.append(f"{name}'s cell has no drawbridge: no squad is stationed there while a werebeast is in "
                         "its beast form (every free squad goes at it)")
            continue
        busy = {p.action.get("squad_id") for p in proposals if isinstance(p.action, dict)}
        busy |= {_d(v).get("squad_id") for k, v in book.items() if k != str(uid)}

        def ok(q):
            if (q["id"] in busy or q["id"] in hunt or _players(q) or q.get("guarding") or not can_fight(q, cfg)
                    or int(q.get("parched") or 0) or q.get("kill_ids")):
                return False
            # never a squad with a cursed dwarf in it (the bridge takes them out of it at the cell)
            return not (cursed & {i for i in _l(q.get("member_ids")) if _int(i) is not None})
        pick = q0 if q0 is not None and ok(q0) else None
        if pick is None:
            free = [q for q in squads if not q.get("ai_orders") and ok(q)]
            if weres_on(cfg):
                # (0.106 weres) crossbows first, then the fully armed and armoured, the best
                # covered first; never recruits or bare skin at the door (4 of F's 6 later cursed)
                from planner_military_weres import guard_order
                free = guard_order(s, free)
            pick = next(iter(free), None)
        if pick is None:
            notes.append(f"{name}'s cell has no drawbridge and the change is close: no free squad to stand at it "
                         "(every free squad goes once the beast is out)")
            continue
        book[str(uid)] = {"squad_id": pick["id"], **spot, "name": name[:40], "tick": abs_tick(s)}
        sw.expect(MOON_GUARD_RULE, {"type": "squad_station", "squad_id": pick["id"]})
        proposals.append(Proposal(MOON_GUARD_RULE, {"type": "squad_station", "squad_id": pick["id"], **spot,
                                                    "what": f"the cell of {name}, cursed"[:60]},
                                  f"{name} is cursed and their cell has no drawbridge (a room with a door, which "
                                  f"the beast breaks): {pick.get('name') or 'a squad'} stands at it at x{spot['x']} "
                                  f"y{spot['y']} z{spot['z']} over the change, to meet the beast at once (no order "
                                  "on the dwarf: only the beast is fought)", 1))
