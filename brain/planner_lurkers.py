"""(0.111) A thief in sight answered by enough of the right soldiers, for a time; a vampire followed until he is gone.

The gauntlet of 25 Dec 2026 (0.110, twice): a goblin snatcher walked about for ten days, a vampire for forty.

The thief, by the journal:
  * the kill order went out in the very cycle he was set down, 170 tiles off and hidden: DF had told nobody of
    him before day 1.5 ("An ambush! Curse them!"). The threats' list leaves the hidden out, the merge with the
    pulse's rows brought him back. Now: hidden and outside the walls, no squad goes (`unseen`); one hidden inside
    stays the stalkers' rule's (planner_stalker_inside), and the near-gates burrow is drawn as before;
  * it went to squad 192, three recruits of skill 2, the first in the list, with two squads of skill 24 and 32 and ten
    crossbows idle; nobody else ever went, for ten days. One soldier reached him, on day 8.5, alone. Now two squads
    go together (`party`): bolts first, which no thief outruns, and the nearest that is a match for him;
  * no chase ended. Outside it is given up after `lurkers_chase_days` (`note`): an armed dwarf seldom catches a
    thief on open ground, and the wild takes those strung out over it. They go again when he comes near or in;
  * once he is within the walls another squad stands at the nearest way out (`way_out`).
  * the alarm went up when he was seen, 150 tiles from the nearest door (`far`), and its cap of half a day held for
    nothing: the ten real minutes of an AI alarm kept it up nine days (planner_alarm._alarm_switch).

The vampire: sent away in his first hour, he never went (lua/ai-lurkers.lua). Now the bridge names him (`killers.leaving`)
until he is off the map, and `leaving_rule` takes the next step a day later each: told again, set down at the map's
edge, taken back as a citizen for a cell. One in office is never sent: a cell at once. None is killed, resident or not.

(0.113) In game 3 those steps failed too, twice. In all the logs five were sent: a migrant at the map's edge went, Inod,
in the tavern's company, never. So each is now held to it for a day (his company and work ended again and again), what he
does is reported, and whoever the Growth slider sends is followed the same way: till now nobody looked.

(0.115) The owner, 25 Dec: one who won't leave is walled in for good, with no job. The game's side digs him a cell of his
own from the day he is known (lua/ai-lurkers.lua cells_for) and moves him behind its wall when it is ready; here the words,
the switch (`walls`), and one rule more: with "Send away vampires" off on the Rules tab he is walled in at once.
"""

from __future__ import annotations

from digest import _d, _l
from util import is_int as _int

CONFIG = {
    "lurkers_on": True,
    "lurkers_thief_on": True,          # who goes at a thief, for how long, and when the alarm goes up for one
    "lurkers_vampire_on": True,        # a vampire sent away followed; a cell for one in office or a resident, no squad
    "lurkers_sent_on": True,           # (0.113) whoever is sent away is held to it, the Growth slider's too, and looked for after
    "lurkers_wall_on": True,           # (0.115) a walled cell dug for each vampire from the day he is known; behind its wall he stays for good
    "lurkers_no_civ_on": False,        # (0.113) one of the tries: his civilisation taken off him for half a day; on trial (switches_off.TRIAL): soldiers beside one of no civilisation, unseen
    "lurkers_party": 2,                # squads at one thief
    "lurkers_match": 3.0,              # a squad this many times his match is as good as any: the nearest goes
    "lurkers_more_ticks": 600,         # one squad alone at him this long: another
    "lurkers_chase_days": 3,           # a chase outside ends
    "lurkers_again_days": 7,           # and may begin again
    "lurkers_near": 30,                # tiles from a civilian: near
    "lurkers_alarm_near": 60,          # a snatcher farther than this from every civilian, outside: no alarm yet
    "lurkers_step_ticks": 1200,        # between two steps with a vampire who does not go
    "lurkers_heading_days": 4,         # (0.113) one on his way to the edge is given this long
    "lurkers_last_days": 3,            # and all the others: then taken back, whatever the steps before it said
    "lurkers_kept_days": 168,          # one who could not be made to go: nobody is sent for the slider for half a year
}
DAY = 1200
STEPS = (("walk", "told again to go, his posts taken off him"), ("edge", "set down at the map's edge, to walk off it"),
         ("take_back", "taken back in, for a cell"))


def on(cfg, which: str) -> bool:
    c = cfg if isinstance(cfg, dict) else {}
    return c.get("lurkers_on", True) is not False and c.get(f"lurkers_{which}_on", True) is not False


def _set(cfg, k: str):
    return cfg.get(k, CONFIG[k]) if isinstance(cfg, dict) else CONFIG[k]


def _state(memory) -> dict:
    return _d(_d(getattr(memory, "ext", None)).get("lurkers"))


# --- the thief --------------------------------------------------------------------------------

def unseen(row: dict) -> bool:
    """Hidden by DF still, and not within the walls."""
    return row.get("hidden") is True and not row.get("inside")


def near(row: dict, cfg: dict, tiles: str = "lurkers_near") -> bool:
    """Inside, or this near a civilian; unread counts as near."""
    d = row.get("civ_near")
    return bool(row.get("inside")) or not _int(d) or d <= _set(cfg, tiles)


def far(s: dict, cfg: dict) -> set:
    """The snatchers no civilian is near: no alarm for them yet."""
    if not on(cfg, "thief"):
        return set()
    from planner_core import thief_rows
    # (0.118y) one only the pulse knows yet has no civ_near: how near the nearest dwarf is
    return {x["id"] for x in thief_rows(s) if not near(x if _int(x.get("civ_near")) else dict(x, civ_near=x.get("dwarf_near")),
                                                       cfg, "lurkers_alarm_near")}


def _squads(s: dict) -> list:
    return [q for q in _l(_d(s.get("military")).get("squads")) if isinstance(q, dict) and q.get("id") is not None]


def _on_him(s: dict, tid) -> list:
    return [q for q in _squads(s) if q.get("ai_orders") and tid in _l(q.get("kill_ids"))]


def party(s: dict, memory, cfg: dict, rows: list, able: list, have: int = 0) -> list:
    """The squads to send at these thieves, `have` being on them: one that shoots, and the nearest that is a match
    for them (none is: the strongest). One fit squad stays home (the only one: `answer`). (0.114) Beside a match, or after
    one, nobody goes who is none: recruits fill no second place."""
    from planner_core import is_ranged
    from planner_holdfast import _power, _ratio, _target_rows
    foes = _target_rows(s, [x["id"] for x in rows])
    tiles: dict = {}
    for x in rows:
        for r in _l(x.get("squads")):
            if isinstance(r, dict) and _int(r.get("tiles")):
                tiles[r.get("id")] = min(tiles.get(r.get("id"), r["tiles"]), r["tiles"])
    able = list({q["id"]: q for q in able}.values())
    n = min(int(_set(cfg, "lurkers_party")) - have, max(len(able) - 1, 0 if have else 1))
    if n <= 0:
        return []

    def match(q):
        return _ratio(foes, [q], memory) >= _set(cfg, "lurkers_match") if foes else False

    def key(q):
        fit = match(q)
        return (not fit, tiles.get(q["id"], 9999) if fit else 0, -_power(q), q["id"])
    order = sorted(able, key=key)
    if not have and n > 1:
        shoot = next((q for q in order if is_ranged(q) and not key(q)[0]), None)
        if shoot is not None:
            order.remove(shoot)
            order.insert(0, shoot)
    go = order[:n]
    fit = [q for q in go if match(q)]
    return fit if fit or have and any(match(q) for x in rows for q in _on_him(s, x["id"])) else go


def _staying(s: dict, gone: set) -> int:
    """Armed soldiers left at home once the squads `gone` are out: none out at another enemy or on a mission."""
    from planner_military_weres import done_order
    away, n = {_d(r).get("id"): _d(r) for r in _l(_d(s.get("missions")).get("squads"))}, 0
    for q in _squads(s):
        r = _d(away.get(q["id"]))
        if q["id"] in gone or _l(q.get("kill_ids")) and not done_order(q) or _int(r.get("controller")):
            continue
        there, armed = (q.get("members") or 0) - (r.get("away") or 0), _d(q.get("power")).get("armed")
        n += max(0, min(there, armed) if _int(armed) else there)
    return n


def bares(s: dict, cfg: dict, gone) -> bool:
    """(0.114) The owner's rule, a guard of 3 stays home: would these squads outside leave fewer?"""
    return _staying(s, set(gone)) < int(cfg.get("guard_min_soldiers", 3))


def given_up(memory, tid) -> bool:
    return str(tid) in _d(_state(memory).get("off"))


def note(s: dict, memory, cfg: dict) -> None:
    """Before planning: how long each thief outside has been chased, and which chase is over."""
    if not on(cfg, "thief") or "others_on_map" in _d(s.get("_errors")):
        return
    from planner_core import abs_tick, thief_rows
    now, e = abs_tick(s), _state(memory)
    if not _int(now):
        return
    since, off = dict(_d(e.get("since"))), dict(_d(e.get("off")))
    rows = {str(x["id"]): x for x in thief_rows(s)}

    def by(x):                                   # (the pulse has no distances: nothing told, nothing changed)
        return bool(x.get("inside")) or _int(x.get("civ_near")) and near(x, cfg)
    for k, t in list(since.items()):
        if k not in rows or not _int(t) or t > now:
            del since[k]
    for k, t in list(off.items()):
        if k not in rows or by(rows[k]) or not _int(t) or not 0 <= now - t < _set(cfg, "lurkers_again_days") * DAY:
            del off[k]
            since.pop(k, None)
    for k, x in rows.items():
        if not _on_him(s, x["id"]):
            if k not in off:
                since.pop(k, None)
            continue
        if by(x):
            since[k] = now                       # (as long as he is near, no time runs out)
        since.setdefault(k, now)
        if k not in off and now - since[k] >= _set(cfg, "lurkers_chase_days") * DAY:
            off[k] = now
    memory.ext["lurkers"] = dict(e, since=since, off=off)


def spots(s: dict) -> list:
    """The ways in from the surface: [(what, {x, y, z})]."""
    return [(f"way out at x{e['x']} y{e['y']}", {c: e[c] for c in "xyz"})
            for e in _l(_d(s.get("entrances")).get("entrances"))
            if isinstance(e, dict) and e.get("kind") != "cavern" and all(_int(e.get(c)) for c in "xyz")]


def at_way_out(s: dict, q: dict) -> bool:
    p = _d(q.get("stationed"))
    return any(all(p.get(c) == at[c] for c in "xyz") for _w, at in spots(s))


def _way_out(s, cfg, rows, free, proposals, notes) -> None:
    """One within the walls: a squad where he would go out with a child."""
    inside = [x for x in rows if x.get("inside")]
    p = _d(inside[0].get("pos")) if inside else {}
    if not p or not free or any(at_way_out(s, q) for q in _squads(s) if q.get("ai_orders")):
        return
    ways = [(w, at) for w, at in spots(s) if all(_int(p.get(c)) for c in "xyz")]
    if not ways:
        return
    from planner_core import Proposal
    what, at = min(ways, key=lambda w: max(abs(w[1]["x"] - p["x"]), abs(w[1]["y"] - p["y"])) + 3 * abs(w[1]["z"] - p["z"]))
    from planner_holdfast import _power
    q = max(free, key=_power)
    proposals.append(Proposal("thief_watch", {"type": "squad_station", "squad_id": q["id"], **at, "what": what},
                              f"{inside[0].get('name')} is inside: {q.get('name') or 'a squad'} stands at the {what}, "
                              "the nearest to him", 0))


def answer(s: dict, cfg: dict, memory, rows: list, able: list, proposals: list, notes: list) -> bool:
    """The squads at the thieves in sight (planner_threats._thieves, those in a crowd aside). False: none is free,
    or DF counts none as an enemy: the old rule says so and sends whoever has a weapon."""
    from planner_core import Proposal, abs_tick
    hit = [x for x in rows if x.get("kill_ok") is not False]
    if not hit:
        return False
    ids = [x["id"] for x in hit][:10]
    names = ", ".join(f"{x.get('name')} ({x.get('kind')}{', outside' if x.get('inside') is False else ''})" for x in hit[:3])
    out = {q["id"]: q for i in ids for q in _on_him(s, i)}
    over = [x for x in hit if given_up(memory, x["id"])]
    if len(over) == len(hit):
        for q in out.values():
            if q.get("hunting") is None:
                proposals.append(Proposal("squad_recall", {"type": "squad_orders", "squad_id": q["id"], "clear": True},
                                          f"{names}: {_set(cfg, 'lurkers_chase_days')} days after him outside and he runs yet: "
                                          "home, and out again when he comes near", 1))
        notes.append(f"{names}: no more chase over open ground; the squads go when he comes near or in")
        return True
    if over:                                     # (0.118y) one given up is in no order for the others, and no squad on him alone counts as at them
        gone = {x["id"] for x in over}
        hit = [x for x in hit if x["id"] not in gone]
        ids = [x["id"] for x in hit][:10]
        tired = {q["id"]: q for i in gone for q in _on_him(s, i)}
        out = {q["id"]: q for i in ids for q in _on_him(s, i)}
        was = ", ".join(str(x.get("name")) for x in over[:3])
        for q in tired.values():
            if q["id"] not in out and q.get("hunting") is None:
                proposals.append(Proposal("squad_recall", {"type": "squad_orders", "squad_id": q["id"], "clear": True},
                                          f"{was}: {_set(cfg, 'lurkers_chase_days')} days after him outside and he runs yet: "
                                          "home, and out again when he comes near", 1))
        names = ", ".join(f"{x.get('name')} ({x.get('kind')}{', outside' if x.get('inside') is False else ''})" for x in hit[:3])
    now, since = abs_tick(s), _d(_state(memory).get("since"))
    late = any(_int(since.get(str(i))) and now - since[str(i)] >= _set(cfg, "lurkers_more_ticks") for i in ids)
    free = [q for q in able if q["id"] not in out]
    go = [] if out and not (len(out) < _set(cfg, "lurkers_party") and (late or any(near(x, cfg) for x in hit))) \
        else party(s, memory, cfg, hit, free, have=len(out))
    # (0.114) the only fit squad went out after him, the fort left without its guard: it goes at those within the walls alone.
    # (where he is unread, a pulse's row: as one within; known outside at the next full report, it is called home)
    inner, held = [x["id"] for x in hit if x.get("inside") is not False], False       # (all of them; an order holds ten)
    within, known = inner[:10], [x["id"] for x in hit if x.get("inside") is True][:10]
    if len(inner) < len(hit) and bares(s, cfg, [*out, *(q["id"] for q in go)]):
        if within:
            ids = within
            if known and bares(s, cfg, out):     # one out after the other thief comes in too: at him known to be within
                for q in out.values():
                    if q.get("hunting") is None and set(_l(q.get("kill_ids"))) & {x["id"] for x in hit if x.get("inside") is False}:
                        proposals.append(Proposal("squad_attack", {"type": "squad_orders", "squad_id": q["id"], "kill": known},
                                                  f"{names}: fewer than {cfg.get('guard_min_soldiers', 3)} soldiers are at home: "
                                                  f"{q.get('name') or 'the squad'} leaves the one outside for the one within", 0))
        else:
            while go and bares(s, cfg, [*out, *(q["id"] for q in go)]):
                go, held = go[:-1], True
            if not go and not out and not held:
                from planner_threats import _weak_free
                weak = _weak_free(s)                  # (whom the old rule would send)
                held = weak is not None and bares(s, cfg, [weak["id"]])
            home = [q for q in out.values() if q.get("hunting") is None] if bares(s, cfg, out) else []
            for q in home:
                proposals.append(Proposal("squad_recall", {"type": "squad_orders", "squad_id": q["id"], "clear": True},
                                          f"{names}: outside, and fewer than {cfg.get('guard_min_soldiers', 3)} soldiers are at "
                                          "home: back, and at him once he is within the walls", 1))
            if held or home:
                notes.append(f"{names}: no squad goes out: fewer than {cfg.get('guard_min_soldiers', 3)} "
                             "soldiers would be left at home; at him once he is within the walls")
                if not go:
                    return True
    if not go and not out:
        return False
    for q in go:
        proposals.append(Proposal("squad_attack", {"type": "squad_orders", "squad_id": q["id"], "kill": ids},
                                  f"{names} {'in reach of the dwarves' if all(x.get('inside') is False for x in hit) else 'in the fort'}: "
                                  f"send {q.get('name') or 'the squad'}" + (f" with {len(go) - 1} more" if len(go) > 1 else
                                                                            " too" if out else ""), 0))
    if out:
        notes.append(f"{names}: {len(out)} squad(s) after them")
    _way_out(s, cfg, hit, [q for q in free if q not in go], proposals, notes)
    return True


# --- the vampire --------------------------------------------------------------------------------

def leaving(s: dict) -> list:
    return [r for r in _l(_d(s.get("killers")).get("leaving")) if isinstance(r, dict) and _int(r.get("id"))]


def followed(cfg) -> dict:
    """(0.113) The field of the order that says whether he is held to it: none is needed for yes."""
    return {} if on(cfg, "sent") else {"follow": False}


def not_the_next(s: dict, cfg) -> bool:
    """(0.113) For the Growth slider: the last one sent is here yet, or had to be taken back within half a year."""
    if not on(cfg, "sent"):
        return False
    kept = _d(_d(s.get("killers")).get("sent")).get("kept_ticks")
    return any(r.get("any") for r in leaving(s)) or _int(kept) and kept < _set(cfg, "lurkers_kept_days") * DAY


TRY = {"flags": "DF's flags alone", "company": "his company and work ended", "countdown": "the countdown at 0", "station": "the edge as his station",
       "no_civ": "no civilisation", "edge": "set down at the edge", "edge_no_civ": "set down at the edge, no civilisation"}


def doing(r: dict) -> str:
    """What the last look saw of him."""
    edge = f"{r['edge']} tiles from the map's edge" if _int(r.get("edge")) else ""
    what = "on his way off the map" if r.get("heading") else f"busy with {r['act']}" if r.get("act") else ""
    more = f"taken from what he did {r['ended']} times" if _int(r.get("ended")) else ""
    more += f"{', ' if more else ''}set back at the edge {r['set_back']} times" if _int(r.get("set_back")) else ""
    now = f"trying: {TRY.get(r['try'], r['try'])}" if isinstance(r.get("try"), str) else ""
    return "; ".join(x for x in (what, edge, more, now, "he has a living child" if r.get("child") else "") if x)


def walls(cfg) -> bool:
    return on(cfg, "vampire") and on(cfg, "wall")


def walled_ids(s: dict, sure: bool = False) -> set:
    """(0.115) The vampires behind a built wall now. sure: only those the game read as shut in at this look."""
    return {c.get("unit_id") for c in _l(_d(s.get("killers")).get("cells"))
            if isinstance(c, dict) and c.get("kind") == "vault" and (c.get("shut") is True if sure else c.get("shut") is not False) and _int(c.get("unit_id"))}


def where_kept(s: dict, r: dict, cfg) -> str:
    """Where this vampire is held, in plain words."""
    c = next((c for c in _l(_d(s.get("killers")).get("cells")) if isinstance(c, dict) and c.get("unit_id") == r.get("id")), None)
    if r.get("id") in walled_ids(s):
        return ("walled in for good behind a built wall: no job, no visitors (a vampire neither eats nor drinks); let out only "
                "if they hunger or the curse is gone")
    if r.get("hungered"):
        return "in a cell with a door, with food and drink: behind a wall they hungered, so to DF they are no vampire"
    door = "in a cell behind a locked door" if c else "to be locked in a cell"
    return door + (" until the walled cell being dug for them is ready; then walled in for good" if walls(cfg) else " for good") \
        + " (a vampire neither eats nor drinks)"


def for_a_cell(r: dict) -> str:
    """Why this vampire is locked in and not sent away ("": he is sent)."""
    if r.get("kept"):
        return "sent away once, he did not go"
    if r.get("office"):
        return "he holds an office, which can't be sent away with him"
    if not r.get("citizen"):
        return "a resident, who can't be sent away"
    return ""


def undead(u: dict, cfg: dict) -> dict:
    """The threats' undead without the vampires: they strike at sleepers only, and Inod, sent away, had the alarm up
    for seven days as "the walking dead (...) near the dwarves", in both runs."""
    rows = _l(u.get("list"))
    left = [x for x in rows if not (isinstance(x, dict) and x.get("vampire") and not x.get("invader") and not x.get("great"))]
    if len(left) == len(rows) or not on(cfg, "vampire"):
        return u
    n = u.get("undead")
    return dict(u, list=left, **({"undead": max(0, n - len(rows) + len(left))} if _int(n) else {}))


def not_sent(s: dict, cfg: dict) -> set:
    if not on(cfg, "vampire"):
        return set()
    return {r.get("id") for r in _l(_d(s.get("killers")).get("list"))
            if isinstance(r, dict) and r.get("kind") == "vampire" and for_a_cell(r)}


def _next(s: dict, ctx, r: dict, i: int, due: bool) -> tuple:
    """(0.113) Which step, and is it due? One asked for a day ago that the bridge does not have as taken was refused: the
    next (game 4: the first of three refused for 20 days). After three days the last, and that one is asked for every day."""
    if not due:
        return i, due
    last, now = len(STEPS) - 1, (s["date"]["year"] * 403200 + s["date"]["tick"]) if _d(s.get("date")).get("year") is not None else None
    if (r.get("ticks") or 0) >= _set(ctx.cfg, "lurkers_last_days") * DAY:
        i = last
    if not _int(now):
        return i, True
    sent = now - (r.get("ticks") or 0)
    mine = {k: t for k, t in _d(_d(_state(ctx.memory).get("asked")).get(str(r["id"]))).items() if _int(t) and sent <= t <= now}
    wait = _set(ctx.cfg, "lurkers_step_ticks")
    while i < last and _int(mine.get(STEPS[i][0])) and now - mine[STEPS[i][0]] >= wait:
        i += 1
    if _int(mine.get(STEPS[i][0])) and now - mine[STEPS[i][0]] < wait:
        return i, False
    return i, True


def note_asked(action: dict, reply: dict, memory, now) -> None:
    """The step went to the bridge (whatever it said): asked for. One held back by the planner was not (0.113 review)."""
    ext, a = getattr(memory, "ext", None), _d(action)
    if a.get("type") != "expel_dwarf" or a.get("step") not in {k for k, _w in STEPS} or not isinstance(ext, dict) or not _int(now):
        return
    e = _state(memory)
    all_ = {k: v for k, v in _d(e.get("asked")).items() if any(_int(t) and 0 <= now - t < 28 * DAY for t in _d(v).values())}
    k = str(a.get("unit_id"))
    all_[k] = dict(_d(all_.get(k)), **{a["step"]: now})
    ext["lurkers"] = dict(e, asked=all_)


def _due_back(s: dict, ctx, r: dict) -> bool:
    """Not asked for within the last day."""
    from planner_core import abs_tick
    now, t = abs_tick(s), _d(_d(_state(ctx.memory).get("asked")).get(str(r["id"]))).get("take_back")
    return not (_int(now) and _int(t) and 0 <= now - t < _set(ctx.cfg, "lurkers_step_ticks"))


def leaving_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    """One sent away and still on the map: the next step."""
    from planner_core import Proposal
    names, held = [k for k, _w in STEPS], on(ctx.cfg, "sent")
    for r in leaving(s):
        if not (held if r.get("any") else on(ctx.cfg, "vampire")):       # (0.113 review: each by its own switch)
            continue
        if r.get("back"):                        # (0.115) he had gone, and is here once more
            if walls(ctx.cfg):
                notes.append(f"{r.get('name') or 'a vampire'}, a vampire sent away, has come back: taken in, to be walled in for good")
                if _due_back(s, ctx, r):
                    proposals.append(Proposal("cursed", {"type": "expel_dwarf", "unit_id": r["id"], "step": "take_back"},
                                              f"{r.get('name') or 'a vampire'} (a vampire) came back: taken back in, for his walled cell", 1))
            continue
        who, days = r.get("name") or ("a dwarf" if r.get("any") else "a vampire"), (r.get("ticks") or 0) // DAY
        kind = "" if r.get("any") else ", a vampire,"
        i = names.index(r["step"]) + 1 if r.get("step") in names else 0
        age = r.get("step_ticks") if r.get("step") else r.get("ticks")
        saw = doing(r) if held else ""
        notes.append(f"{who}{kind} was sent away {days} day(s) ago and is still here"
                     + (" (no way to the map's edge for him)" if r.get("no_edge") and r.get("step") == "edge"
                        else f" ({STEPS[i - 1][1]})" if i else "") + (f": {saw}" if saw else ""))
        if held and r.get("heading") and r.get("edge") != 0 and _int(age) and age < _set(ctx.cfg, "lurkers_heading_days") * DAY:
            continue                             # (0.113) he walks: 140 tiles are more than a day
        due = _int(age) and age >= _set(ctx.cfg, "lurkers_step_ticks")
        if held and i == len(STEPS):
            i -= 1                               # (taken back, and no citizen all the same: once more)
        if held and i < len(STEPS):
            i, due = _next(s, ctx, r, i, due)
        if i < len(STEPS) and due:
            what = "taken back in, one of the fort again" if r.get("any") and names[i] == "take_back" else STEPS[i][1]
            proposals.append(Proposal("cursed", {"type": "expel_dwarf", "unit_id": r["id"], "step": names[i], **({} if held else {"hold": False}), **({"no_civ": False} if held and _set(ctx.cfg, "lurkers_no_civ_on") is False and names[i] != "take_back" else {})},
                                      f"{who}{' (a vampire)' if kind else ''} did not go: {what}", 1))
