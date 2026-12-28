"""(0.110 3.4) Finished means finished (lua/ai-feat-finished.lua).

The night of 24 Dec: 162 of 323 levels were closed with 1,242 pieces unbuilt, and with its level off the list
a piece had nobody to ask for it. Every unfinished building now has a level, an age, a cause and an owner:

  cause      (planner_built.blocker)            owner
  parts      a part is short                    the orders (planned_parts, built_again)
  workers    nobody has the labour              the labour rule (built_again)
  reach      no dwarf can get there             the digging; a level's piece is taken off after finished_drop_days
  mark       a smoothing mark under it          the marks (f_marks)
  idle       its parts are there, nobody comes  here: done first from finished_first_days on; placed again at 28
                                                days (built_again, for a level's furniture too)
             (0.111) one on no level (a lever, a gate's piece, a shop on free floor) is done first likewise; a statue
             or a chest that never got its parts in finished_end_days is taken off
  building   a dwarf is on it                   nobody needs to do anything

A closed level is `whole` only when the map shows nothing unbuilt in it and its room has a zone. What was set
aside to be smoothed is no longer kept as a heap (f_smooth): the halls' own reading asks for it.
The list for others: s["_unbuilt"] = [{id, kind, days, cause, owner, level, level_kind, closed}].
"""

from __future__ import annotations

from digest import _d, _l
import planner_guard_first as guard_first
from planner_core import TICKS_PER_DAY, Proposal
from util import int_or_none as _int

CONFIG = {
    "finished_on": True,
    "finished_first_days": 5,      # its parts there and nobody building so long: its job goes first (0.118y: 10 till then. The states of
                                   # 26 and 27 Dec: a builder at 14% of those 5 to 9 days old, 17% of the older ones: waiting brings nobody)
    "finished_again_days": 7,      # ...asked again
    "finished_first_tries": 3,     # (0.113) ...so often; one still unbuilt then is not a matter of turns, and no longer rides along with the rest
    "finished_say_days": 60,       # unbuilt so long: said with its cause
    "finished_drop_days": 168,     # a level's piece unbuilt so long...
    "finished_end_days": 336,      # (0.111) a statue, a chest... whose parts never came in so long: taken off, its level is whole without it
    "finished_cut_days": 84,       # ...and out of every dwarf's reach at every look for so long: taken off
}
CONFIG.update(guard_first.CONFIG)  # (0.114) gates, levers, traps and engines before the furniture
TURN_DAYS = 3                      # (0.117) one piece in so many days takes a place before the orders (its mark's own lease)
OWNER = {"parts": "the orders", "workers": "the labour rule", "reach": "the digging", "mark": "the smoothing marks",
         "idle": "the list of what is built first", "building": "", "unknown": "nobody yet"}
SPARE = ("Statue", "Cabinet", "Box", "Armorstand", "Weaponrack", "Bookcase")      # lua SPARE: a room does without
KEEP = ("Well", "Hatch", "Trap", "Lever", "Floodgate", "Door", "Bridge", "Support", "Cage", "Coffin")


def _section(s: dict) -> dict:
    x = _d(s.get("finished"))
    return {} if x.get("error") or "finished" in _d(s.get("_errors")) else x


def unbuilt(s: dict) -> list:
    """Every unfinished building, joined to its level; [] when one of the two sections was not read."""
    from planner_built import _read, blocker
    x = _section(s)
    if not x or not _read(s, "built_watch"):
        return []
    levels, out = _d(x.get("pieces")), []
    for r in _l(s["built_watch"].get("list")):
        if not isinstance(r, dict) or not isinstance(r.get("days"), (int, float)):
            continue
        cause, thing = blocker(r)
        if cause == "idle" and "smooth" in str(r.get("why")):
            cause, thing = "mark", ""
        lv = _d(levels.get(str(r.get("id"))))
        out.append({"id": r.get("id"), "kind": r.get("trap") or r.get("kind"), "days": int(r["days"]), "cause": cause,
                    "thing": thing, "owner": OWNER.get(cause, "nobody yet"), "level": lv.get("level"), "level_kind": lv.get("kind"),
                    "closed": lv.get("closed") is True, "sure": lv.get("sure") is True, "held": r.get("suspended") is True or r.get("nojob") is True or r.get("kept") in ("site", "parts"),
                    "x": r.get("x"), "y": r.get("y"), "e": r.get("e"), "own": r.get("own") is True})
    return out


def cut_since(s: dict, rows: list, ext: dict, now: int) -> dict:
    """{id: tick}: since when each piece has been out of reach at every look; once in reach, its clock starts anew."""
    from planner_built import _read
    was = _d(ext.get("cut"))
    if not _section(s) or not _read(s, "built_watch"):
        return was
    more = {str(i) for i in _l(_d(s.get("built_watch")).get("more"))}
    new = {k: t for k, t in was.items() if k in more and isinstance(t, int) and t <= now}     # (not among the rows: not looked at)
    for r in rows:
        if r["cause"] == "reach":
            t = was.get(str(r["id"]))
            new[str(r["id"])] = t if isinstance(t, int) and t <= now else now
    ext["cut"] = new
    return new


def seal_doors(s: dict) -> set:
    """(0.112) The doors and hatches of the cavern seal not built yet: B's rescue stair, the caverns' way in, waited over
    17 days for a builder with its cover there, a forgotten beast about in that cavern."""
    rows = [r for r in _l(_d(s.get("seal_walls")).get("rows")) if isinstance(r, dict) and r.get("unbuilt")]
    rows += [r for r in _l(_d(_d(s.get("threats")).get("openings")).get("list")) if isinstance(r, dict) and r.get("kind") == "gate" and r.get("built") is False]
    return {r.get("door", r.get("id")) for r in rows} - {None}


def beds_wanted(s: dict, rows: list) -> set:
    """(0.118c) The bedrooms' beds while a household has no room: before the chests and cabinets placed with them. The Merchant
    city of 26 Dec (0.116): six beds placed on day 84, asked for behind three chests and a cabinet, one stood on day 121."""
    h = _d(s.get("homes"))
    if h.get("error") or "homes" in _d(s.get("_errors")) or not (_int(h.get("rooms_wanted")) or 0) > 0:
        return set()
    return {r["id"] for r in rows if r["kind"] == "Bed" and r["level_kind"] == "bedrooms"}


def finished_rule(s, ctx, proposals, notes) -> None:
    x, cfg = _section(s), {k: ctx.cfg.get(k, v) for k, v in CONFIG.items()}
    if not x:
        return
    if x.get("mode") is not True:
        proposals.append(Proposal("finished_mode", {"type": "finished_mode", "on": True},
                                  "a level counts as finished when nothing in it is unbuilt (finished_on)", 6))
    once = guard_first.on(cfg) and cfg["finished_guard_at_once_on"] is not False
    want = {"at_once": once, "parts": guard_first.on(cfg) and cfg["finished_guard_parts_on"] is not False}
    also = {k: v for k, v in want.items() if isinstance(x.get(k), bool)}      # (0.115; an older bridge has none of them)
    if x.get("mode") is True and any(x[k] != v for k, v in also.items()):
        proposals.append(Proposal("finished_mode", {"type": "finished_mode", "on": True, **also},
                                  "what guards the fort, and its parts, are asked for in the game itself, as finished_guard_at_once_on "
                                  "and finished_guard_parts_on say", 6))
    rows = s["_unbuilt"] = unbuilt(s)
    ext = ctx.memory.ext["finished"]
    mine = [r for r in rows if r["level_kind"] and r["level_kind"] != "well"]
    # (0.118c) the trade depot is no level's piece, so it stood last of twelve: game 8's Garden fort had it on day 157, ordered on day 99
    seal, beds, depot = seal_doors(s), beds_wanted(s, rows), {r["id"] for r in rows if r["kind"] == "TradeDepot"}
    guards = guard_first.built_rule(s, ctx, rows, seal, proposals) if x.get("mode") is True else set()
    late = sorted((r for r in rows if r["kind"] != "Construction" and r["cause"] == "idle" and not r["held"] and r["id"] not in guards
                   and (r["days"] >= cfg["finished_first_days"] or r["id"] in seal or r["id"] in depot and r["days"] >= 7)),
                  key=lambda r: (r["id"] not in seal, r["id"] not in depot, r["id"] not in beds, not r["closed"], -r["days"], r["id"]))
    # (0.113) B y257: one well by the pond asked for ten times in 97 days, and five asks for pieces beside it read "never" with it
    tried = _d(ext.get("tries"))
    spent_ = [r for r in late if r["id"] not in seal and (_int(tried.get(str(r["id"]))) or 0) >= cfg["finished_first_tries"]]
    if spent_:
        late = [r for r in late if r not in spent_]
        notes.append("; ".join(f"the {r['kind']} at x{r['x']} y{r['y']} elevation {r['e']} was put first {cfg['finished_first_tries']} times in {r['days']} days "
                               "and nobody came: not asked again" for r in spent_[:3]))
    late = late[:12]                    # (after the spent ones are out: twelve of those kept every later piece from its turn)
    at = ext.get("first_at")
    again = 1 if any(r["id"] in seal for r in late) else cfg["finished_again_days"]
    due = not isinstance(at, int) or not 0 <= ctx.now - at < again * TICKS_PER_DAY
    if late and due and x.get("mode") is True:
        loose = any(r not in mine for r in late)
        proposals.append(Proposal("pieces_first", {"type": "pieces_first", "ids": [r["id"] for r in late], **({"any": True} if loose else {})},
                                  f"{len(late)} piece(s) {'ordered' if loose else 'of furniture'} have their parts and nobody has come to build them (a "
                                  f"{late[0]['kind']} for {late[0]['days']} days): they are done first", 4))
    # (0.117) one that only waited for a place gets one before the orders' own, one piece in TURN_DAYS
    waits, at = [r for r in late if str(r["id"]) in _d(ext.get("no_place"))], ext.get("turn_at")
    if waits and not (late and due) and x.get("mode") is True and (not isinstance(at, int) or not 0 <= ctx.now - at < TURN_DAYS * TICKS_PER_DAY):
        r = min(waits, key=lambda w: (w["id"] not in seal, w["id"] not in depot, w["id"] not in beds, _int(_d(ext.get("turned")).get(str(w["id"]))) or 0))      # (whose last turn is longest ago)
        proposals.append(Proposal("pieces_first", {"type": "pieces_first", "ids": [r["id"]], "turn": True, **({"any": True} if r not in mine else {})},
                                  f"the {r['kind']} at x{r['x']} y{r['y']} elevation {r['e']} has its parts, {r['days']} days: there was no place for it "
                                  "among the jobs done first; it goes before the orders now", 4))
    cut = cut_since(s, rows, ext, ctx.now)
    lost = [r for r in mine if r["sure"] and r["cause"] == "reach" and r["days"] >= cfg["finished_drop_days"] and r["kind"] not in KEEP
            and ctx.now - cut.get(str(r["id"]), ctx.now) >= cfg["finished_cut_days"] * TICKS_PER_DAY]
    at = ext.get("drop_at")         # (one the game refused is not asked for again every cycle)
    if lost and x.get("mode") is True and (not isinstance(at, int) or not 0 <= ctx.now - at < cfg["finished_again_days"] * TICKS_PER_DAY):
        proposals.append(Proposal("pieces_drop", {"type": "pieces_drop", "ids": [r["id"] for r in lost[:12]]},
                                  f"{len(lost)} piece(s) stand where no dwarf has been able to get for {cfg['finished_cut_days']} "
                                  "days: taken off their levels", 6))
    spent = [r for r in mine if r["sure"] and r["kind"] in SPARE and r["cause"] in ("parts", "idle") and r["days"] >= cfg["finished_end_days"]]
    # (0.111: a clock of its own: one lost piece the game never lets go kept every spent one waiting)
    asked, at = any(_d(p.action).get("type") == "pieces_drop" for p in proposals), ext.get("spent_at")
    if spent and not asked and x.get("mode") is True and (not isinstance(at, int) or not 0 <= ctx.now - at < cfg["finished_again_days"] * TICKS_PER_DAY):
        spent.sort(key=lambda r: (-r["days"], r["id"]))
        proposals.append(Proposal("pieces_drop", {"type": "pieces_drop", "ids": [r["id"] for r in spent[:12]], "spent": True},
                                  f"{len(spent)} piece(s) a room does without (a {spent[0]['kind']} for {spent[0]['days']} days) never got "
                                  "built: taken off, their levels are finished without them", 6))
    old = sorted((r for r in rows if r["days"] >= cfg["finished_say_days"] and r["cause"] != "building"), key=lambda r: -r["days"])
    if old:
        notes.append(f"{len(old)} building(s) unbuilt for {cfg['finished_say_days']} days or more: " + "; ".join(
            f"{r['kind']} at x{r['x']} y{r['y']} elevation {r['e']}" + (f" ({r['level_kind']} level {r['level'] or ''}".rstrip() + ")" if r["level_kind"] else "")
            + f", {r['days']} days: {r['cause']}{' ' + r['thing'] if r['thing'] else ''}, with {r['owner']}" for r in old[:4]))


def record(action, reply, memory, now) -> None:
    if _d(action).get("type") == "pieces_first" and action.get("guard"):
        return guard_first.record(action, reply, memory, now)
    if _d(action).get("type") == "pieces_first" and _d(reply).get("ok") and not action.get("dry_run"):
        e = _d(getattr(memory, "ext", None)).setdefault("finished", {})
        took = _l(reply.get("ids") or action.get("ids"))                                              # (those the bridge took)
        # (0.117) a try is one that was done first; one that found no place there was never tried (26 Dec: 310 of 630)
        on = took if not isinstance(reply.get("on"), list) else [i for i in took if i in reply["on"]]
        n = {str(i): (_int(_d(e.get("tries")).get(str(i))) or 0) + 1 for i in on}
        gone = {str(i) for i in took}
        e["no_place"] = dict(list({**{k: t for k, t in _d(e.get("no_place")).items() if k not in gone},
                                   **{str(i): int(now) for i in took if i not in on}}.items())[-60:])
        e["tries"] = dict(list({**{k: v for k, v in _d(e.get("tries")).items() if k not in n}, **n}.items())[-60:])
    k = {"pieces_first": "first_at", "pieces_drop": "drop_at"}.get(_d(action).get("type"))
    if k == "drop_at" and _d(action).get("spent"):
        k = "spent_at"
    if k == "first_at" and _d(action).get("turn"):
        k = "turn_at"
        e = _d(getattr(memory, "ext", None)).setdefault("finished", {})
        e["turned"] = dict(list({**_d(e.get("turned")), **{str(i): int(now) for i in _l(action.get("ids"))}}.items())[-60:])
    if k and not _d(action).get("dry_run"):
        _d(getattr(memory, "ext", None)).setdefault("finished", {})[k] = now


def journal(s, memory) -> list:
    """A closed level that still lacks something, once, and once more when it is whole."""
    x = _section(s)
    if not x or not isinstance(x.get("closed"), int):
        return []
    ext = _d(getattr(memory, "ext", None)).setdefault("finished", {})
    was, out, now = _d(ext.get("open")), [], {}
    for r in _l(x.get("levels")):
        if not isinstance(r, dict) or _int(r.get("id")) is None:
            continue
        k, left = str(r["id"]), _int(r.get("left")) or 0
        now[k] = left
        if k not in was:
            kinds = ", ".join(f"{n} {t}" for t, n in sorted(_d(r.get("kinds")).items()))
            out.append({"kind": "level", "state": "closed_unfinished", "id": r["id"], "level": r.get("kind"), "left": left,
                        "text": f"the {r.get('kind')} level (project {r['id']}) is off the list but not finished: "
                                + (f"{left} piece(s) unbuilt ({kinds})" if left else "its room has no zone")})
    for k in was:
        if k not in now:
            out.append({"kind": "level", "state": "whole", "id": int(k), "text": f"level {k} is finished now: nothing in it is unbuilt"})
    ext["open"] = dict(list(now.items())[:60])
    return out[:8] + guard_first.hours_journal(x, ext)


def off(s, ctx, proposals, notes) -> None:
    if _section(s).get("mode") is True:
        proposals.append(Proposal("finished_mode", {"type": "finished_mode", "on": False}, "finished_on is off", 6))


FEATURE = {
    "name": "finished",
    "config": CONFIG,
    "rules": [("late", finished_rule), ("late", guard_first.stock_rule)],
    "off": off,
    "record": record,
    "journal": journal,
    "classes": {"finished_mode": "expansion", guard_first.RULE: "defence", "pieces_first": "expansion", "pieces_drop": "expansion"},
    "sections": {"finished": {}},
    "limit_exempt": [guard_first.RULE],      # once a day, and it adds no work
    "words": {"finished_mode": "when a level counts as finished", "pieces_first": "build the waiting furniture first",
              "pieces_drop": "take off furniture nobody can get to"},
    "themes": {guard_first.RULE: "the gates and their traps", "pieces_first": "finish what was ordered", "pieces_drop": "finish what was ordered"},
}
