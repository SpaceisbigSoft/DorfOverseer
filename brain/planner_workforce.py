"""(0.114) Who works: the one count behind the owner's rule that a share of the adults does,
30 to 60% by the fort's type (planner_fort_type.workers_share).

    count(s)   {adults, soldiers, off_duty, free_days, off: {why: n}, friends, working, need}

  * adults: with the soldiers away on a mission, as the army's own cap counts them;
  * a soldier is no worker, on duty or off (the rule since 0.110: the cap, `work_capable`, the effects' measure). Off duty
    they do labour between drills, and it is a bonus nobody plans with. So free days, soldiers' places in the burrow and
    their wounds take no worker away; they are shown, not counted;
  * off work, each once: the recreation burrow, a term of study, the hospital (resting, or waiting for care with nothing to
    do), the insane, caged and chained (lua/ai-bridge-report.lua `dwarves.off_work`; an older bridge: reckoned, without
    the hospital).

Who gives way (`gear_workforce_on`):
  * the cure of the very unhappy, the hospital: nobody. The army's cap falls by them (planner_army_size). At once for
    drafting; for sending home only by those off work all the last weeks, so that a fight's wounded cost no squad, and never
    in an alarm;
  * friends and scholars: they get what is left over the share after the army's next recruits, and a draft waits for those
    already there (`settle`)."""

from __future__ import annotations

import math

from digest import _d, _l
from util import int_or_none as _num

WHY = {"burrow": "in the recreation burrow", "study": "at study", "hospital": "in hospital", "unfit": "insane or locked up"}


def _heads(v) -> int:
    return max(0, _num(v) or 0)


def counted(cfg) -> bool:
    """Are those off work taken off what the army may have?"""
    from planner_gear_state import on
    return on(cfg, "gear_workforce_on") and on(cfg, "gear_afford_on")


def _off(s: dict, dw: dict) -> dict:
    read = dw.get("off_work")
    if isinstance(read, dict):
        return {k: _heads(read.get(k)) for k in WHY}
    rec = _d(_d(s.get("society")).get("recreation"))
    burrow = max(0, _heads(rec.get("members")) - _heads(rec.get("for_soldiers")))
    study = _heads(_d(_d(s.get("taverns")).get("study")).get("n"))
    a, q, able = (_num(dw.get(k)) for k in ("adults", "in_squads", "work_capable"))
    if None in (a, q, able):
        return {"burrow": burrow, "study": study, "hospital": 0, "unfit": 0}
    total = max(0, a - q - able)            # (read with the adults; the other sections may be days old)
    study = min(study, total)
    burrow = min(burrow, total - study)
    return {"burrow": burrow, "study": study, "hospital": 0, "unfit": total - study - burrow}


def count(s: dict, cfg: dict | None = None) -> dict | None:
    dw, mil = _d(s.get("dwarves")), _d(s.get("military"))
    adults = _num(dw.get("adults"))
    if not adults or adults < 0:
        return None
    from planner_recovery import soldiers_away
    away = soldiers_away(s)
    adults += away
    soldiers = next((v for v in (_num(mil.get("soldiers_all")), _num(mil.get("soldiers"))) if v is not None), None)
    if soldiers is None:
        soldiers = _heads(dw.get("in_squads")) + away
    off = _off(s, dw)
    from planner_off_duty import off_squads
    from planner_fort_type import workers_share
    share = workers_share(s, cfg)
    return {"adults": adults, "soldiers": soldiers, "off_duty": min(soldiers, sum(off_squads(s, _d(cfg)).values())),
            "free_days": len(_l(_d(s.get("freetime")).get("out"))), "off": off,
            "friends": min(off["burrow"], _heads(_d(_d(s.get("society")).get("recreation")).get("for_friends"))),
            "working": max(0, adults - soldiers - sum(off.values())), "need": math.ceil(adults * share - 1e-9)}


def held_off(s: dict, cfg: dict) -> int:
    """Those off work whom nothing calls back for the army's sake: the cure, the hospital, the unfit."""
    c = count(s, cfg) if counted(cfg) else None
    return sum(c["off"].values()) - c["off"]["study"] - c["friends"] if c else 0


def all_off(s: dict, cfg: dict) -> int:
    c = count(s, cfg) if counted(cfg) else None
    return sum(c["off"].values()) if c else 0


def steady_off(m: dict, week: int, now_off: int | None = None) -> int:
    """The fewest of `held_off` in the last four weeks, 0 before two weeks are known. `now_off`: book it. `m`: gear_mem."""
    rows = [r for r in _l(m.get("off")) if isinstance(r, list) and len(r) == 2 and week - 4 <= r[0] <= week]
    if now_off is not None:
        if rows and rows[-1][0] == week:
            rows[-1] = [week, min(rows[-1][1], now_off)]
        else:
            rows.append([week, now_off])
        m["off"] = rows
    return min(r[1] for r in rows) if rows and rows[0][0] <= week - 2 else 0


def _cure(s: dict, c: dict, a: dict) -> int:
    """Civilians in the burrow for their unhappiness, or about to be."""
    kinds = ("miserable", "very_unhappy") + (("unhappy",) if a.get("unhappy") else ())
    from planner_killers import held_killer_ids
    held = held_killer_ids(s)
    low = sum(1 for x in _l(_d(s.get("needs")).get("stressed")) if isinstance(x, dict) and x.get("stress") in kinds
              and not x.get("squad") and not x.get("child") and x.get("id") not in held)      # (the burrow takes no child, no killer)
    return max(c["off"]["burrow"] - c["friends"], min(low, _heads(a.get("max"))))


def _calm(s: dict) -> bool:
    return s.get("civ_alert") is not True and not _heads(_d(s.get("others_on_map")).get("threats_that_can_reach_dwarves"))


def settle(s: dict, cfg: dict, proposals: list, notes: list) -> None:
    """Over the cycle's finished proposals: recruits, scholars and friends share what is left over the workers' part."""
    from planner_army_size import share_cap
    from planner_fort_type import friends_most, percent
    c, cap = count(s, cfg), share_cap(s, cfg)
    if c is None or cap is None:
        return
    whole = counted(cfg)
    asks = [p for p in proposals if _d(p.action).get("type") == "recreation" and not p.action.get("release")]
    cure = _cure(s, c, asks[0].action if asks else {})
    room = max(0, cap - c["soldiers"]) - cure - (c["off"]["hospital"] + c["off"]["unfit"] if whole else 0)
    left, wait = room - c["off"]["study"], 0
    if whole:
        # (those about to go in for the cure are off work too: `cure`, not only who is there)
        n, wait = _recruits(s, cfg, c, proposals, notes, left - c["friends"], cure - (c["off"]["burrow"] - c["friends"]))
        left -= n                                    # (`wait`: recruits held back for the friends there send none of them home)
        for p in [p for p in proposals if _d(p.action).get("type") == "study_term" and not p.action.get("release")]:
            k = min(_heads(p.action.get("max")), max(0, left))
            # scholars before friends, but not in the places of friends still there: those are kept for them (`left`: no new
            # friend comes in), and the term begins as they go
            now = min(k, max(0, left - c["friends"]))
            left, wait = left - k, wait + k - now
            if now < 1:
                proposals.remove(p)
                notes.append(f"no term of study now: {percent(s, cfg)} of the adults stay at work, and "
                             + (f"{c['friends']} are with friends till their week is over" if k else "nobody is over that"))
                continue
            p.action = {**p.action, "max": now}
    ease = friends_most(s, cfg, c["adults"])
    for p in asks:
        if (p.action.get("friends") or 0) > ease:
            p.action = {**p.action, "friends": ease}
        a, most, there = p.action, max(0, left), c["friends"]
        # (0.113) those already in over that number go back to work too; (0.114) not for today's patients: a hospital with
        # one more or less each day sent a Garden fort's friends in and out 86 times a year. Their week ends by itself. Nor for
        # the scholars who wait for their places
        stay = max(0, left + wait + (c["off"]["hospital"] if whole else 0))
        if there > stay:
            a = p.action = {**a, "friends_most": min(stay, 15)}
            notes.append(f"{there - stay} of the {there} in the recreation burrow for friends go back: {percent(s, cfg)} of the adults stay at work")
        if not a.get("friends") or a["friends"] <= most:
            continue
        notes.append(f"{most} of {a['friends']} places for friends in the recreation burrow: {percent(s, cfg)} of the adults stay at work")
        # (0.113: `near` stays while somebody is in for friends, 0.114: or a soldier: his stay is judged as he goes)
        seated = there or _heads(_d(_d(s.get("society")).get("recreation")).get("for_soldiers"))
        gone = ("friends", "friend_days") + (() if a.get("soldiers") else ("circle",) if seated else ("circle", "near"))
        p.action = {**a, "friends": most} if most else {k: v for k, v in a.items() if k not in gone}
        from planner_friends import _nobody_left
        if _nobody_left(s, p.action):
            proposals.remove(p)


def _recruits(s: dict, cfg: dict, c: dict, proposals: list, notes: list, free: int, coming: int = 0) -> tuple:
    """How many recruits this cycle asks for, and how many of them wait. In calm, past the guard, no more of them than `free` places go now: the rest
    wait for the friends and scholars to come back to work. (Past the cap the danger and the guard decide: planner_draft_guard.)"""
    from planner_military_squads import civilian_cap
    from planner_fort_type import percent
    rows = [p for p in proposals if _d(p.action).get("type") in ("squad_fill", "squad_make", "make_squad")]
    n = sum(_heads(p.action.get("count")) or 1 for p in rows)
    cap, have = civilian_cap(s, cfg), _heads(_d(s.get("military")).get("soldiers"))
    if not n or not _calm(s) or cap is None or have >= cap or have < int(cfg.get("guard_min_soldiers", 3)):
        return n, 0
    went = 0
    for p in rows:
        k = min(_heads(p.action.get("count")) or 1, max(0, free))
        free, went = free - k, went + k
        if k < 1:
            proposals.remove(p)
            notes.append(f"the draft waits: {sum(c['off'].values())} are off work ({c['friends']} with friends, {c['off']['study']} at "
                         f"study){f', {coming} more go in for the cure' if coming > 0 else ''}, and {percent(s, cfg)} of the adults stay at work")
        elif p.action.get("count"):
            p.action = {**p.action, "count": k}
    return n, n - went


def line(s: dict, cfg: dict | None = None) -> str:
    """For the season's report."""
    c = count(s, cfg)
    if c is None:
        return ""
    from planner_fort_type import percent
    share, floor = round(100 * c["working"] / c["adults"]), percent(s, cfg)
    out = f"{c['working']} of {c['adults']} grown dwarves ({share}%; "
    out += f"this fort's floor of {floor} is kept" if c["working"] >= c["need"] else f"{c['need'] - c['working']} short of this fort's floor of {floor}"
    out += f"); {c['soldiers']} soldiers"
    extra = [f"{c[k]} {w}" for k, w in (("off_duty", "off duty"), ("free_days", "on free days")) if c[k]]
    out += f" ({', '.join(extra)})" if extra else ""
    why = [f"{c['off'][k]} {w}" for k, w in WHY.items() if c["off"][k]]
    return out + ("; off work: " + ", ".join(why) if why else "; nobody else off work")
