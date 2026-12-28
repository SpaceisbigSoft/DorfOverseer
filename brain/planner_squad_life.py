"""planner_squad_life (0.111; packages 1.7, 6.2, 1.8): what a soldier's days are made of.

Fort B, 257, the first game of 0.110 (32 and 100 days):
  * 30 dwarves badly missed a drink and all 30 were soldiers, not one civilian: DFHack's makeSquad sets a squad to
    carry WATER, so a soldier drinks water from his flask and never needs the still. The AI's squads now carry any
    drink (`gear_life_drink_on`);
  * squads of one and two men stood apart for months (skill +0 in a season: nobody to spar with), each with a captain, a
    barracks and a turn of the rests: their men join the other squads (`gear_life_merge_on`);
  * a squad sent home whole got a new captain two days later, an administrator, who then trained alone
    (`captain_due`, `gear_life_captain_on`);
  * two squads of one man held two of the three turns at resting (`gear_life_rest_on`);
  * 47 of 66 soldiers had no job: DF's "Constant training" orders all ten to train all year (min_count 10). With fewer
    asked for, DF lets the others live and work in uniform (`gear_life_share_on`, OFF: no game has shown it);
  * men sent home went barefoot for weeks beside 84 free pairs of shoes (`gear_life_clothes_on`, off till 0.118: no game had shown
    that a dwarf puts on what he is made the owner of)."""

from __future__ import annotations

from digest import _d, _l
from planner_core import TICKS_PER_DAY, Proposal, abs_tick, is_ranged
from planner_gear_state import ai_squad_ids, gear_mem, on, resting

__all__ = ["CONFIG", "life_rules", "life_off", "captain_due", "turns", "rest_ticks", "note_trained", "untrained"]

CONFIG = {
    "gear_life_drink_on": True,        # flasks filled with any drink, not water alone
    "gear_life_merge_on": True,        # squads too small to spar join the others
    "gear_life_captain_on": True,      # no captain for a squad nobody is in: the draft brings one
    "gear_life_rest_on": True,         # the rests counted by men, a few days under four weeks, the guard kept
    "gear_life_share_on": False,       # a part of each squad trains, the others live and work (seen in no game yet)
    "gear_life_clothes_on": True,      # (0.118: on) free clothes for the men sent home, and whoever else in no squad goes bare
    "clothes_home_cooldown_ticks": 2 * TICKS_PER_DAY,
    "gear_life_small": 2,              # so many men or fewer: too small to spar
    "gear_life_small_days": 5,         # ...for so long
    "gear_life_rest_days": 24,         # a rest: no squad four weeks without training
    "gear_life_share": 0.6,            # of a squad train at a time (three men at least)
    "gear_life_untrained_days": 28,    # longer without training: named, and why
}
CLOTHES = {"shoes": "shoes", "legs": "trousers", "body": "a shirt"}


def _n(v) -> int:
    return v if isinstance(v, int) and not isinstance(v, bool) and v > 0 else 0


def _sec(s: dict) -> dict:
    v = _d(s.get("soldiers"))
    return {} if "error" in v or "soldiers" in _d(s.get("_errors")) else v


def _squads(s: dict) -> list:
    return [q for q in _l(_d(s.get("military")).get("squads")) if isinstance(q, dict) and q.get("id") is not None]


def _name(q: dict) -> str:
    return q.get("name") or f"squad {q.get('id')}"


# --- the rests ---------------------------------------------------------------------------------------

def rest_ticks(cfg: dict, before: int) -> int:
    """How long a rest lasts: a few days under four weeks, for the order back to come in time."""
    return min(before, int(cfg.get("gear_life_rest_days", 24)) * TICKS_PER_DAY) if on(cfg, "gear_life_rest_on") else before


def turns(cfg: dict, squads: list) -> list:
    """The squads that take turns at resting and training: one of one or two men takes no turn from a squad of ten,
    nor does it keep the training up (B: two squads of one man held two of the three turns)."""
    if not on(cfg, "gear_life_rest_on"):
        return squads
    return [q for q in squads if _n(q.get("members")) > int(cfg.get("gear_life_small", 2))] or squads


# --- who trains, and since when not ------------------------------------------------------------------

def _cause(s: dict, cfg: dict, q: dict, walks: bool) -> str:
    row = next((r for r in _l(_d(s.get("army")).get("squads")) if isinstance(r, dict) and r.get("id") == q["id"]), {})
    if row.get("mission") or _n(row.get("away")):
        return "away on a mission"
    if q.get("sheltering"):
        return "sheltering"
    if q.get("orders") or q.get("ai_orders"):
        return "out on an order"
    if resting(q):
        return "off duty"
    if "training" not in str(q.get("routine") or "").lower():
        return "its routine holds no training"
    if _n(q.get("members")) <= int(cfg.get("gear_life_small", 2)):
        return "too few to spar"
    return "" if walks else "no room to train in that it can walk to"


def note_trained(s: dict, memory, cfg: dict, walks) -> None:
    """Each cycle: when each squad last trained, or why it does not. `walks(q)`: has it a room it can walk to?"""
    if memory is None:
        return
    book, now, here = gear_mem(memory).setdefault("trained", {}), abs_tick(s), set()
    for q in _squads(s):
        if not _n(q.get("members")):
            continue
        k, why = str(q["id"]), _cause(s, cfg, q, bool(walks(q)))
        here.add(k)
        old = book.get(k)
        since = now if not why or not isinstance(old, list) or not isinstance(old[0], int) or old[0] > now else old[0]
        book[k] = [since, why]
    for k in [k for k in book if k not in here]:
        book.pop(k)


def untrained(memory, sid, now: int) -> tuple[int, str]:
    """(days since the squad last trained, why it does not)."""
    r = _d(gear_mem(memory).get("trained")).get(str(sid)) if memory is not None else None
    return (max(0, (now - r[0]) // TICKS_PER_DAY), r[1]) if isinstance(r, list) and isinstance(r[0], int) else (0, "")


# --- the rules -----------------------------------------------------------------------------------------

def _danger(s, ctx) -> bool:
    from planner_core import reachable_threats
    try:
        return bool(s.get("civ_alert") or reachable_threats(s, ctx.traits, ctx.cfg))
    except Exception:  # noqa: BLE001  (a threats section that can't be read: as if one were there)
        return True


def drink_rule(s, ctx, proposals, notes) -> None:
    rows = [r for r in _l(_sec(s).get("squads")) if isinstance(r, dict) and r.get("ai")]
    if on(ctx.cfg, "gear_life_drink_on"):
        n = sum(1 for r in rows if r.get("water") == 1 and not r.get("drink"))
        if n:
            proposals.append(Proposal("squad_drink", {"type": "squad_drink", "drink": True},
                                      f"{n} squad(s) fill their flasks with water alone, and their soldiers miss a drink: "
                                      "any drink instead", 4))
    elif any(r.get("drink") and r.get("water") == 2 for r in rows):
        proposals.append(Proposal("squad_drink", {"type": "squad_drink", "drink": False},
                                  "the squads carry water again (gear_life_drink_on is off)", 4))


def share_rule(s, ctx, proposals, notes) -> None:
    """One squad a cycle: so many of it train at a time; with the switch off, all of those it changed again."""
    rows = {r.get("id"): r for r in _l(_sec(s).get("squads")) if isinstance(r, dict) and r.get("ai")}
    yes = on(ctx.cfg, "gear_life_share_on")
    for q in _squads(s):
        r = rows.get(q["id"])
        if not r or q.get("training") or not yes and r.get("share") is None:
            continue
        n, size = _n(q.get("members")), _n(q.get("size")) or 10
        want = max(3, int(n * float(ctx.cfg.get("gear_life_share", 0.6)) + 0.5)) if yes and n > 3 else size
        t = r.get("train")
        if t is None or t == want or t < size and t != r.get("share"):
            continue                       # no order to train now, there already, or the player's own number: the next squad
        have = r.get("share") if r.get("share") is not None else size
        if want == have or want != size and have != size and abs(want - have) < 2:
            continue
        act = {"type": "squad_share", "squad_id": q["id"]}
        act.update({"train": want} if want < size else {"full": True})
        proposals.append(Proposal("squad_share", act,
                                  f"{want} of {_name(q)}'s {n} train at a time, the others rest, meet and work in uniform"
                                  if want < size else f"all of {_name(q)} train again", 5))
        return


def merge_rule(s, ctx, proposals, notes) -> None:
    """The men of a squad too small to spar into the others that have room, and none of them home."""
    cfg, memory = ctx.cfg, ctx.memory
    if memory is None or not on(cfg, "gear_life_merge_on"):
        return
    now, seen = abs_tick(s), gear_mem(memory).setdefault("small_since", {})
    from planner_army_size import _bound
    small, bound, mine = int(cfg.get("gear_life_small", 2)), _bound(s), ai_squad_ids(memory, _squads(s))
    office = {r.get("id"): r for r in _l(_d(s.get("army")).get("squads")) if isinstance(r, dict)}

    def free(q):
        return (q["id"] in mine and q.get("ai_uniform") and q["id"] not in bound and not q.get("training") and not q.get("orders")
                and not q.get("ai_orders") and not q.get("sheltering"))

    def larger(x, q):
        """(0.115) Not only one of three and more: a Garden fort's guard of ten stood in six squads of one and two, and none could
        take the others in. The smaller goes to the larger; of two alike the later raised to the earlier."""
        return (_n(x["members"]), -x["id"]) > (_n(q["members"]), -q["id"])
    few = [q for q in _squads(s) if q["id"] in mine and 0 < _n(q.get("members")) <= small]
    for k in [k for k in seen if k not in {str(q["id"]) for q in few}]:
        seen.pop(k)
    for q in few:
        seen.setdefault(str(q["id"]), now)
    asked = [_d(p.action) for p in proposals]
    if any(a.get("type") in ("squad_trim", "make_squad") for a in asked) or _danger(s, ctx):
        return
    named = {a.get("squad_id") for a in asked}                    # (one being filled or moved this cycle)
    stuck = _d(gear_mem(memory).get("stuck"))
    for q in few:
        r, t = _d(office.get(q["id"])), stuck.get(str(q["id"]))
        if (q["id"] in named or not free(q) or r.get("office") != "MILITIA_CAPTAIN" or r.get("away") or r.get("here") != q["members"]
                or now - seen[str(q["id"])] < int(cfg.get("gear_life_small_days", 5)) * TICKS_PER_DAY
                or isinstance(t, int) and 0 <= now - t < 84 * TICKS_PER_DAY):
            continue
        into = sorted((x for x in _squads(s) if x["id"] != q["id"] and free(x) and x.get("leader") and larger(x, q)
                       and is_ranged(x) == is_ranged(q) and _n(x["members"]) < min(10, _n(x.get("size")) or 10)),
                      key=lambda x: (x.get("ai_uniform") != q.get("ai_uniform"), _n(x["members"]), x["id"]))
        def room(xs):
            return sum(min(10, _n(x.get("size")) or 10) - _n(x["members"]) for x in xs) >= _n(q["members"])
        big = [x for x in into if _n(x["members"]) > small]
        into = big if big and room(big) else into
        if not room(into):
            continue
        proposals.append(Proposal("squad_merge", {"type": "squad_trim", "count": _n(q["members"]), "disband": q["id"], "join": True,
                                                  "into": [x["id"] for x in into][:6]},
                                  f"{_name(q)} has {q['members']} soldier(s) and nobody to spar with: into the other squads", 5))
        return


def clothes_rule(s, ctx, proposals, notes) -> None:
    """(0.118) Built in 0.111, off, and in no list of trials: no game could ever show it. Games 7 and 8: 15 of 66 soldiers sent home on day
    86486-96, up to 14 in a hundred bare from the day after till day 86518, 94 to 115 pairs of trousers in the piles."""
    if ctx.memory is None or not on(ctx.cfg, "gear_life_clothes_on") or s.get("civ_alert") is True or "needs" in _d(s.get("_errors")):
        return
    cl = _d(_d(s.get("needs")).get("clothing"))
    who = cl.get("bare")
    if isinstance(who, dict) and isinstance(who.get("civil"), dict):
        lack = {k: _n(v) for k, v in who["civil"].items() if _n(v) and k in CLOTHES}
        lie = max((_n(_d(_d(cl.get("wearable")).get(k)).get("stockpile")) for k in lack), default=0)
        own = _n(who.get("own"))
        for x in _l(who.get("who")) if lack else ():       # (0.119) nothing to be done for them: said by name, not asked for
            if isinstance(x, dict):
                notes.append(f"{x.get('name') or 'number ' + str(x.get('id'))} goes without " + ", ".join(CLOTHES[k] for k in lack)
                             + f" and no free piece can become theirs ({x.get('why') or 'no word why'})")
        if lack and (own or lie) and who.get("ask") != 0:  # (0: all were told lately, or nothing in reach fits. 97 of 257 asks were refused)
            proposals.append(Proposal("clothes_home", {"type": "clothes_home"},
                                      f"{max(lack.values())} in no squad go without " + ", ".join(CLOTHES[k] for k in lack)
                                      + (f" beside {lie} free ones" if lie else "") + (f" ({own} have their own put away)" if own else "")
                                      + ": a free one becomes theirs", 5))
        return
    if not any(_n(v) for v in _d(cl.get("without")).values()):         # (an older bridge)
        return
    now, tr = abs_tick(s), _d(getattr(ctx.memory, "trimmed", None))
    ids = [int(k) for k, t in tr.items() if str(k).isdigit() and isinstance(t, int) and TICKS_PER_DAY <= now - t < 56 * TICKS_PER_DAY]
    if ids:
        proposals.append(Proposal("clothes_home", {"type": "clothes_home", "units": sorted(ids)[-20:]},
                                  "men sent home from the squads lack clothes: free ones become theirs", 5))


def slow_rule(s, ctx, proposals, notes) -> None:
    now, late = abs_tick(s), []
    for q in _squads(s) if ctx.memory is not None else ():
        days, why = untrained(ctx.memory, q["id"], now)
        if days > int(ctx.cfg.get("gear_life_untrained_days", 28)):
            late.append(f"{_name(q)} {days} days ({why})")
    if late:
        notes.append("not trained for over four weeks: " + "; ".join(late[:4]))


def life_off(s, ctx, proposals, notes) -> None:
    """The bridge's side put back where a switch, or the whole gear, is off."""
    drink_rule(s, ctx, proposals, notes)
    if not on(ctx.cfg, "gear_life_share_on"):
        share_rule(s, ctx, proposals, notes)


def life_rules(s, ctx, proposals, notes) -> None:
    if not on(ctx.cfg, "gear_on"):
        return                                             # (life_off has put it back)
    drink_rule(s, ctx, proposals, notes)
    share_rule(s, ctx, proposals, notes)
    merge_rule(s, ctx, proposals, notes)
    clothes_rule(s, ctx, proposals, notes)
    slow_rule(s, ctx, proposals, notes)


# --- the captain of nobody ---------------------------------------------------------------------------------

def captain_due(s: dict, cfg: dict, office: dict) -> int:
    """How many squads want a captain: none for one nobody is in. When the fort wants more men than the others hold, the
    draft that fills it appoints its leader too (ai-military-draft fill); a captain alone would train with nobody."""
    n, none = _n(office.get("vacant_squad")), _n(office.get("vacant_empty"))
    if not none or not on(cfg, "gear_life_captain_on"):
        return n
    return max(0, n - none)
