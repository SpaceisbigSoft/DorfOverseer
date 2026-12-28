"""planner_labor: who does what (split out of planner_industry in 0.105.25,
13c): miners, woodcutters and plant gatherers through DF's work details, the
elves' tree quota, jobs nobody takes, the details trimmed, free time for the
friendless. planner_industry re-exports every name here."""

from __future__ import annotations

import math
from quirks import has_rule
from digest import _d, _l
from planner_core import *  # noqa: F401,F403
from planner_farms import drink_below_target, drink_short

__all__ = ["LABOR_MODES_FIXED", "trees_this_year", "_free_time_rule", "_labor_rules", "OWN_LABOR_RULES", "woodcutters", "gatherers", "DEAD_LABORS", "_labor_waiting_rule"]


LABOR_MODES_FIXED = ("EverybodyDoesThis", "NobodyDoesThis")
PICK_METALS = ("COPPER", "BRONZE", "IRON", "STEEL")    # (0.105.35) a pick's metal, the soldiers' steel last


# (0.105.115 item20) C, 25 Nov (2.5 h): gather_trim refused 24 times "N of the N plant-gathering
# jobs are fruit zones' (the game makes them again): nothing to cancel", the job count going
# 70 -> 157 -> 70 as the zones' jobs came and went. After that answer the rule waits
# GATHER_ZONES_DAYS game days or GATHER_ZONES_REAL_MINUTES real minutes (the longer)
GATHER_ZONES_DAYS = 14
GATHER_ZONES_REAL_MINUTES = 20
GATHER_TWICE = 10                   # (0.118) so many second jobs on shrubs that have one before they are cancelled
GATHER_STAND_DAYS = 14              # ...and jobs that stand so long without one fewer: other shrubs are marked beside them


def gather_stands(memory, standing: int, now: int) -> bool:
    """(0.118) Have the shrubs' jobs not become fewer for GATHER_STAND_DAYS (out of reach, or nobody goes)?"""
    if memory is None:
        return False
    b = memory.ext.get("gather_once")
    at = b.get("at") if isinstance(b, dict) else None
    if not standing or not isinstance(at, int) or at > now or standing != b.get("n"):       # (0.118b: more too: new marks have their own fortnight)
        memory.ext["gather_once"] = {"n": standing, "at": now}
        return False
    return now - at >= GATHER_STAND_DAYS * TICKS_PER_DAY


def gather_zones_only(memory, p, s: dict) -> int | None:
    """(item20) Days left while the last trim was refused as all fruit zones' jobs, else None."""
    if memory is None:
        return None
    from planner_backoff import real_ticks
    r = _d(_d(getattr(memory, "refusals", None)).get(refusal_key(p)))
    if "fruit zones'" not in str(r.get("why") or "") or not isinstance(r.get("at"), int):
        return None
    now = abs_tick(s)
    left = r["at"] + max(GATHER_ZONES_DAYS * TICKS_PER_DAY, real_ticks(s, GATHER_ZONES_REAL_MINUTES)) - now
    if not 0 < left or now < r["at"]:
        return None
    return max(1, -(-left // TICKS_PER_DAY))


def trees_this_year(s: dict, memory) -> tuple[int, int | None]:
    """(0.89) Trees felled this game year, and the elves' cap if elves trade
    with the fort (None otherwise: no quota to keep)."""
    dp = _d(s.get("diplomacy"))
    tr, cap = dp.get("trees_removed"), dp.get("tree_cap")
    ty = getattr(memory, "tree_year", None) if memory is not None else None
    felled = 0
    if isinstance(tr, int) and isinstance(ty, dict) and isinstance(ty.get("base"), int) \
            and ty.get("year") == _d(s.get("date")).get("year"):
        felled = max(0, tr - ty["base"])
    if not dp.get("elves") or not isinstance(cap, int) or cap <= 0:
        return felled, None
    return felled, cap


def wood_need(s: dict, citizens: int, cfg: dict) -> tuple[int, int]:
    """(0.106 wood) (logs in reach, logs wanted in reach). The floor:
    wood_per_dwarf a citizen, wood_floor_min at least, and what the fort is
    waiting on: a bed a dwarf without one (up to wood_floor_beds), charcoal
    while a furnace stands and fuel is under wood_fuel_low, a mood's logs.
    wood_on off: every log, and wood_per_dwarf a citizen, as before."""
    if not cfg.get("wood_on"):
        return int(_d(s.get("stocks")).get("wood") or 0), citizens * cfg["wood_per_dwarf"]
    from planner_moods import reach_wood
    b, sup = _d(s.get("buildings")), _d(s.get("supplies"))
    floor = max(cfg["wood_floor_min"], citizens * cfg["wood_per_dwarf"]) + cfg["wood_floor_mood"]
    if isinstance(b.get("other"), dict):
        beds = int(b["other"].get("Bed") or 0) + int(sup.get("beds") or 0)
        floor += min(cfg["wood_floor_beds"], max(0, citizens - beds))
    if _d(b.get("furnaces")).get("WoodFurnace") and int(sup.get("fuel") or 0) < cfg["wood_fuel_low"]:
        floor += cfg["wood_floor_fuel"]
    return reach_wood(s), floor


def fort_idle_share(s: dict, citizens: int) -> float:
    """(r33c) The idle share the free-time rule widens by: the needs
    report's idle over the citizens, or the fort's truly idle share
    (planner_core._idle_share), whichever is more."""
    soc = _d(_d(s.get("needs")).get("social"))
    soc_share = int(soc.get("idle") or 0) / max(1, int(soc.get("citizens") or citizens))
    return max(soc_share, _idle_share(s))


def _widened(s: dict, memory, narrowed: dict, cfg: dict) -> set:
    """(0.112) The details that went back to everybody within free_time_again_days: not narrowed again so soon. B's copy
    (25 Dec, 257): farming to everybody at 21% idle, to a crew a week later, to everybody at 44%, to a crew a week later:
    the idle share swings across the one line between the two. Seen in the reports, whoever widened it."""
    if memory is None or not cfg.get("free_time_again_on", True) or "labor" in _d(s.get("_errors")) \
            or not isinstance(_d(s.get("labor")).get("narrowed"), dict) and _d(s.get("labor")).get("narrowed") != []:  # (0.118) none: []
        return set()
    b, now = memory.ext.setdefault("free_time", {}), abs_tick(s)
    at = b["at"] = {k: t for k, t in _d(b.get("at")).items() if isinstance(t, int) and 0 <= now - t < int(cfg["free_time_again_days"]) * TICKS_PER_DAY}
    for job in _l(b.get("was")):
        if job not in narrowed:
            at[job] = now
    b["was"] = sorted(narrowed)
    return set(at)


def _free_time_rule(s: dict, citizens: int, cfg: dict, proposals: list, notes: list, memory=None) -> None:
    """(0.104.10) Time to be with friends: DF's "everybody does this" for
    planting and plant gathering keeps every dwarf on call (Enxah: 3 of 88
    idle, 167 jobs, 44 badly wanting company). While many badly want friends
    and hardly anyone is idle, those details go to a crew (the most skilled:
    one planter a farm plot, 3 to 12; 3 gatherers); once company is no longer
    wanted badly by many, the AI's narrowed details go back to everybody. A
    detail you set yourself is never touched (the bridge checks)."""
    soc = _d(_d(s.get("needs")).get("social"))
    lb = _d(s.get("labor"))
    if not soc or not lb or citizens < cfg["free_time_min_pop"]:
        return
    friends = int(_d(_d(_d(s.get("needs")).get("needs")).get("BeWithFriends")).get("badly") or 0)
    idle_share = int(soc.get("idle") or 0) / max(1, int(soc.get("citizens") or citizens))
    narrowed = lb.get("narrowed") if isinstance(lb.get("narrowed"), dict) else {}
    jobs = _d(lb.get("jobs"))
    # (r33c) the fort's truly idle share (planner_core._idle_share): a detail
    # narrowed while nobody was idle goes back to everybody once many are
    # (free_time_widen_idle, over the narrowing's free_time_idle_below: the
    # gap keeps the two apart), or when its jobs wait for its few holders.
    # A, B, E (26 Nov) had farming and gathering narrowed for months at
    # 25-48% idle: widened only once fewer than 5% badly wanted friends
    fort_idle = fort_idle_share(s, citizens)
    waits = {job: narrowed_waiting(lb, job, cfg) for job in NARROW_LABOR}
    late = _widened(s, memory, narrowed, cfg)
    if friends >= citizens * cfg["free_time_friends_share"] and idle_share < cfg["free_time_idle_below"] \
            and fort_idle < cfg.get("free_time_widen_idle", 0.2):
        # (0.111: with the fort idle it stopped here and nothing was widened; and a detail narrowed while the fort idles
        # would be widened again a week later)
        plots = int(_d(s.get("farms")).get("built") or 0)
        for job, keep in (("farming", max(3, min(12, plots))), ("gathering", 3)):
            if job in narrowed or _d(jobs.get(job)).get("mode") != "EverybodyDoesThis":
                continue
            if waits.get(job):
                continue                                        # (r33c) its jobs wait already
            if job in late:
                continue
            proposals.append(Proposal("free_time", {"type": "narrow_detail", "job": job, "keep": keep},
                                      f"{friends} dwarves badly want time with friends and only "
                                      f"{round(idle_share * 100)}% are ever idle: {job} goes to a crew of {keep} "
                                      "(the most skilled), not everybody", 5))
            return                                              # one a cycle
    elif narrowed and friends < citizens * cfg["free_time_widen_share"]:
        job = sorted(narrowed)[0]
        proposals.append(Proposal("free_time", {"type": "narrow_detail", "job": job, "widen": True},
                                  f"only {friends} dwarves badly want company now: {job} back to everybody", 6))
    elif narrowed and fort_idle >= cfg.get("free_time_widen_idle", 0.2):
        # (r33c) the fort idle: a narrowed detail back to everybody, the one
        # whose jobs wait first (with nobody idle, _labor_rules adds a few
        # to its crew instead)
        job = next((j for j in sorted(narrowed) if waits.get(j)), sorted(narrowed)[0])
        w = waits.get(job)
        proposals.append(Proposal("free_time", {"type": "narrow_detail", "job": job, "widen": True},
                                  f"{round(fort_idle * 100)}% of the fort is idle"
                                  + (f" and {w.get('jobs')} {job} job(s) wait for the {w.get('holders')} on it"
                                     if w else "")
                                  + f": {job} back to everybody (narrowed while nobody was idle; idle hands "
                                  "can farm and gather)", 5 if w else 6))


def _labor_rules(s: dict, citizens: int, cfg: dict, proposals: list, notes: list, memory=None) -> None:
    """Who does what (lua/ai-labor.lua): enough miners for the digging while
    picks lie unused; plant gatherers, fishers, farmers and a woodcutter for
    what the fort has to do. Each through the game's own work details; a
    detail you set to everybody or nobody is left alone. Also: shrubs near
    the fort marked for gathering while it has no farm."""
    # (0.106 wood) the bridge told whether wood_on is on; here because a feature
    # switched off runs no rule: off also gives the focused cutters back
    said, on = _d(s.get("wood")).get("on"), bool(cfg.get("wood_on"))
    if isinstance(said, bool) and (said != on or (not on and _d(s.get("wood")).get("focus"))):
        proposals.append(Proposal("wood_opts", {"type": "wood_opts", "on": on},
                                  f"the wood rules are {'on' if on else 'off'}: the bridge told", 3))
    lb = _d(s.get("labor"))
    jobs = _d(lb.get("jobs"))
    if any(_d(j).get("unsorted") for j in jobs.values()):
        proposals.append(Proposal("labor", {"type": "assign_labor", "job": "mining", "count": 0},
                                  "a work detail's member list is out of order (bridge 0.38.0): put it in order "
                                  "so the game gives everyone their labours again", 1))

    def want(job: str, n: int, why: str, pri: int = 3) -> None:
        j = _d(jobs.get(job))
        if not j or j.get("mode") in LABOR_MODES_FIXED or not j.get("candidates"):
            return
        short = n - int(j.get("doing") or 0)
        if short > 0:
            proposals.append(Proposal("labor", {"type": "assign_labor", "job": job, "count": min(10, short)},
                                      f"{why}: {j.get('doing') or 0} dwarf(s) do it, {n} wanted: put {short} "
                                      f"more on it", pri))

    # miners: the digging waiting, up to the free picks
    dig, need = lb.get("dig") or 0, lb.get("need") or 0
    if dig and need > 0 and (lb.get("candidates") or 0) > 0 and \
            _d(jobs.get("mining")).get("mode") not in LABOR_MODES_FIXED:
        proposals.append(Proposal("labor", {"type": "assign_labor", "job": "mining", "count": min(10, need)},
                                  f"{dig} tile(s) to dig, {lb.get('miners') or 0} dwarf(s) mining and "
                                  f"{lb.get('picks') or 0} pick(s): let {need} more dwarf(s) mine", 2))
    # (0.105.119 item33) no pick a miner can use, whoever holds the labour: D
    # (25 Nov, years 253-254) had 2 dwarves on the Miners detail, 0 picks (its
    # three iron picks were blades in weapon traps), 1217 tiles designated and
    # 41-51% of its civilians idle; the rule asked for picks only while nobody
    # mined, so none were forged and the stone, the furniture and every level
    # waited on digging nobody could do
    if dig and (lb.get("picks") or 0) == 0:
        why = (f"{lb['soldier_picks']} pick(s) are in soldiers' hands (a uniform with \"any weapon\" takes them)"
               if lb.get("soldier_picks") else
               f"the fort's {lb['built_picks']} pick(s) are built into traps (weapon-trap blades)"
               if lb.get("built_picks") else "the fort has no pick")
        # (0.105.35) nothing waits for the player: the AI forges a pick itself
        # when it has a forge and the bars; else a note of what it does meanwhile
        bars = _d(_d(_d(s.get("military")).get("gear")).get("bars"))
        metal = next((m for m in PICK_METALS if (bars.get(m) or 0) >= 2), None)
        forge = _has_shop(_d(s.get("buildings")), "MetalsmithsForge")
        if queued(s, {"metal_pick"}) or any(p.rule == "picks" for p in proposals):
            notes.append(f"{dig} tile(s) wait to be dug and nobody can dig: {why}; a pick is being forged")
        elif forge and metal:
            proposals.append(Proposal("picks", {"type": "work_order", "recipe": "metal_pick", "amount": 2,
                                                "material": f"INORGANIC:{metal}"},
                                      f"{dig} tile(s) wait to be dug and nobody can dig ({why}): forge 2 picks "
                                      f"in {metal.lower()}", 2, True))
        else:
            notes.append(f"{dig} tile(s) wait to be dug and nobody can dig: {why}. The AI forges picks as soon as "
                         + ("it has bars of copper, bronze, iron or steel (it buys iron from the caravans)" if forge
                            else "it has a forge (built once ore is found) and bars")
                         + (", and its own squads' uniforms ask for a real weapon once there are enough"
                            if lb.get("soldier_picks") else ""))
    elif lb.get("soldier_picks"):
        notes.append(f"{lb['soldier_picks']} pick(s) are in soldiers' hands, so fewer dwarves can dig")

    small = citizens < cfg["young_fort"]
    farms = has_farms(s)
    hungry = food_per_dwarf(s) < cfg["found_food_per_dwarf"]
    # far more gathering waiting than a fed fort needs (old marks): cancelled
    gathering = int(_d(_d(s.get("jobs")).get("by_type")).get("GatherPlants") or 0)
    from planner_newfields import wild_brew
    thirsty = drink_short(s, cfg) or wild_brew(s, memory, cfg)     # (0.99.6) wild plants and fruit to brew, and their seeds
    # (0.118o) nor while they are gathered for the stills: up to 100 were asked for below, cut to 20 here, and asked for again
    if not hungry and not thirsty and gathering > cfg["gather_jobs_max"] and food_per_dwarf(s) >= cfg["established_food_per_dwarf"]:
        trim = Proposal("gather_trim", {"type": "trim_gathering", "keep": cfg["gather_jobs_keep"]},
                        f"{gathering} plant-gathering jobs wait and the fort has "
                        f"{food_per_dwarf(s):g} food a dwarf: cancel all but {cfg['gather_jobs_keep']} "
                        "(the farthest first)", 5)
        zoned = gather_zones_only(memory, trim, s)
        if zoned:
            notes.append(f"{gathering} plant-gathering jobs wait, but the last look found them all fruit zones' "
                         f"(the game makes those again): looked at again in {zoned} day(s)")
        else:
            proposals.append(trim)
    # (0.118) DF takes a shrub's mark off once its job is made, so the marks alone read 0 for ever and the same shrubs were
    # marked anew each week: 1,210 jobs on some 110 shrubs in game 7's Monastery. The jobs count as marks, each shrub once
    once = cfg.get("orders_gather_once_on", True)
    standing = int(lb.get("gather_marked") or 0) + (int(lb.get("gather_jobs") or 0) if once else 0)
    stands = once and gather_stands(memory, standing, abs_tick(s))
    if once and int(lb.get("gather_twice") or 0) >= GATHER_TWICE:
        proposals.append(Proposal("gather_twice", {"type": "trim_gathering", "keep": 200, "twice": True},
                                  f"{lb['gather_twice']} plant-gathering jobs are the second or later on the same shrub: "
                                  "cancelled, each shrub keeps one", 4))
    # (0.119) fed, and the shrubs the AI marked itself stand for a fortnight with none picked: taken back. While food is
    # short they stay, and others are marked beside them below
    if stands and not hungry and not thirsty and int(lb.get("gather_own") or 0) > 0 and not any(p.rule == "gather_trim" for p in proposals):
        proposals.append(Proposal("gather_trim", {"type": "trim_gathering", "keep": 0, "old": True},
                                  f"{lb['gather_own']} shrubs the AI marked have waited {GATHER_STAND_DAYS} days with none "
                                  f"picked, and the fort has {food_per_dwarf(s):g} food a dwarf: cancelled", 5))
    # (0.119) a grown fort: by its gatherers, not its heads; in winter only when food or drink is really short
    hands = _d(jobs.get("gathering")).get("doing")
    most = min(100, 4 * (citizens if small or not isinstance(hands, int) or hands <= 0 else hands))
    rest = (not small and _d(s.get("date")).get("season") == "winter" and not drink_short(s, cfg)
            and food_per_dwarf(s) >= cfg["found_food_per_dwarf"] / 2)
    # while food is short: shrubs gathered (a few at a time: a fort where
    # everybody gathers drops everything else for it), fish caught
    if (hungry or thirsty) and not rest and (lb.get("shrubs") or 0) > 0 and (lb.get("gather_marked") or 0) < 5 \
            and (standing < max(20, most) // 4 or stands):
        n = max(20, min(most, lb["shrubs"]))
        why = (f"only {food_per_dwarf(s):g} food a dwarf" + ("" if farms else " and no farm yet")
               if hungry else f"only {int(_d(s.get('stocks')).get('drink') or 0)} drink for {citizens} and "
               "little a still can brew")
        proposals.append(Proposal("gather", {"type": "gather_plants", "count": n},
                                  why + f": gather {n} of the {lb['shrubs']} shrub(s) near the fort "
                                  "(food and drink, and seeds)", 2))
    if standing > 0 or ((hungry or thirsty) and (lb.get("shrubs") or 0) > 0):
        want("gathering", gatherers(_traits(s) if isinstance(s.get("settings"), dict) else {}, small),
             "shrubs to gather")
    fishers = 0
    if (lb.get("fish_water") or 0) > 0:
        river = 1 if memory is not None and has_rule(memory.culture, "river_bridges") else 0   # (0.103) Riverfolk
        fishers = (1 if citizens < 10 else 2) + river
        want("fishing", fishers, "water to fish in near the fort")
    # (0.104.166) far more fishing than wanted: the rest off the detail. Fishing
    # is long, lonely work at far water (Teacheroar: 84 civilians on it, no fish
    # caught, fisherdwarves the first to break and kill in the tantrum spirals)
    fj = _d(jobs.get("fishing"))
    fdoing = int(fj.get("doing") or 0)
    if fj.get("mode") == "OnlySelectedDoesThis" and fdoing > fishers + cfg["labor_trim_margin"]:
        caught = int(_d(s.get("stocks")).get("raw_fish") or 0) + int(_d(s.get("stocks")).get("fish") or 0)
        proposals.append(Proposal("labor_trim", {"type": "trim_labor", "job": "fishing", "keep": fishers},
                                  f"{fdoing} dwarves are on the fishing detail, {fishers} wanted"
                                  + (" and no fish in store" if not caught else "")
                                  + ": the rest off it (fishing is long work alone at far water; "
                                  "they miss their friends, crafts and prayer)", 3))
    if farms:
        want("farming", 2 if small else max(3, citizens // 10), "farm plots to tend")
    # (r33c) a detail the free-time rule narrowed whose jobs wait for its few
    # holders: a few more on its crew (A, 26 Nov: 16 plant-gathering jobs from
    # the fruit zones, 3 gatherers, the detail narrowed for months; the
    # gathering rule above asks only for shrubs marked). The fort idle: the
    # free-time rule widens it instead
    narrowed = lb.get("narrowed") if isinstance(lb.get("narrowed"), dict) else {}
    widening = (bool(_d(_d(s.get("needs")).get("social"))) and citizens >= cfg["free_time_min_pop"]
                and fort_idle_share(s, citizens) >= cfg.get("free_time_widen_idle", 0.2))
    for job in sorted(narrowed) if not widening else ():
        w = narrowed_waiting(lb, job, cfg)
        doing = int(_d(jobs.get(job)).get("doing") or 0)
        # never past a quarter of the fort (as _labor_waiting_rule): the crew
        # grows, the detail stays narrowed (Enxah's 100 farming jobs would
        # otherwise put the whole fort back on call, 3 a day)
        if w and doing < max(2, citizens // 4):
            n = min(3, max(1, math.ceil(int(w.get("jobs") or 0) / 5)), max(2, citizens // 4) - doing)
            want(job, doing + n, f"{w.get('jobs')} {job} job(s) wait for the {w.get('holders')} dwarves on the "
                 f"narrowed detail ({free_holders(w)} free)", 4)
    wc = _d(jobs.get("woodcutting"))
    axes = int(wc.get("tools") or 0)
    if axes:
        cutters = woodcutters(_traits(s) if isinstance(s.get("settings"), dict) else {}, small)
        # (0.104.142) more while the wood is under what the fort keeps
        # (Teacheroar: 659 -> 360 logs for 206 dwarves in a season, 1 cutter;
        # the furniture's wooden part and wooden crafts wait on it)
        # (0.106 wood) the logs a dwarf can walk to, against a floor (wood_need)
        wood, floor = wood_need(s, citizens, cfg)
        short = floor - wood
        if short > 0 and (not small or cfg.get("wood_on")):
            cutters = min(max(cutters, citizens // cfg["dwarves_per_woodcutter"]),
                          cutters + -(-short // cfg["wood_short_per_cutter"]))
            # a small fort had one cutter however short it was: D and F stood at
            # 0 logs through 250 with two axes, one cutter and 6 trees marked
            if cfg.get("wood_on") and small and (_traits(s) if isinstance(s.get("settings"), dict)
                                                 else {}).get("surface", 0) > -50:
                cutters = max(cutters, 2)
        if memory is not None and has_rule(memory.culture, "elf_friends"):
            # (0.103.4) Elf-friends: one cutter; two while short and well under the elves' quota
            felled, cap_ = trees_this_year(s, memory)
            roomy = cap_ is None or felled < cap_ * cfg["tree_quota_share"] / 2
            cutters = min(cutters, 2 if short > 0 and roomy else 1)
        cutters = min(axes, cutters)
        want("woodcutting", cutters,
             "trees to cut (wood for beds, barrels and bins)"
             + (f"; the wood is {short} short of what the fort keeps" if short > 0 else ""), 4)
    dd = _d(s.get("dead"))
    haunted = int(dd.get("ghosts") or 0) > 0 or int(dd.get("unburied") or 0) > 0     # (0.105.22)
    # (0.105.119 item33) the labours with a rule of their own that wants nobody
    # now: no skilled dwarf is put on them either (A, 25 Nov 18:25: fishing
    # trimmed to 0 for want of water, 4 skilled fishers put back 17 s later)
    gathering_wanted = standing > 0 or ((hungry or thirsty) and (lb.get("shrubs") or 0) > 0)
    unwanted = {lab for lab, on in (("FISH", fishers > 0), ("HERBALIST", gathering_wanted), ("PLANT", farms))
                if not on}
    _labor_waiting_rule(lb, citizens, cfg, proposals, drink_below_target(s, citizens, cfg, memory),   # (0.104.169)
                        haunted, unwanted)
    dedupe_labor(proposals)


# job names of the labour rules -> their labour (lua/ai-labor.lua JOBS)
JOB_LABOR = {"mining": "MINE", "woodcutting": "CUTWOOD", "gathering": "HERBALIST", "fishing": "FISH",
             "farming": "PLANT"}


def labor_of(action: dict) -> str:
    """(item33) The labour an assign_labor action asks for ('farming' and 'PLANT' are one)."""
    job = str(_d(action).get("job") or "")
    return JOB_LABOR.get(job, job.upper())


def dedupe_labor(proposals: list) -> None:
    """(0.105.119 item33) One assign_labor a labour a cycle (the most urgent):
    A, 25 Nov, 18:12: PLANT asked by two rules at once, both refused.
    count 0 (the details put in order) is no ask for a labour."""
    best: dict = {}
    for i, p in enumerate(proposals):
        a = _d(p.action)
        if p.rule != "labor" or a.get("type") != "assign_labor" or not a.get("count"):
            continue
        k = labor_of(a)
        if k not in best or p.priority < proposals[best[k]].priority:
            best[k] = i
    keep = set(best.values())
    proposals[:] = [p for i, p in enumerate(proposals)
                    if not (p.rule == "labor" and _d(p.action).get("type") == "assign_labor"
                            and _d(p.action).get("count") and i not in keep)]


# Labours with rules of their own (miners by the digging and picks, woodcutters
# by the axes, gatherers, fishers, farmers by the work there)
OWN_LABOR_RULES = {"MINE", "CUTWOOD", "HERBALIST", "FISH", "PLANT",
                   "HUNT"}   # (0.105.41, item 4) hunters only while safe (planner_provisions)


def woodcutters(traits: dict, small: bool) -> int:
    """Surface (underground - above ground): woodcutters wanted (axes
    permitting): 1 at -50 or lower, 1-2 between, one more from +50."""
    v = traits.get("surface", 0) or 0
    base = 1 if small else 2
    return 1 if v <= -50 else base + (1 if v >= 50 else 0)


def gatherers(traits: dict, small: bool) -> int:
    """Surface: plant gatherers while shrubs wait: 2-3, one fewer at -50 or
    lower, one more from +50."""
    v = traits.get("surface", 0) or 0
    base = 2 if small else 3
    return max(1, base + (1 if v >= 50 else -1 if v <= -50 else 0))


# (0.105.22) the dead's work: slabs, their engraving, coffins. (0.105.48,
# A2-5) by 53.17's labours: stone slabs and coffins are the stone carver's
# (MASON builds walls), the engraving the engraver's
DEAD_LABORS = ("STONE_CARVER", "ENGRAVER")


def free_holders(w: dict) -> int:
    """(r33c) A waiting row's holders free to take its jobs now: the
    bridge's `free` (no job, no social activity, not in the recreation
    burrow, not mad or caged) when it reports one, else `idle` (no job) as
    before. B, 26 Nov: 17 "idle" holders of every labour, 8 of them free."""
    f = w.get("free")
    if isinstance(f, int) and not isinstance(f, bool):
        return max(0, f)
    return max(0, int(w.get("idle") or 0))


# (r33c) the details the free-time rule narrows -> their labour
NARROW_LABOR = {"farming": "PLANT", "gathering": "HERBALIST"}


def narrowed_waiting(lb: dict, job: str, cfg: dict) -> dict | None:
    """(r33c) A narrowed detail's labour whose jobs wait for its few
    holders: at least labor_waiting_jobs jobs, at least free_time_wait_per_holder
    a holder, and fewer free holders than a quarter of the jobs. A, 26 Nov:
    16 plant-gathering jobs (the fruit zones) for the 3 gatherers the free-time
    rule kept, the detail narrowed for months. The waiting row, else None."""
    lab = NARROW_LABOR.get(job)
    for w in _l(lb.get("waiting")):
        if not isinstance(w, dict) or str(w.get("labor")) != lab:
            continue
        jobs, holders = int(w.get("jobs") or 0), int(w.get("holders") or 0)
        if (jobs >= cfg["labor_waiting_jobs"] and jobs >= cfg.get("free_time_wait_per_holder", 2) * holders
                and free_holders(w) * 4 < jobs):
            return w
    return None


def _labor_waiting_rule(lb: dict, citizens: int, cfg: dict, proposals: list, thirsty: bool = False,
                        haunted: bool = False, unwanted: set | frozenset = frozenset()) -> None:
    """Work that waits for a worker (lua/ai-labor.lua's waiting_work): a
    labour with jobs nobody has taken while none of its dwarves is free gets
    more dwarves, through the detail that carries it (a few at a time, up to a
    quarter of the fort). And dwarves skilled in a detail's trade who aren't
    on it (migrants come with trades) are put on it."""
    made = 0
    for w in _l(lb.get("waiting")):
        if not isinstance(w, dict) or made >= cfg["labor_moves_per_cycle"]:
            continue
        lab, jobs, holders = str(w.get("labor")), int(w.get("jobs") or 0), int(w.get("holders") or 0)
        # (0.102.2) brewing while drink is short: one waiting job is enough
        # (Monastery: 5 stills, 4 brewers, drink 1.9 -> 0.1 a dwarf)
        # (0.105.22) and the dead's work while ghosts walk or bodies wait: B
        # (4-5 Nov) had 41 ghosts, the slab order's one job waiting at the
        # workshop "for a worker with the labour" 30 times, no mason added
        # (0.105.24) and work nobody in the fort can do at all (no dwarf outside
        # the squads has the labour): one job waits for ever. D and E (2-5 Nov)
        # bound the library's quires one sheet at a time: make_quire "1 job
        # waits at the workshop for a worker with the labour" 60 days, then
        # cancelled as stuck, 140 and 73 times, and the library kept 0 of 10
        # writing materials (parchment in C 51 times, likewise)
        least = 1 if ((thirsty and lab == "BREWER") or (haunted and lab in DEAD_LABORS) or holders == 0) \
            else cfg["labor_waiting_jobs"]
        # (hauling: brain/planner_hauling.py, through the AI's own hauling detail)
        if (lab in OWN_LABOR_RULES or lab.startswith("HAUL") or jobs < least
                or free_holders(w) > 0 or w.get("mode") in LABOR_MODES_FIXED
                or holders >= max(2, citizens // 4)):
            continue
        n = min(3, max(1, math.ceil(jobs / 5)))
        proposals.append(Proposal("labor", {"type": "assign_labor", "job": lab, "count": n},
                                  f"{jobs} {lab.lower().replace('_', ' ')} job(s) wait and none of the {holders} "
                                  f"dwarf(s) who do it is free: put {n} more on it"
                                  + (f" (the {w.get('detail')} work detail)" if w.get("detail") else ""), 4))
        made += 1
    for k in _l(lb.get("skilled_off")):
        if not isinstance(k, dict) or made >= cfg["labor_moves_per_cycle"]:
            continue
        lab, n = str(k.get("labor")), int(k.get("skilled") or 0)
        if lab in ("MINE", "CUTWOOD", "HUNT") or n <= 0:   # (those go by the picks and axes; hunters by planner_provisions)
            continue
        if lab in {JOB_LABOR.get(j) for j in _d(lb.get("narrowed"))}:
            continue            # (0.118) cut down to a crew for the others' free time: they were put back a day later (32 times)
        if lab in unwanted:                                 # (item33) its own rule wants nobody now
            continue
        proposals.append(Proposal("labor", {"type": "assign_labor", "job": lab, "count": min(3, n),
                                            "min_skill": 3},
                                  f"{n} dwarf(s) skilled in {lab.lower().replace('_', ' ')} aren't on the "
                                  f"{k.get('detail')} work detail: put them on their trade", 5))
        made += 1
