"""(0.110 5.9) Crossbows at the cavern way's choke (lua/ai-choke.lua has the drawing).

A gallery beside the way's tunnel, behind the raised drawbridge, with fortifications onto the tiles a beast comes
through. Off by default (`caverns_choke_on`): that a beast comes there, that the squad shoots and what bolts do to
it are for the bench (`beast_choke`) to show, and dwarves stand near a great beast for it.

  build   in quiet times, in a fort with a crossbow squad with bolts, once the way stands on its drawbridge
  fight   a great beast near the way, one that can't breathe, spit or web through the openings, the drawbridge
          proven up: the way's hatch is opened for the squad and it is posted in the gallery
  over    the beast gone, another danger with it, the bridge not up, or the switch off: the squad comes off its
          post, and the hatch is let down when nobody is below
  keep    (filter) while the hatch is open for it the way's own rules neither shut it on the squad nor open the way
"""

from __future__ import annotations

from digest import _d, _l, game_text
from planner_core import TICKS_PER_DAY, Proposal, can_post, young_fort
from util import is_int as _is_int

__all__ = ["section", "holds", "choke", "keep"]


def section(s: dict) -> dict | None:
    c = _d(s.get("caverns")).get("choke")
    return c if isinstance(c, dict) and c.get("state") and "error" not in c else None


def holds(s: dict) -> bool:
    """The way's hatch is open for the gallery alone, its drawbridge up: nothing comes in by it."""
    c = section(s)
    return bool(c and c.get("hatch") is True and c.get("barrier") is True)


def _other_danger(s: dict, x: dict) -> bool:
    return any(isinstance(t, dict) and t.get("can_reach_dwarves") and t.get("id") != x.get("id") for t in _l(_d(s.get("others_on_map")).get("threats")))


def _spare(s: dict, proposals: list, q: dict, x: dict, take: bool = False) -> bool:
    """(0.118g) Whether nothing but the same beast (or standing back from it) is asked of this squad in this cycle. take: those
    asks go. The ninth game: the squad posted here got a kill order on the beast a day later, came up, and nobody was
    there when it stood before the openings; in the other run all six were called to the barracks first.
    (0.118o) A call to the shelter's choke is for every danger: with another that can reach the dwarves it stands."""
    from actuator_claims import ordered_squads
    mine, i = [], q["id"]
    for p in proposals:
        if i not in ordered_squads(p.action):
            continue
        a, kill = p.action, p.action.get("kill")
        if not (a.get("type") == "shelter_squads" and not _other_danger(s, x) or a.get("type") == "squad_orders" and (a.get("clear") is True or kill and set(_l(kill)) <= {x.get("id")})):
            return False
        mine.append(p)
    for p in mine if take else ():
        left = [k for k in _l(p.action.get("squads")) if k != i]
        if p.action["type"] == "shelter_squads" and left:
            p.action = {**p.action, "squads": left}
        else:
            proposals[:] = [o for o in proposals if o is not p]
    return True


def _kept_from(s: dict, q: dict, x: dict, proposals: list, cfg: dict) -> str:
    """Why this crossbow squad does not go down ("": it may)."""
    if q.get("parched"):
        return "thirsty or hungry"
    if not can_post(q, cfg):
        return "too few armed"
    if (q.get("orders") or 0) > (q.get("ai_orders") or 0):
        return "under an order not the AI's"
    if q.get("ai_orders") and not q.get("sheltering") and not (q.get("kill_ids") and set(_l(q["kill_ids"])) <= {x.get("id")}):
        return "on another order of the AI's"
    if q.get("ai_orders") and _other_danger(s, x):
        return "kept for another danger that can reach the dwarves"
    return "" if _spare(s, proposals, q, x) else "sent elsewhere in this cycle"


def choke(s: dict, ctx, proposals: list, notes: list) -> None:
    from planner_cavern_ways import switched
    from planner_siege import _shoots
    c, cfg = section(s), ctx.cfg
    if c is None:
        return
    on = switched(cfg, "caverns_choke_on") and cfg.get("caverns_choke_on") is True
    squads = [q for q in _l(_d(s.get("military")).get("squads")) if isinstance(q, dict) and q.get("id") is not None]
    post = _d(c.get("post"))
    at = {k: post.get(k) for k in "xyz"}
    there = [q for q in squads if all(_is_int(v) for v in at.values()) and {k: _d(q.get("stationed")).get(k) for k in "xyz"} == at]
    act = {"type": "cavern_choke"}
    for q in [q for q in there if q.get("parched") and q.get("ai_orders") and (q.get("orders") or 0) <= q["ai_orders"]]:      # (0.111) nobody dies of thirst at the openings
        proposals.append(Proposal("caverns_choke_post", {"type": "squad_orders", "squad_id": q["id"], "clear": True},
                                  f"{q.get('name') or 'the squad'} comes up from the cavern gallery to drink", 1))
        there.remove(q)
    x = _d(c.get("target"))
    # (0.118w) its bolts shot: it kept the post, and no other squad was sent. One with bolts takes its place
    if x and not c.get("unsafe"):
        for q in [q for q in there if _d(q.get("power")).get("ranged") == 0 and q.get("ai_orders") and (q.get("orders") or 0) <= q["ai_orders"]]:
            proposals.append(Proposal("caverns_choke_post", {"type": "squad_orders", "squad_id": q["id"], "clear": True},
                                      f"{q.get('name') or 'the squad'} comes up from the cavern gallery: no bolts left", 1))
            there.remove(q)
    if on and c["state"] == "ready" and x and not c.get("unsafe") and c.get("barrier") is True:
        kept = {q["id"]: _kept_from(s, q, x, proposals, cfg) for q in squads if q not in there and _shoots(q)}
        free = [q for q in squads if kept.get(q["id"]) == ""]
        free.sort(key=lambda q: (-(_d(q.get("power")).get("ranged") or 0), q["id"]))
        if not there and not free:
            notes.append(f"{x.get('name') or 'a great beast'} is near the cavern way, and no crossbow squad is free for its gallery ("
                         + ("; ".join(f"{q.get('name') or q['id']}: {kept[q['id']]}" for q in squads if q["id"] in kept) or "none has bolts") + ")")
            if not c.get("hatch"):
                return
        elif not c.get("hatch"):
            proposals.append(Proposal("caverns_choke_open", {**act, "step": "open"},
                                      f"{x.get('name') or 'a great beast'} is near the cavern way: its hatch opened for the crossbows, "
                                      "the drawbridge staying up", 1))
            return
        elif there or free:
            for q in there or free[:1]:
                _spare(s, proposals, q, x, take=True)
            if not there:
                q = free[0]
                proposals.append(Proposal("caverns_choke_post", {"type": "squad_station", "squad_id": q["id"], **at,
                                                                "what": "the cavern gallery"},
                                          f"{q.get('name') or 'a crossbow squad'} shoots from the gallery beside the cavern way at "
                                          f"{x.get('name') or 'the beast'}", 1))
            # (asked again, 0.111: twice a day: the hatch is let down by itself when the brain is gone)
            if not _is_int(c.get("asked_ticks")) or c["asked_ticks"] >= TICKS_PER_DAY // 2:
                proposals.append(Proposal("caverns_choke_open", {**act, "step": "open"}, "the gallery's hatch is kept open for the squad", 2))
            return
    if there:
        why = "the switch is off" if not on else str(c.get("unsafe") or "no beast is near the way")
        for q in there:
            if q.get("ai_orders") and (q.get("orders") or 0) <= q["ai_orders"]:
                proposals.append(Proposal("caverns_choke_post", {"type": "squad_orders", "squad_id": q["id"], "clear": True},
                                          f"{q.get('name') or 'the squad'} comes up from the cavern gallery: {game_text(why, 80)}", 1))
        return
    if c.get("hatch") and (not on or c.get("hatch_for") == "fight" or c["state"] == "ready"):
        if (c.get("inside") or 0) == 0 and c.get("inside") is not None:
            proposals.append(Proposal("caverns_choke_shut", {**act, "step": "shut", "why": "nobody is in the gallery"},
                                      "the cavern way's hatch let down behind the gallery", 1))
        return
    if on:
        _build(s, ctx, c, squads, proposals, notes, _shoots)


def _build(s, ctx, c, squads, proposals, notes, shoots) -> None:
    from planner_cavern_way import cavern_way, way_danger
    cfg, w = ctx.cfg, cavern_way(s)
    if c["state"] not in ("none", "refused", "building") or not w or w.get("state") != "ready" or w.get("guard") != "bridge":
        return
    if c["state"] == "refused" and (c.get("retry_ticks") or 0) > 0:
        notes.append(f"no place for a gallery by the cavern way ({game_text(c.get('why'), 100)})")
        return
    if c.get("stage") == "spoilt":
        notes.append("the cavern gallery's openings are no fortifications any more: nobody is posted there")
        return
    if young_fort(s, cfg) or (ctx.citizens or 0) < cfg["caverns_choke_min_citizens"] or not any(shoots(q) for q in squads):
        return
    if way_danger(s, cfg, w, None)[0] or s.get("civ_alert") is not False:
        return
    if not c.get("hatch") and w.get("gate") != "closed":
        return                              # (open for silk or a hunt: that first)
    m = ctx.memory.ext.setdefault("caverns", {})
    if c.get("wait"):
        last = m.get("choke_asked")
        if _is_int(last) and 0 <= ctx.now - last < TICKS_PER_DAY:
            return
    m["choke_asked"] = ctx.now
    proposals.append(Proposal("caverns_choke_build", {"type": "cavern_choke", "step": "build"},
                              "a gallery beside the cavern way's tunnel, behind its drawbridge, for crossbows"
                              + (f" ({c['stage']})" if c.get("stage") else ""), 6))


def keep(s: dict, ctx, proposals: list, notes: list) -> None:
    if not holds(s):
        return
    # (its door broken: the way's build step would lower the drawbridge for the door's builder)
    out = [p for p in proposals if p.action.get("type") == "cavern_way" and (p.action.get("step") in ("shut", "build")
                                                                            or p.action.get("step") == "open" and p.action.get("why") != "stranded")]
    if out:
        proposals[:] = [p for p in proposals if not any(p is x for x in out)]
        notes.append("the cavern way's hatch is open for the gallery beside it, its drawbridge up: left as it is")
