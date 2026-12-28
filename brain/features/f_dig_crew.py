"""(0.110 1.9) A digging crew: 2 to 6 dwarves whose only work is the digging (lua/ai-feat-dig_crew.lua).

The nights of 24 Dec: 1,600 to 2,000 tiles a year while there was no army, 42 to 437 with 64 soldiers; the
miners were planters, haulers and brewers as well (kept ones seen digging in 7% of looks, planting in 28%).

  size     by the tiles waiting: 2 for a handful, 3 up to 60, 4 to 120, 5 to 200, 6 beyond; one of six grown
           hands at most, never more than the picks; none under dig_crew_adults_min hands, or while drink or
           meals are short. More at once; fewer after a week of it.
           (0.115) one for the first staircase, whatever the store holds: every shop, room and field waits for it;
           then one of three while a young fort has neither still nor kitchen and is still fed.
           (0.117) one, not none: of four to six grown hands while 20 tiles or more wait, and while meals are few but
           food of every kind is there. The Merchant city of 26 Dec: the seventh hand joined a squad, nobody dug for 41
           days, 198 tiles in reach stood for 61; the War-hold 35 days (dig_keepers.one_digs_on).
           (0.118h) two, not one, of 7 to 11 grown hands while a bedrooms level is being dug and somebody has no room.
           The Merchant city of 27 Dec: two dug about 660 tiles from day 20 to 83; one from day 70 to 222, about 4 a day:
           8 rooms asked on day 92, 4 of them dug on day 183, their beds from day 199, storage and tables behind them.
           (0.118t) and while the first forge's level is: in 20 of 22 new forts the second went home about the day it was
           asked for, and it took 32 to 211 days; in first years two dug 260 tiles in 28 days, one 175.
  starts   (0.118c) in a young fort no ordinary new level while as many are being dug as it has diggers, two at least.
           Eight first years of 26 Dec: 4 to 5 tiles a digger's day with two levels open or with four, so each more made
           the others later: with two or fewer in spring the bedrooms were dug by day 49 to 52, with nearly three by day 73
           to 87. The first dining hall waits for the bedrooms alone.
  stalls   judged in brain/dig_owner.py alone
  starts   no ordinary new level while one stands for want of hands (the filter)
Off: the crew goes home and the rules of 0.109.5 judge as before.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import TICKS_PER_DAY, Proposal
from util import int_or_none as _int

RULE = "dig_crew"
CONFIG = {
    "dig_crew_on": True,
    "dig_crew_max": 6,
    "dig_crew_adults_min": 7,      # grown hands outside the squads under which one at most is spared
    "dig_crew_few_tiles": 20,      # (0.117) ...and he is for so many tiles or more; he stays till they are dug
    "dig_crew_share": 6,           # one of so many of them at most
    "dig_crew_share_first": 3,     # (0.115) ...while a young fort has neither still nor kitchen
    "dig_crew_beds": 2,            # (0.118h) at least so many while a bedrooms level is dug for dwarves without a room, (0.118t) or the first forge's
    "dig_crew_adults_first": 4,    # ...and grown hands wanted then, and for the first staircase
    "dig_crew_lower_days": 7,      # a smaller one is wanted so long before it shrinks
    "dig_crew_cooldown_ticks": 1200,
    "dig_crew_harvest_on": True,   # (0.118) "everybody harvests" set to farmers only while it takes the crew off the digging
    "dig_crew_open_on": True,      # (0.118c) in a young fort an ordinary new level waits its turn...
    "dig_crew_open_most": 2,       # ...behind so many being dug, or as many as dig
    "dig_crew_open_people": 30,    # ...under so many dwarves
}
UNREAD_DAYS = 3                    # drink or meals not counted for so long: as if they were short
STEPS = ((5, 2), (60, 3), (120, 4), (200, 5))


def _c(cfg, k):
    return cfg.get(k, CONFIG[k])


def tiles(s: dict) -> int | None:
    """The rock still to dig that somebody can get at; None unread."""
    from planner_slots import cut_off
    pr, lb = _d(s.get("projects")), _d(s.get("labor"))
    errors = _d(s.get("_errors"))
    if "projects" in errors or "labor" in errors or "error" in pr or "error" in lb or not lb:
        return None
    n = 0
    for p in _l(pr.get("open")):
        if isinstance(p, dict) and p.get("phase") == "dig":
            dig = _d(p.get("dig"))
            if not cut_off(p, dig, [str(w) for w in _l(dig.get("waiting"))]):
                n += max(0, (_int(dig.get("total")) or 0) - (_int(dig.get("dug")) or 0) - (_int(dig.get("held")) or 0))
    return max(n, _int(lb.get("dig")) or 0)


def beds_wait(s: dict) -> bool:
    """(0.118h) Households without a room, and the level with their rooms is still being dug."""
    homes = _d(s.get("homes"))
    return "homes" not in _d(s.get("_errors")) and "error" not in homes and (_int(homes.get("rooms_wanted")) or 0) > 0 and any(
        p.get("kind") == "bedrooms" for p in being_dug(s))


def forge_waits(s: dict) -> bool:
    """(0.118t) No forge stands, and the level with the first one is still being dug."""
    from dig_keepers import _workshops
    shops = _workshops(s)
    return shops is not None and not shops.get("MetalsmithsForge") and not shops.get("MagmaForge") and any(
        p.get("kind") == "workshops" and _d(p.get("furniture")).get("MetalsmithsForge") for p in being_dug(s))


def size(s: dict, cfg: dict, was: int) -> int | None:
    """How many the digging wants and the fort can spare; None: can't be told (as it is)."""
    from dig_keepers import FED, dig_fed, founding, nothing_to_make_with, stocks_read
    from dig_keepers import one_digs_on
    n, lb = tiles(s), _d(s.get("labor"))
    adults, picks = _int(lb.get("adults")), _int(lb.get("picks"))
    if founding(s) and n and adults is not None:
        # (the shaft is one tile wide: a second miner would stand by)
        return 1 if adults >= _c(cfg, "dig_crew_adults_first") and picks != 0 else 0
    if n is None or adults is None or was and not stocks_read(s):
        return None
    first = nothing_to_make_with(s, cfg)
    few = not first and adults < _c(cfg, "dig_crew_adults_min")      # (0.117) one digger for a small fort's work too
    if n <= 0 or adults < _c(cfg, "dig_crew_adults_first") or few and not was and n < _c(cfg, "dig_crew_few_tiles"):
        return 0
    if not dig_fed(s, cfg, 1.0 if was else FED):
        return 1 if not few and picks != 0 and one_digs_on(s, cfg, was) else 0
    if first:                              # (the raw food low as well: the others are wanted for the gathering)
        from planner_core_fort import food_per_dwarf
        first = food_per_dwarf(s) >= cfg["urgent_meals_per_dwarf"]
    by = next((k for most, k in STEPS if n <= most), 6)
    spared = adults // _c(cfg, "dig_crew_share_first" if first else "dig_crew_share")
    if adults >= _c(cfg, "dig_crew_adults_min") and (beds_wait(s) or forge_waits(s)):      # (0.118o) not of four to six, a young fort's either
        spared = max(spared, _c(cfg, "dig_crew_beds"))
    want = max(0, min(by, max(1, spared), _c(cfg, "dig_crew_max"), 6 if picks is None else picks))
    # (0.117) from one to more only with half as much again in store: he may be the one who dug on while meals were few
    return want if want <= 1 or was != 1 or dig_fed(s, cfg, FED) else 1


def crew_rule(s, ctx, proposals, notes) -> None:
    sec, ext = _d(s.get("dig_crew")), ctx.memory.ext["dig_crew"]
    known = isinstance(sec.get("size"), int)
    was = sec["size"] if known else 0
    want = size(s, ctx.cfg, was)
    if want is None:
        want = was
    from dig_keepers import FED, dig_fed, digs_on, stocks_read
    if stocks_read(s):
        ext.pop("unread", None)
    elif was and not 0 <= ctx.now - ext.setdefault("unread", ctx.now) < UNREAD_DAYS * TICKS_PER_DAY:
        want = 0                        # (one report without them changes nothing; days of it do)
    hungry = want < 2 and want < was and not dig_fed(s, ctx.cfg)
    if want >= was or hungry:
        ext.pop("lower", None)
    else:
        since = ext.setdefault("lower", ctx.now)
        if not 0 <= ctx.now - since < 1000 * TICKS_PER_DAY:
            since = ext["lower"] = ctx.now
        if ctx.now - since < _c(ctx.cfg, "dig_crew_lower_days") * TICKS_PER_DAY:
            want = was
    if sec.get("barred") is True and was:
        notes.append("nobody can be made a miner (no work detail for mining is in use, or the game gives nobody the labour): "
                     "no digging crew until that changes")
    if known and want != was:
        adults = _int(_d(s.get("labor")).get("adults"))
        why = ("drink or meals are short: the digging crew goes back to brewing, planting and cooking" + (", but for one" if want else "") if hungry
               else f"{tiles(s)} tile(s) to dig and {_d(s.get('labor')).get('adults')} grown hands outside the squads: "
                    f"{want} of them dig and do nothing else (now {was})" if want
               else f"{adults} grown hands outside the squads: too few to spare one, the digging crew goes back to other work"
               if tiles(s) and adults is not None and adults < _c(ctx.cfg, "dig_crew_adults_min")
               else "nothing is left to dig: the digging crew goes back to other work")
        proposals.append(Proposal(RULE, {"type": "dig_crew", "size": want}, why, 1 if hungry else 3))
        ext.pop("lower", None)
    # (0.118) told apart from the size, for an older bridge has no such word
    # (0.118b) not while drink or meals are short: a crew of one digs on then, and every other hand is wanted at the ripe fields;
    # farmers alone again with half as much again in store, and an unread store changes nothing
    told, on = _d(sec.get("harvest")).get("on"), ctx.cfg.get("dig_crew_harvest_on", True) is not False
    wish = on and (dig_fed(s, ctx.cfg, 1.0 if told is True else FED) if stocks_read(s) else told is True)
    if want and isinstance(told, bool):
        mine = next((p for p in proposals if p.rule == RULE), None)
        if mine is not None:
            mine.action["harvest"] = wish
        elif told != wish:
            proposals.append(Proposal(RULE, {"type": "dig_crew", "size": want, "harvest": wish},
                                      "the diggers stay at the digging while the farmers bring in the harvest" if wish
                                      else "drink or meals are short: everybody harvests again" if on
                                      else "dig_crew_harvest_on is off: everybody harvests again", 4))
    # (0.109.1's rule for the kept miners: this step does it; with no crew yet those of old still go; (0.117) it would send
    # the one who digs on home as well)
    if known and was and (hungry or want):
        proposals[:] = [p for p in proposals if p.action.get("type") != "free_miners"]
    import dig_owner
    # (those who truly may mine, not how many were asked for: with none the raise asks for miners as before)
    stand = _int(sec.get("n"))
    said = dig_owner.settle(s, ctx.memory, ctx.cfg, proposals, notes, 0 if not known else want if want != was or stand is None else stand)
    ext["short"] = dig_owner.wants_hands(said)


def being_dug(s: dict) -> list:
    """The levels a digger is wanted for now: not one nobody can get to, nor one that has stood too long to wait for."""
    from dig_owner import HOLD_MOST
    from planner_slots import STAGED_DIG_KINDS
    out = {c["id"] for c in _l(s.get("_dig_causes")) if c.get("cause") in ("unreached", "stone", "lost") or (_int(c.get("days")) or 0) >= HOLD_MOST}
    return [p for p in _l(_d(s.get("projects")).get("open")) if isinstance(p, dict) and p.get("phase") == "dig" and p.get("id") not in out
            and p.get("kind") not in STAGED_DIG_KINDS and (_int(_d(p.get("dig")).get("dug")) or 0) < (_int(_d(p.get("dig")).get("total")) or 0)]


def turns_filter(s, ctx, proposals, notes) -> None:
    """(0.118c) Few levels at once where few dig."""
    import dig_owner
    people, crew = _int(_d(s.get("dwarves")).get("total")), _int(_d(s.get("dig_crew")).get("n"))
    if _c(ctx.cfg, "dig_crew_open_on") is not True or not people or people >= _c(ctx.cfg, "dig_crew_open_people") or crew is None:
        return
    dug = being_dug(s)
    if len(dug) < max(_c(ctx.cfg, "dig_crew_open_most"), crew):
        return
    zones = _d(_d(s.get("buildings")).get("zones"))
    beds = any(p.get("kind") == "bedrooms" for p in dug)
    # (its zone comes with its furniture: a hall under way counts)
    hall = zones.get("DiningHall") or any(_d(p).get("kind") == "dining" for p in _l(_d(s.get("projects")).get("open")))
    out = [p for p in proposals if p.action.get("type") == "start_project" and dig_owner.ordinary(p.action)
           and (p.action.get("kind") != "dining" or hall or beds)]
    if out:
        proposals[:] = [p for p in proposals if not any(p is x for x in out)]
        notes.append(f"{len(dug)} levels are being dug by {crew} digger(s): one more would only make them later, so "
                     + ", ".join(sorted({f"{p.rule} ({p.action.get('kind')})" for p in out})[:6]) + " wait(s) for one to be done")


def starts_filter(s, ctx, proposals, notes) -> None:
    import dig_owner
    turns_filter(s, ctx, proposals, notes)
    short = ctx.memory.ext["dig_crew"].get("short") or []
    if not short:
        return
    out = [p for p in proposals if dig_owner.ordinary(p.action)]
    if out:
        proposals[:] = [p for p in proposals if not any(p is x for x in out)]
        notes.append(f"{len(short)} level(s) stand for want of hands to dig them (project {', '.join(map(str, short[:4]))}): "
                     "no new level meanwhile (" + ", ".join(sorted({str(p.rule) for p in out})[:6]) + ")")


def off_rule(s, ctx, proposals, notes) -> None:
    if _int(_d(s.get("dig_crew")).get("size")):
        proposals.append(Proposal(RULE, {"type": "dig_crew", "size": 0}, "dig_crew_on is off: the digging crew goes back to all its work", 3))


FEATURE = {
    "name": "dig_crew",
    "config": CONFIG,
    "rules": [("works", crew_rule), ("filter", starts_filter)],
    "off": off_rule,
    "classes": {RULE: "survival"},
    "sections": {"dig_crew": {}},
    "words": {RULE: "set who digs and does nothing else"},
    "themes": {RULE: "the digging crew"},
    "limit_exempt": [RULE],
}
