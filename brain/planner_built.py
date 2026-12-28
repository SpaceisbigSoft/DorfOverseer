"""(0.106 built) Every building the AI ordered is followed until it stands.

5 Dec run (124 season reports, six forts, five years): weapon traps behind the
gates waited for "1 Trapcomp" in 98 of them, to the end, while every journal row
said ok. Nothing ordered the part, and nothing noticed. So:

  * `trap_parts`: the blades of planned weapon traps are ordered: spiked balls of
    wood at the carpenter's (three stabs each, and no bar taken from the
    soldiers), else metal the soldiers don't use at the forge.
  * `parts_filter`: a trap whose parts can't come is asked for as a stone-fall
    trap (a boulder and a mechanism); no new traps while a lever's link waits
    for mechanisms (planned traps take them as they are made).
  * `follow`: one check for whatever is unfinished, not one per kind of building.
    The bridge's `built_watch` gives each one's age and what it waits for (its
    parts, a way there, someone with the labour, a suspended job, a builder);
    an older bridge's `planned` list, aged here, does for parts. What stands
    unfinished past `built_days` is "overdue": said in the journal and the
    suggestion inbox (brain/built_inbox.py) with the blocker by name, and tried
    another way, twice at most:
      parts     the part ordered; then a weapon trap as a stone-fall trap, any
                other in another material (planner_building_stores.stuck_fallback)
      workers   the labour given to a dwarf
      idle      (suspended, or parts at hand and nobody comes) placed again, once; a level's furniture first has its
                turns among the jobs done first (f_finished)
      reach     only said: the way there is the digging rules' work

State, memory.ext["built"]: a {id: day first seen}, for an older bridge only;
g {group: {d, n, w, s, ids}}: overdue since day d, the last try at real second w,
said on day s; t {id: [tries, day of the last]}: each building's own tries, kept
till it stands or is gone; p the try sent now; say: journal lines to write;
modern: this bridge has built_watch (one unread then says nothing).
"""

from __future__ import annotations

import json
import re

from built_inbox import NEVER_DAYS
from digest import _d, _l
from planner_core import (Proposal, TICKS_PER_DAY, _best_metal, _has_shop, abs_tick, free_stock,
                          queued, stuck_hold_days)
from planner_switch import wall_now
from real_hold import hold_s
from util import is_num

__all__ = ["CONFIG", "TRAP_RECIPES", "PARTS", "trap_parts", "parts_can_come", "parts_rule", "parts_filter", "rows",
           "blocker", "groups", "follow_rule", "record", "journal", "first_rule", "spare_for_link", "link_order", "shop_waits"]

CONFIG = {
    "built_on": True,
    "built_trap_parts": True,           # order the blades of planned weapon traps
    "built_wood_keep": 20,              # ...leaving this many logs
    "built_batch": 10,                  # ...at most this many at once
    "built_stonefall": True,            # stone-fall traps where the blades can't come
    "built_links_first": True,          # no new traps while a lever link waits for mechanisms
    "built_first_on": True,             # (0.109) wells, levers and gate pieces before traps in buildingplan's queues
    "built_first_cooldown_ticks": 1200,
    "built_spare_on": True,             # ...a gate's link takes the mechanisms idle traps hold; its order goes at once
    "built_follow": True,               # the planned-to-built check
    "built_days": 28,                   # unfinished this long: overdue
    "built_again_days": 14,             # the second way this long after the first
    "built_again_late_days": 84,        # (0.118y) a level's piece that never had its turn among the first is placed again only then
    "built_real_seconds": 900,          # ...and this many real seconds
    "built_say_days": 84,               # said again a season on
    "built_scholar_without_paper": 1,   # planner_health.scholars_wanted (0: none, as before)
    "built_cistern_again": True,        # planner_water_facts.cistern_again_why, act_survey_water
    "built_water_fixes": True,          # irrigation's joined plots, the magma shop beside its pit
    "built_cistern_days": 84,
    "built_cistern_slower": True,       # (0.109.1) each such search in vain doubles the wait for the next (16 times at most)
    "built_cistern_real_minutes": 30,
}
TRAP_RECIPES = ("wooden_trap_balls", "metal_trap_blades")
# what buildingplan waits for beyond planner_building_stores.PLANNED_RECIPES -> (recipe, the ones that count)
PARTS = {"box": ("stone_chest", {"stone_chest", "wooden_chest", "metal_chest", "glass_chest"}),
         "armorstand": ("stone_armor_stand", {"stone_armor_stand", "wooden_armor_stand", "metal_armor_stand"}),
         "weaponrack": ("stone_weapon_rack", {"stone_weapon_rack", "wooden_weapon_rack", "metal_weapon_rack"}),
         "statue": ("stone_statue", {"stone_statue", "metal_statue"}),
         "bookcase": ("stone_bookcase", {"stone_bookcase", "wooden_bookcase"}),
         "floodgate": ("stone_floodgate", {"stone_floodgate"})}
AGAIN = {"Door", "Bed", "Table", "Chair", "Cabinet", "Box", "Statue", "Armorstand", "Weaponrack", "Coffin",
         "StoneFallTrap", "WeaponTrap", "CageTrap"}      # lua/ai-feat-built.lua's AGAIN and TRAPS
GROUPS_MAX = 10
IDS_KEPT = 12            # ids kept of a group
TRIED_MAX = 100
TRIES = 2
_WANT = re.compile(r"^\s*(\d+)\s+(.+?)\s*$")


def _ext(memory) -> dict:
    e = getattr(memory, "ext", None)
    if not isinstance(e, dict):
        e = memory.ext = {}
    return e.setdefault("built", {})


# --- the parts of weapon traps -----------------------------------------------------------------

def _held(recipe: str, memory, cfg: dict, now: int) -> bool:
    """This recipe's order was cancelled as stuck and its hold still runs."""
    sc = _d(_d(getattr(memory, "stuck_cancelled", None)).get(recipe))
    return isinstance(sc.get("tick"), int) and 0 <= now - sc["tick"] < stuck_hold_days(sc, cfg) * TICKS_PER_DAY


def _way(s: dict, memory, cfg: dict, now: int, n: int) -> tuple[dict | None, str]:
    """The order for n trap components, or None and why not."""
    b = _d(s.get("buildings"))
    n = max(1, min(n, int(cfg.get("built_batch", 10))))
    why = []
    from planner_moods import reach_wood              # (logs behind a shut gate are none to spare)
    logs = min(int(_d(s.get("stocks")).get("wood") or 0), reach_wood(s)) - int(cfg.get("built_wood_keep", 20))
    if not _has_shop(b, "Carpenters"):
        why.append("no carpenter's workshop")
    elif logs < 1:
        why.append("no logs to spare")
    elif _held("wooden_trap_balls", memory, cfg, now):
        why.append("the wooden ones' order got stuck")
    else:
        return {"type": "work_order", "recipe": "wooden_trap_balls", "amount": min(n, logs)}, ""
    if not _has_shop(b, "MetalsmithsForge"):
        why.append("no forge")
    elif _held("metal_trap_blades", memory, cfg, now):
        why.append("the metal ones' order got stuck")
    else:
        from planner_building_stores import spare_metal
        for k in (n, 3, 1):                           # a metal the soldiers don't use first, then one blade of theirs
            m = spare_metal(s, cfg, k) if k <= n else None
            if m:
                return {"type": "work_order", "recipe": "metal_trap_blades", "amount": k, "material": f"INORGANIC:{m}"}, ""
        m = _best_metal(s, 6)
        if m:
            return {"type": "work_order", "recipe": "metal_trap_blades", "amount": 1, "material": m}, ""
        why.append("no metal to spare")
    return None, ", ".join(why)


def _wanted(s: dict) -> int:
    from planner_building_stores import planned_wants
    return int(planned_wants(s).get("trapcomp") or 0)


def _free_parts(s: dict) -> int | None:
    """Trap components free in the fort; None when the report doesn't say (no scan yet, a failed read)."""
    v = _d(s.get("killzones")).get("trap_weapons")
    return v if isinstance(v, int) and not isinstance(v, bool) else None


def trap_parts(s: dict, memory, cfg: dict) -> tuple[dict | None, int, str]:
    """(the order to place now or None, components short, why none)."""
    free = _free_parts(s)
    short = _wanted(s) - (free or 0)
    if short <= 0:
        return None, 0, ""
    # (0.107) the made ones uncounted: a finished order would be made again and again, a log each time
    at, day = _ext(memory).get("parts"), abs_tick(s) // TICKS_PER_DAY
    if free is None and is_num(at) and 0 <= day - at < int(cfg.get("built_days", 28)):
        return None, short, "ordered lately, and how many are in store could not be read"
    if queued(s, set(TRAP_RECIPES)):
        return None, short, "on order"
    act, why = _way(s, memory, cfg, abs_tick(s), short)
    return act, short, why


def parts_can_come(s: dict, memory, cfg: dict) -> bool:
    """Trap components are here, on order, or could be ordered now."""
    if (_free_parts(s) or 0) > _wanted(s) or queued(s, set(TRAP_RECIPES)):
        return True
    return _way(s, memory, cfg, abs_tick(s), 1)[0] is not None


def parts_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    if not ctx.cfg.get("built_trap_parts", True):
        return
    act, short, why = trap_parts(s, ctx.memory, ctx.cfg)
    if act is None:
        if short and why != "on order":
            notes.append(f"{short} weapon trap(s) wait for a spiked ball or blade: {why}")
        return
    if any(_d(p.action).get("recipe") in TRAP_RECIPES for p in proposals):
        return
    what = ("spiked ball(s) of wood at the carpenter's" if act["recipe"] == "wooden_trap_balls" else
            f"giant axe blade(s) of {act['material'].split(':')[-1].lower().replace('_', ' ')}")
    proposals.append(Proposal("built_parts", act,
                              f"{short} weapon trap(s) are planned and nothing makes the part they strike with: "
                              f"{act['amount']} {what}", 5, True))       # after the levers (4), before new traps (6)


def _links_short(s: dict) -> int:
    """Mechanisms short for the levers and links waiting (0: none short, or not known)."""
    from planner_mechanisms import mechanism_demand
    free = free_stock(s, "mechanisms")
    at_gate = _d(s.get("entrances")).get("free_mechanisms")
    if isinstance(at_gate, int) and not isinstance(at_gate, bool):
        free = min(free, at_gate)
    return max(0, sum(n for what, n, _ in mechanism_demand(s) if what != "the rest") - max(0, free))


def spare_for_link(s: dict, cfg: dict, free) -> bool:
    """(0.109) The 2 mechanisms of a gate's link are there once the AI's planned traps that wait for another part let
    theirs go (23 Dec: A's gate 5 weeks, D's 7 without a lever; A's traps held 10 mechanisms and waited for blades)."""
    n = _d(s.get("built_watch")).get("spare")
    return bool(cfg.get("built_on", True) and cfg.get("built_spare_on", True) and _read(s, "built_watch")
                and is_num(n) and is_num(free) and free < 2 <= free + n)


def link_order(p, s: dict, cfg: dict) -> int:
    """(0.109) Mechanisms short for a lever's link, when p orders them; else 0. Such an order waits neither for the
    stone other orders have claimed (cups, blocks: a mechanism takes one boulder) nor for an old stuck cancel."""
    from planner_guard_first import order_short
    guard = order_short(p, s, cfg)                  # (0.114) and for the traps, the engines and the few kept in store
    if guard:
        return guard
    if (p.rule not in ("mechanisms", "mechanism_stock") or _d(p.action).get("recipe") != "mechanisms"
            or not (cfg.get("built_on", True) and cfg.get("built_spare_on", True))):
        return 0
    return _links_short(s)


FIRST_KINDS = ("Bridge", "Floodgate", "Hatch", "Door", "Well", "Lever")       # the most needed first
FIRST_TRIES = 3
FIRST_REST_DAYS = 28


def first_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    """(0.109) buildingplan hands each part to whoever asked first: a well placed after eleven weapon traps got the
    twelfth mechanism (5 and 23 Dec: wells 57 to 135 days on their mechanism, no water in winter). What the fort
    lives by goes to the front whenever something else stands before it."""
    if not ctx.cfg.get("built_first_on", True) or not _read(s, "built_watch"):
        return
    rs = [r for r in _l(s["built_watch"].get("first")) if isinstance(r, dict) and r.get("id") is not None
          and r.get("kind") in FIRST_KINDS and isinstance(r.get("q"), dict)]
    seats: dict = {}
    for r in rs:
        for thing, q in r["q"].items():
            if is_num(q):
                seats.setdefault(thing, []).append((q, r))
    behind = {}                                                # (they fill the first places among themselves: nothing to do)
    for thing, qs in seats.items():
        for q, r in qs:
            if q > len(qs):
                behind[r["id"]] = (r, thing, int(q))
    e, day = _ext(ctx.memory), abs_tick(s) // TICKS_PER_DAY
    if not behind:
        e.pop("first", None)
        return
    ids = [r["id"] for r in sorted(rs, key=lambda r: (FIRST_KINDS.index(r["kind"]), -(r.get("days") or 0), r["id"]))]
    was = _d(e.get("first"))
    if was.get("ids") == sorted(ids) and was.get("n", 0) >= FIRST_TRIES and 0 <= day - was.get("day", 0) < FIRST_REST_DAYS:
        return                                                 # moved so often and still behind: the game won't
    r, thing, q = max(behind.values(), key=lambda t: (t[0]["kind"] == "Well", t[2], str(t[0]["id"])))
    proposals.append(Proposal("built_first", {"type": "built_first", "ids": ids},
                              f"the {r['kind'].lower()} at x{r.get('x')} y{r.get('y')} elevation {r.get('e')} has waited "
                              f"{int(r.get('days') or 0)} days and is number {q} in line for a {thing}: what the fort lives "
                              "by goes before traps and furniture", 2))


def shop_waits(s: dict, kind: str) -> int:
    """(0.109.1) Workshops or furnaces of this kind placed and not built yet (0 too when the bridge doesn't say)."""
    n = _d(_d(s.get("built_watch")).get("shops")).get(kind)
    return n if is_num(n) and _read(s, "built_watch") else 0


def parts_filter(s: dict, ctx, proposals: list, notes: list) -> None:
    traps = [p for p in proposals if _d(p.action).get("type") in ("place_traps", "build_gatehouse")]
    if not traps:
        return
    if ctx.cfg.get("built_links_first", True) and any(p.action["type"] == "place_traps" for p in traps):
        short = _links_short(s)
        if short:
            proposals[:] = [p for p in proposals if _d(p.action).get("type") != "place_traps"]
            notes.append(f"traps wait: the gates' lever links are {short} mechanism(s) short, and a planned trap takes "
                         "each one as it is made")
    weapon = [p for p in traps if p.action.get("kind") == "weapon"]
    if weapon and ctx.cfg.get("built_stonefall", True) and not parts_can_come(s, ctx.memory, ctx.cfg):
        why = _way(s, ctx.memory, ctx.cfg, abs_tick(s), 1)[1]
        for p in weapon:
            p.action = {**p.action, "kind": "stonefall"}
            p.reason = f"{p.reason}; stone-fall traps, not weapon traps: {why}"


# --- planned to built ---------------------------------------------------------------------------

def _read(s: dict, name: str) -> bool:
    """The section was read this time (the digest's default for one that wasn't is {})."""
    v = s.get(name)
    return isinstance(v, dict) and "error" not in v and is_num(v.get("n")) and isinstance(v.get("list"), (list, dict))


def rows(s: dict, memory) -> list[dict]:
    """What is unfinished, each with its `days`: the bridge's built_watch, else
    the older `planned` list (parts only) aged in memory. An unread section: []."""
    w = s.get("built_watch")
    if _read(s, "built_watch"):
        _ext(memory).pop("a", None)
        return [r for r in _l(w.get("list")) if isinstance(r, dict) and is_num(r.get("days"))]
    pl = s.get("planned")
    if not _read(s, "planned"):
        return []
    age, day = _d(_ext(memory).get("a")), abs_tick(s) // TICKS_PER_DAY
    out, keep = [], {}
    for r in _l(pl.get("list")):
        if not isinstance(r, dict) or r.get("id") is None:
            continue
        k = str(r["id"])
        keep[k] = age[k] if isinstance(age.get(k), int) and age[k] <= day else day
        wants = [str(_d(i).get("want") or "") for i in _l(r.get("items"))]
        out.append({"id": r["id"], "kind": r.get("kind"), "x": r.get("x"), "y": r.get("y"), "e": r.get("elevation"),
                    "days": day - keep[k], "planned": True, "wants": [x for x in wants if x and not x.startswith("0 ")]})
    _ext(memory)["a"] = keep
    return out


def _thing(want: str) -> str:
    m = _WANT.match(str(want or ""))
    return re.sub(r"\s*\(.*\)$", "", m.group(2)).lower().rstrip("s") if m else ""


def blocker(r: dict) -> tuple[str, str]:
    """(what holds it, the word for it): parts, reach, workers, building, idle, unknown."""
    if r.get("worker"):
        return "building", ""
    wants = [t for t in (_thing(w) for w in _l(r.get("wants"))) if t]
    if wants:
        return "parts", wants[0]
    if r.get("reach") is False:
        return "reach", ""
    if r.get("holders") == 0 and r.get("labour"):
        return "workers", str(r["labour"])
    if r.get("reach") is None:
        return "unknown", "whether anyone can walk there could not be read"
    if r.get("nojob"):
        return "idle", "no building job"
    if r.get("suspended"):
        return "idle", str(r.get("why") or "suspended")[:60]
    if r.get("kept") in ("site", "parts"):                        # (0.113) not idle hands: the near-gates burrow
        return "idle", ("it stands past the near-gates burrow, which holds the civilians" if r["kept"] == "site" else
                        f"{r.get('kept_parts') or 'some'} of its parts lie past the near-gates burrow")
    if isinstance(r.get("back"), int) and r["back"] > 0:          # (0.113) they come, and the game turns them back
        return "idle", f"{r['back']} builder(s) came and were turned back ({str(r.get('back_why') or 'no word why')[:40]})"
    return "idle", "nobody has come"


def groups(rs: list, days: int) -> dict:
    """{key: {kind, by, thing, rows}} of those unfinished `days` or longer."""
    out: dict = {}
    for r in rs:
        if r["days"] < days:
            continue
        by, thing = blocker(r)
        if by == "building":
            continue
        kind = str(r.get("trap") or r.get("kind") or "?")
        g = out.setdefault(f"{kind}|{by}|{thing if by in ('parts', 'workers') else ''}"[:70],
                           {"kind": kind, "by": by, "thing": thing, "rows": []})
        g["rows"].append(r)
    return out


def _words(g: dict, extra: str = "") -> str:
    r = max(g["rows"], key=lambda x: x["days"])
    n = len(g["rows"])
    why = {"parts": f"no {g['thing']} for it", "reach": "no citizen can walk there",
           "workers": f"nobody has the {g['thing']} labour", "idle": g["thing"], "unknown": g["thing"]}[g["by"]]
    name = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", g["kind"]).lower()
    if g["thing"] == "trapcomp":
        name, why = "weapon trap", "no spiked ball or blade for it"
    return (f"{n} x {name} ordered {int(r['days'])} days ago and not built (the oldest at x{r.get('x')} y{r.get('y')} "
            f"elevation {r.get('e')}): {why}{extra}")


def _first(g: dict, batch: list, s: dict, memory, cfg: dict, proposals: list, tries: int):
    """The next way for the group's `batch` of rows: (action, words, is an order, its rows), or None.
    Only what the AI planned and a citizen can walk to is ever taken off and placed again."""
    from planner_building_stores import PLANNED_RECIPES, stuck_fallback
    now = abs_tick(s)
    mine = [r for r in batch if r.get("own") is True and r.get("reach") is True and not r.get("re")][:8]
    ids = [r["id"] for r in mine]
    followed = _read(s, "built_watch")                         # the bridge has built_replan
    if g["by"] == "parts" and g["thing"] == "trapcomp":
        if followed and ids and cfg.get("built_stonefall", True) and (tries or not parts_can_come(s, memory, cfg)):
            return ({"type": "built_replan", "ids": ids, "as": "stonefall"},
                    "placed again as stone-fall traps, which need only a boulder", False, mine)
        return None                                            # parts_rule orders them
    if g["by"] == "parts":
        recipe, same = PLANNED_RECIPES.get(g["thing"]) or PARTS.get(g["thing"]) or (None, set())
        if not recipe:
            return None
        batch = batch[:10]
        n = len(batch)
        act = {"type": "work_order", "recipe": recipe, "amount": n}
        busy = queued(s, same) or any(_d(p.action).get("recipe") in same for p in proposals)
        if tries:
            alt = stuck_fallback(Proposal("built_again", act, "", 5, True), s, memory, cfg, now)
            if alt and alt.get("recipe") not in {_d(o).get("recipe") for o in _l(s.get("orders"))}:
                return alt, f"{str(alt['recipe']).replace('_', ' ')} instead", True, batch
            return None
        return None if busy else (act, f"{n} ordered", True, batch)
    if g["by"] == "workers" and not tries:
        return ({"type": "assign_labor", "job": g["thing"], "count": 1}, "the labour given to a dwarf",
                False, batch)
    if g["by"] == "idle" and g["thing"] == "nobody has come":
        mine = [r for r in mine if not _turn_first(r, s, memory, cfg)]
        ids = [r["id"] for r in mine]
    if g["by"] == "idle" and not tries and followed and g["kind"] in AGAIN and ids:
        return {"type": "built_replan", "ids": ids, "as": "again"}, "placed again, with a fresh job", False, mine
    return None


def _turn_first(r: dict, s: dict, memory, cfg: dict) -> bool:
    """(0.118y) A level's furniture whose job was never done first (f_finished), or not yet as often as it may be: taken off
    and placed again it is only new, not nearer to a builder. 26 and 27 Dec: of 451 askings that stood in time after it 419 took ten days or more,
    half of them 17; done first a piece stands in one to three. Not for ever: past built_again_late_days it is placed again."""
    f = _d(s.get("finished"))
    if f.get("mode") is not True or str(r.get("id")) not in _d(f.get("pieces")) or r["days"] >= int(cfg.get("built_again_late_days", 84)):
        return False
    n = _d(_d(_d(getattr(memory, "ext", None)).get("finished")).get("tries")).get(str(r.get("id")))
    return (n if isinstance(n, int) else 0) < int(cfg.get("finished_first_tries", 3))


def _same(a) -> str:
    return json.dumps(a, sort_keys=True, default=str)


def follow_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    cfg, memory = ctx.cfg, ctx.memory
    if not cfg.get("built_follow", True):
        return
    e = _ext(memory)
    e.pop("p", None)
    modern = _read(s, "built_watch")
    if modern:
        e["modern"] = True
    elif e.get("modern"):
        return                          # its read failed: the shorter old list is no substitute
    if not (modern or _read(s, "planned")):
        return                          # a small report, a failed read: nothing known, nothing "done"
    rs = rows(s, memory)
    w = _d(s.get("built_watch") if modern else s.get("planned"))
    listed = {str(r.get("id")) for r in rs}
    at_work = {str(r.get("id")) for r in rs if r.get("worker")}
    hidden = {str(i) for i in _l(w.get("more"))}               # unfinished too, but not among the rows
    whole = len(listed) + len(hidden) >= int(w["n"])           # every unfinished one is known by its id
    gone = {str(_d(x).get("id")) for x in _l(w.get("gone"))}
    day, wall = abs_tick(s) // TICKS_PER_DAY, wall_now(s)
    late = groups(rs, int(cfg.get("built_days", 28)))
    overdue = {str(r.get("id")) for g in late.values() for r in g["rows"]}
    book, tried, say = e.setdefault("g", {}), e.setdefault("t", {}), e.setdefault("say", [])
    if whole:
        for i in [i for i in tried if i not in listed and i not in hidden]:
            del tried[i]
    for k in [k for k in book if k not in late]:
        ids = {str(i) for i in _l(book[k].get("ids"))}
        if not whole or ids & hidden:
            continue                    # still unfinished, or not known: its record stays
        if ids & at_work or book[k].get("re") and ids & listed - overdue:
            continue                    # (0.117) a builder is at it, or it was placed again: told when it stands
        rec = book.pop(k)
        if rec.get("s") is not None and not ids & listed:      # (listed: another blocker now, its own group says so)
            stands = not ids & gone
            say.append({"state": "over" if stands else "gone", "key": k, "n": rec.get("n"),
                        "days": max(0, day - int(rec.get("d") or day)), "what": k.split("|")[0],
                        "text": f"{k.split('|')[0]}: " + ("no longer waiting, built" if stands else
                                                         "no longer waiting, but some were taken away unbuilt")})
    # (0.118y) the groups tried as often as is tried come last: ten of them kept the eleventh from ever being helped
    spent = {k for k, g in late.items() if all((tried.get(str(r.get("id"))) or [0])[0] >= TRIES for r in g["rows"])}
    order = sorted(late, key=lambda k: (k in spent, late[k]["kind"] not in ("WeaponTrap", "Trap", "Bridge", "Hatch", "Door", "Well",
                                                                "Floodgate"), -len(late[k]["rows"]), k))
    again, sent = int(cfg.get("built_again_days", 14)), False
    old = int(cfg.get("built_days", 28)) + again
    for k in order[:GROUPS_MAX]:
        g = late[k]
        rec = book.get(k)
        if not isinstance(rec, dict):
            rec = book[k] = {"d": day}
        rec["n"] = len(g["rows"])
        # (0.117c) late again: these are its rows now; of what was placed again only the pieces still young and unfinished
        young = [i for i in _l(rec.get("ids")) if str(i) in (listed | hidden) - overdue] if rec.pop("re", None) else []
        if young:
            rec["re"] = True
        rec["ids"] = (young + [r.get("id") for r in g["rows"]])[:IDS_KEPT]
        rested = not hold_s(cfg.get("built_real_seconds", 900), s, days=14).on(float(rec.get("w") or 0), wall)
        by_tries: dict = {0: [], 1: []}
        for r in g["rows"]:
            n, last = (tried.get(str(r.get("id"))) or [0, 0])[:2]
            if n == 0 and g["thing"] == "trapcomp" and r["days"] >= old:
                n = 1                   # ordered all this time and still not here: the other way
            elif n and (day - last < again or not rested):
                continue
            if n < TRIES:
                by_tries[n].append(r)
        for t, batch in by_tries.items():
            way = _first(g, batch, s, memory, cfg, proposals, t) if batch and not sent else None
            if way:
                act, words, is_order, used = way
                proposals.append(Proposal("built_again", act, f"{_words(g)}; {words}", 4, is_order))
                e["p"] = {"k": k, "a": _same(act), "t": t + 1, "day": day, "wall": wall,
                          "ids": [str(r.get("id")) for r in used]}
                sent = True
        oldest = max(g["rows"], key=lambda x: x["days"])
        if rec.get("s") is None or day - int(rec["s"]) >= int(cfg.get("built_say_days", 84)) or day < int(rec["s"]) \
                or int(rec.get("o", NEVER_DAYS)) < NEVER_DAYS <= oldest["days"]:      # (0.117: and once as the inbox begins to count it)
            rec["s"], rec["o"] = day, int(oldest["days"])
            say.append({"state": "overdue", "key": k, "what": g["kind"], "n": len(g["rows"]), "by": g["by"],
                        "thing": g["thing"], "days": int(oldest["days"]), "text": _words(g)})
    for k in [k for k in late if k not in order[:GROUPS_MAX]]:
        book.pop(k, None)
    e["say"] = say[-5:]
    if late:
        worst = late[order[0]]
        n = sum(len(g["rows"]) for g in late.values())
        notes.append(f"{n} building(s) ordered over {int(cfg.get('built_days', 28))} days ago don't stand yet; "
                     + _words(worst))


def record(action: dict, reply: dict, memory, now: int) -> None:
    """The try that was sent is counted, whatever the answer (twice at most)."""
    e = _ext(memory)
    if _d(action).get("type") == "built_first" and not action.get("dry_run") and _d(reply).get("ok"):
        ids, day, was = sorted(_l(action.get("ids"))), int(now) // TICKS_PER_DAY, _d(e.get("first"))
        same = was.get("ids") == ids and 0 <= day - was.get("day", 0) < FIRST_REST_DAYS
        e["first"] = {"ids": ids, "day": day, "n": (was.get("n", 0) if same else 0) + 1}
    if _d(action).get("recipe") in TRAP_RECIPES and _d(reply).get("ok") and not _d(action).get("dry_run"):
        e["parts"] = int(now) // TICKS_PER_DAY
    p = _d(e.get("p"))
    if not p or _d(action).get("dry_run") or _same({k: v for k, v in _d(action).items() if k != "approve"}) != p.get("a"):
        return
    rec = _d(e.get("g")).get(p.get("k"))
    if isinstance(rec, dict):
        rec["w"] = p["wall"]
        new = _l(_d(reply).get("placed")) if _d(action).get("type") == "built_replan" else []
        if new:                         # (0.117) the same pieces under new ids, aged 0: they read as "built" a day later
            old = {str(i) for i in _l(action.get("ids"))}
            rec.update(ids=([i for i in _l(rec.get("ids")) if str(i) not in old] + new)[-IDS_KEPT:], re=True)
    tried = e.setdefault("t", {})
    for i in _l(p.get("ids")):
        tried.pop(i, None)              # the newest last
        tried[i] = [p["t"], p["day"]]
    for i in list(tried)[:-TRIED_MAX]:
        del tried[i]
    e.pop("p", None)


def journal(s: dict, memory) -> list[dict]:
    """The lines follow_rule left (last cycle's), and what vanished unbuilt."""
    e = _ext(memory)
    out = list(e.get("say") or [])
    e["say"] = []
    w = _d(s.get("built_watch"))
    top = e.get("gone")
    new = [r for r in _l(w.get("gone")) if isinstance(r, dict) and is_num(r.get("at"))
           and (not is_num(top) or r["at"] > top or r["at"] > abs_tick(s))]
    if new:
        e["gone"] = max(r["at"] for r in new)
        if is_num(top):                           # the first look only marks where to begin
            out += [{"state": "gone", "what": r.get("k"), "days": r.get("days"), "x": r.get("x"), "y": r.get("y"),
                     "z": r.get("z"), "last": r.get("last"),
                     "text": f"{r.get('k')} ordered {r.get('days')} days before is gone, never built"
                             + (f" (at the last look: {r['last']})" if r.get("last") else "")}
                    for r in new[-5:]]
    return out


