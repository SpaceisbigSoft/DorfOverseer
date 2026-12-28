"""(0.118d) The soldiers leave a great beast alone that is on its way to a trap which stands ready for it.

A living animal draws a great beast (27 Dec: the titan was in the bait room on day 0.74). A squad sent at it then undoes the
trap: the beast turns to whoever comes, and is fought in the open for nothing. While this holds no squad gets a kill order on it,
and one of the AI's own that has one is called back. In force only where a trap stands ready:

  the bait room   a beast that cage traps take, a trap loaded and the animal alive on its chain (lua/ai-bait.lua `coming`): it can
                  walk in, and has the animal in its sight or is near. Not for one that threatens people:
                    - somebody of ours it can walk to is near (LEAVE_FOLK to begin, FIGHT_FOLK to end it: the gates shut at 12);
                    - it has killed a citizen in the last day;
                  nor for longer than `bait_leave_days`: a beast that never goes in is fought after all.
  the Drop        armed: the bridge has seen to it that nobody is below, and the way's drawbridge is up.
  the gallery     (0.119) the crossbows' beside the cavern way, its hatch open and the drawbridge up. No squad can walk to that beast,
                  yet five got kill orders on it, and the SURFACE gates were opened to let them out (28 Dec, five times in two
                  games). At once over when it is out of its cavern or inside; CHOKE_HOLD after the drawbridge was last seen up.

Unread is no leave (but for a gap of AGAIN at most, in one begun). Who is met by it all the same defends himself: DF's own doing, and nobody is held back from that.
"""

from __future__ import annotations

from actuator_claims import ordered_squads
from digest import _d, _l
from planner_core import TICKS_PER_DAY, Proposal
from util import is_int as _int

__all__ = ["CONFIG", "leave_ids", "keep_off", "keep_off_drop", "gallery_alone"]

CONFIG = {"bait_leave_on": True, "bait_leave_days": 3}      # (nothing to do while bait_on is off)
LEAVE_FOLK, FIGHT_FOLK = 20, 14           # tiles from the beast to the nearest of ours it can walk to
NEAR, GONE = 25, 40                       # tiles from the room's mouth: on its way, no more
CHOKE_HOLD = TICKS_PER_DAY // 4           # the hatch shuts and opens by itself while the squad changes: no order in that gap
AGAIN = TICKS_PER_DAY // 4                # one the soldiers were let at is not left alone again sooner


def _part(s: dict, key: str) -> dict:
    d = s.get(key)
    return {} if not isinstance(d, dict) or "error" in d or key in _d(s.get("_errors")) else d


def _comes(r: dict, on: bool) -> bool:
    folk, d = r.get("folk"), r.get("d")
    if folk is not False and not (_int(folk) and folk > (FIGHT_FOLK if on else LEAVE_FOLK)):
        return False                      # (no field: whom it can walk to was not read)
    if r.get("way") is not True or not _int(d):
        return False
    return d <= (GONE if on else NEAR) or r.get("sees") is True


def leave_ids(s: dict, memory, cfg: dict, now: int) -> dict:
    """{unit id: (its name, which trap)}. Called once a cycle: it keeps the book."""
    if memory is None or not cfg.get("bait_leave_on"):
        return {}
    from planner_killer_hold import live_killers
    killers = {t.get("id") for t in live_killers(s, memory)}
    ext = memory.ext.setdefault("bait", {})
    book, out, new = _d(ext.get("leave")), {}, {}
    for r in _l(_part(s, "bait").get("coming")):
        if not isinstance(r, dict) or not _int(r.get("id")):
            continue
        b = _d(book.get(str(r["id"])))
        on, since, at = b.get("on") is True, b.get("since"), b.get("at")
        if _int(since) and now < since or _int(at) and now < at:       # an older save loaded
            on, since, at = False, None, None
        go = _comes(r, on) and r["id"] not in killers
        if go and not on and _int(at) and now - at < AGAIN:
            go = False
        if go and _int(since) and now - since >= cfg["bait_leave_days"] * TICKS_PER_DAY:
            go = False
        if go:
            since = now if since is None else since
            out[r["id"]] = (str(r.get("name") or "a great beast"), "the bait room")
        if go or since is not None:
            new[str(r["id"])] = {"on": go, "since": since, "at": now if go != on else at, "seen": now,
                                   "name": str(r.get("name") or "a great beast")}
    # (0.118q) one the report doesn't tell of for a moment keeps its days: else its three began anew at each gap
    unread = not _part(s, "bait")
    for k, b in book.items():
        seen, at = _d(b).get("seen"), _d(b).get("at")
        # (0.118u) nor is it left alone again sooner than AGAIN after the squads were let at it, seen last long before that or not
        told = max(seen, at) if _int(seen) and _int(at) and at <= now else seen
        if k not in new and _int(seen) and now >= seen and (unread or now - told < AGAIN):
            new[k] = b
            if b.get("on") is not True:
                continue
            # (0.118p) one being left: a report not read for a moment lets no squad at it; any other gap does, and is written
            # down as that (it stayed "on": the squad sent in the gap was called back the moment the beast was told of again)
            i, since = int(k), b.get("since")
            if unread and now - seen < AGAIN and i not in killers and _int(since) and 0 <= now - since < cfg["bait_leave_days"] * TICKS_PER_DAY:
                out[i] = (str(b.get("name") or "a great beast"), "the bait room")
            else:
                new[k] = {**b, "on": False, "at": now}
    if new:
        ext["leave"] = new
    else:
        ext.pop("leave", None)
    return out


def keep_off(s: dict, ctx, proposals: list, notes: list) -> None:
    """The bait room's (run before the muster gathers anybody, and once more last)."""
    if _part(s, "bait").get("coming") or _d(ctx.memory.ext.get("bait")).get("leave"):
        left = leave_ids(s, ctx.memory, ctx.cfg, ctx.now)
        _strike(s, left, proposals, notes, set(_drops(s, ctx)))


def _drops(s: dict, ctx) -> dict:
    """The armed Drop's beast, as `leave_ids` gives the bait room's."""
    if not ctx.cfg.get("drop_on", True):
        return {}
    from planner_killer_hold import live_killers
    d = _part(s, "drop")
    beast = _d(d.get("beast"))
    i = beast.get("id")
    if d.get("state") != "armed" or not _int(i) or i in {t.get("id") for t in live_killers(s, ctx.memory)}:
        return {}
    return {i: (str(beast.get("name") or "a great beast"), "the armed Drop")}


def keep_off_drop(s: dict, ctx, proposals: list, notes: list) -> None:
    """The armed Drop's."""
    told = {r.get("id") for r in _l(_part(s, "bait").get("coming")) if isinstance(r, dict)} if ctx.cfg.get("bait_on") else set()
    book = _d(_d(ctx.memory.ext.get("bait")).get("leave")) if ctx.memory is not None else {}
    _strike(s, _drops(s, ctx), proposals, notes, {i for i in told if _d(book.get(str(i))).get("on") is True})


def gallery_alone(s: dict, ctx, proposals: list, notes: list) -> None:
    """The gallery's (planner_cavern_choke), whose own post is no kill order."""
    from planner_cavern_choke import holds, section
    if ctx.memory is None or not ctx.cfg.get("caverns_choke_on") or not ctx.cfg.get("bait_leave_on"):
        return
    ext = ctx.memory.ext.setdefault("caverns", {})
    x, book = _d(_d(section(s)).get("target")), _d(ext.get("choke_leave"))
    if holds(s) and _int(x.get("id")):
        book = {"id": x["id"], "name": str(x.get("name") or "a great beast"), "at": ctx.now}
    row = next((t for t in _l(_d(s.get("others_on_map")).get("threats")) if isinstance(t, dict) and t.get("id") == book.get("id")), None)
    inside = _l(_d(s.get("entrances")).get("intruders_inside"))
    if (row is None or not _int(book.get("at")) or not 0 <= ctx.now - book["at"] < CHOKE_HOLD or book["id"] in inside or row.get("inside") is True
            or row.get("in_fort") is True or not str(row.get("layer") or "").startswith("Cavern")):
        ext.pop("choke_leave", None)
        return
    ext["choke_leave"] = book
    _strike(s, {book["id"]: (book["name"], "the crossbows in the cavern gallery")}, proposals, notes)


def _strike(s: dict, left: dict, proposals: list, notes: list, also=frozenset()) -> None:
    """The kill orders on these beasts taken out of the plan, the AI's squads on them called back; (0.118q) one with others
    on its list keeps those. `also`: the beasts left to the other trap, which no new list names either."""
    if not left:
        return
    for i in sorted(left):
        said = f"{left[i][0]} is left to {left[i][1]}: no squad goes at it unless it comes at people"
        if said not in notes:
            notes.append(said)
    out = []
    for p in proposals:
        a = p.action if isinstance(p.action, dict) else {}
        kill = a.get("kill")
        if a.get("type") == "squad_orders" and isinstance(kill, list) and set(left) & {i for i in kill if _int(i)}:
            rest = [i for i in kill if i not in left]
            if not rest:
                continue
            p.action = {**a, "kill": rest}
        out.append(p)
    proposals[:] = out
    named = {i for p in proposals for i in ordered_squads(p.action)}
    for q in _l(_d(s.get("military")).get("squads")):
        if not isinstance(q, dict) or not q.get("ai_orders") or (q.get("orders") or 0) > q["ai_orders"] or q.get("id") in named:
            continue
        kill = {i for i in _l(q.get("kill_ids")) if _int(i)}
        if kill & set(left):
            i = min(kill & set(left))
            idle = {x for x in _l(q.get("kill_dead")) + _l(q.get("kill_spared")) if _int(x)}
            rest = sorted(kill - set(left) - set(also) - idle)
            if rest:                      # (the bridge puts the new list in the old one's place)
                proposals.append(Proposal("squad_attack", {"type": "squad_orders", "squad_id": q["id"], "kill": rest},
                                          f"{left[i][0]} is left to {left[i][1]}: {q.get('name') or 'the squad'} goes on "
                                          "against the others", 1))
                continue
            proposals.append(Proposal("squad_recall", {"type": "squad_orders", "squad_id": q["id"], "clear": True},
                                      f"{left[i][0]} is on its way to {left[i][1]}: {q.get('name') or 'the squad'} comes back", 0))
