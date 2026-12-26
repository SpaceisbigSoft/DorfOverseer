r"""The scenario bench's group `orders` (0.109.1): questions the forts' nights left open, each with a rule and an `answer`.

    python brain\scenario_bench.py batch --scenarios own_order do_now irritation birds leash --slot-dir ... --game-dir ...
        --save "D:\...\a grown fort's save" --out-dir ...

They need a grown fort (a squad of three, two stoneworker's shops, 90 or so dwarves): `firsts --saves` lists the
old ones. `all` leaves them out. Steps and the rules in full: docs/bench-0.109.1.md.

own_order, do_now, shop_front and irritation are `solo`: they ask DF, not the AI, so no overseer is started (its orders and
labours would be in the way) and lua/ai-scenario-orders.lua keeps the game going. birds and leash have the
overseer at work, as in a fort. All five are measured in the game every 5-100 ticks; here is only the judge.

    pass   the answer the AI's code rests on, or the rule kept
    fail   the other answer, or the rule broken
    void   no clear answer; what was read is told all the same

The result's `orders` holds {"answer": ..., "facts": ...}. This file imports nothing of the overseer's (scenario_defs loads it).
"""

from __future__ import annotations

from util import as_dict as _d, as_list as _l

DAY = 1200

SCENARIOS: dict[str, dict] = {
    "own_order": {
        "about": "a squad ordered 30 tiles west and one member 30 tiles east by his own order, then the sides swapped: whom he follows",
        "stage": ("own_order", {}), "when": {"day": 0}, "days": 3, "solo": True, "ask": {"orders": True},
        "rule": {"kind": "own_order"}},
    "do_now": {
        "about": "one stoneworker, two shops of three jobs: is the last job of the farther shop taken first when it is flagged "
                 "do-now (5 rounds), and not without the flag (5 rounds)",
        "stage": ("do_now", {"rounds": 5}), "when": {"day": 0}, "days": 12, "solo": True, "ask": {"orders": True},
        "rule": {"kind": "do_now", "most": 0.8, "least": 0.2, "rounds_min": 4}},
    "shop_front": {
        "about": "the same worker and shops; the last job of the farther shop as it stands, moved to the front of its shop's list, "
                 "that and flagged do-now, that and the nearer shop's jobs suspended (4 rounds of each): when is it taken first",
        "stage": ("do_now", {"rounds": 4, "arms": "place"}), "when": {"day": 0}, "days": 12, "solo": True, "ask": {"orders": True},
        "rule": {"kind": "shop_front", "most": 0.75, "least": 0.25, "rounds_min": 3}},
    "irritation": {
        "about": "the wilderness' irritation counter before and after a felled tree, a gathered plant and a fish, then over the "
                 "new year (args: jump=false: the date is left alone)",
        "stage": ("irritation", {"jump": True}), "when": {"day": 0}, "days": 12, "solo": True, "ask": {"orders": True},
        "rule": {"kind": "irritation"}},
    "birds": {
        "about": "six agitated giant birds near the citizens outside, seven days: the alarm within a day of the danger (or two cycles "
                 "of the AI), one killed by them at most, nobody after the alarm went down, nobody shut out",
        "stage": ("birds", {"count": 6}), "when": {"day": 1}, "days": 7, "ask": {"orders": True},
        "tries_days": 6,
        "rule": {"kind": "birds", "alarm_ticks": 1200, "cycles": 2, "dead_max": 1, "dead_stop": 3, "down_near": 60, "cut_days": 1}},
    "leash": {
        "about": "the work leash on in a grown fort (ten days; --days 28 for a month): work outside it left, nobody stranded, "
                 "digging and hauling go on, the call under a second",
        "stage": ("leash", {}), "when": {"day": 1}, "days": 10, "ask": {"orders": True},
        "config": {"arrivals_on": True, "arrivals_leash_on": True, "arrivals_leash_citizens": 20},
        "rule": {"kind": "leash", "on_days": 4, "on_share": 0.8, "out_share": 0.02, "ms_max": 1000}},
}
GROUP = tuple(SCENARIOS)


def grouped(name: str) -> bool:
    return name in SCENARIOS


def _n(v) -> int:
    return int(v) if type(v) in (int, float) else 0


def _facts(tr) -> dict:
    return _d(tr.last.get("orders"))


def _broken(o: dict, final: bool):
    """What voids any of them: an error of the measuring's own, or nothing measured."""
    if o.get("error"):
        return "void", [f"the measuring in the game stopped: {o['error']}"]
    if not o and final:
        return "void", ["nothing measured was read from the game"]
    return None


# --- own_order ------------------------------------------------------------------------------------------------

def own_answer(o: dict) -> tuple[str, list[str]]:
    """own / squad / unclear, by where he is bound or stands at 600 ticks in both rounds; the others of the
    squad are the control: at least half of them on their way to the squad's place, or the order does nothing."""
    said, words = [], []
    for r in _l(o.get("rounds")):
        reads = _l(_d(r).get("reads"))
        if len(reads) < 2:
            continue
        last, others = reads[-1], _d(reads[-1].get("others"))
        n, went = sum(map(_n, others.values())), _n(others.get("squad"))
        control = went * 2 >= n > 0
        said.append(last.get("side") if control else None)
        words.append(f"own place {r.get('own')}: he " + (f"follows {'his own' if last.get('side') == 'own' else 'the squad`s'} order"
                     if last.get("side") else "goes to neither") + f" (300 ticks: {reads[0].get('side') or 'neither'}), "
                     f"{went} of {n} others at the squad's")
    if len(said) == 2 and said[0] == said[1] and said[0] in ("own", "squad"):
        return said[0], words
    return "unclear", words or ["no round was read to its end"]


def _own_order(tr, rule, final):
    o = _facts(tr)
    bad = _broken(o, final)
    if bad:
        return bad
    if not (o.get("done") or final):
        return None
    got, words = own_answer(o)
    return {"own": "pass", "squad": "fail"}.get(got, "void"), [
        {"own": "a soldier's own order goes before his squad's", "squad": "the squad's order goes before a soldier's own"}
        .get(got, "unclear which order goes first"), *words]


# --- do_now ---------------------------------------------------------------------------------------------------

LAST = "far 3"


def donow_answer(o: dict) -> dict:
    out = {}
    for key, flag in (("flagged", True), ("plain", False)):
        rows = [r for r in _l(o.get("rounds")) if _d(r).get("flagged") is flag and r.get("took")]
        took: dict[str, int] = {}
        for r in rows:
            took[r["took"]] = took.get(r["took"], 0) + 1
        out[key] = {"rounds": len(rows), "last_first": took.get(LAST, 0), "took": took,
                    "other_jobs_before": [_n(r.get("others")) for r in rows], "ticks": [_n(r.get("ticks")) for r in rows]}
    return out


def _do_now(tr, rule, final):
    o = _facts(tr)
    bad = _broken(o, final)
    if bad:
        return bad
    if not (o.get("done") or final):
        return None
    a = donow_answer(o)
    f, p = a["flagged"], a["plain"]
    words = [f"the last job of the farther shop was taken first in {f['last_first']} of {f['rounds']} rounds with the flag, "
             f"{p['last_first']} of {p['rounds']} without; other work taken before: {sum(f['other_jobs_before'])} with, "
             f"{sum(p['other_jobs_before'])} without"]
    if min(f["rounds"], p["rounds"]) < rule["rounds_min"]:
        return "void", [f"too few rounds in which a job was taken ({rule['rounds_min']} of each needed)", *words]
    with_, without = f["last_first"] / f["rounds"], p["last_first"] / p["rounds"]
    if without > rule["least"]:
        return "void", ["that job is often taken first without the flag too: nothing told", *words]
    if with_ >= rule["most"]:
        return "pass", ["do-now goes before the queue and the nearer shop", *words]
    return ("fail", ["do-now does not go before the queue", *words]) if with_ <= rule["least"] else \
        ("void", ["unclear: the flag helps only now and then", *words])


PLACE_ARMS = ("plain", "place", "place_flag", "rivals")


def place_answer(o: dict) -> dict:
    """Each arm's rounds, how often the job was taken first, and the jobs seen on DF's board before a taker came."""
    out = {}
    for arm in PLACE_ARMS:
        rows = [r for r in _l(o.get("rounds")) if _d(r).get("arm") == arm and r.get("took")]
        took: dict[str, int] = {}
        board: dict[str, int] = {}
        for r in rows:
            took[r["took"]] = took.get(r["took"], 0) + 1
            for k in _d(r.get("posted")):
                board[k] = board.get(k, 0) + 1
        out[arm] = {"rounds": len(rows), "last_first": took.get(LAST, 0), "took": took, "on_board": board}
    return out


def _first_place(tr, rule, final):
    o = _facts(tr)
    bad = _broken(o, final)
    if bad:
        return bad
    if not (o.get("done") or final):
        return None
    a = place_answer(o)
    words = [f"{k}: {v['last_first']} of {v['rounds']} (taken: {v['took']}; on the board: {v['on_board'] or 'not seen'})" for k, v in a.items()]
    if min(v["rounds"] for v in a.values()) < rule["rounds_min"]:
        return "void", [f"too few rounds in which a job was taken ({rule['rounds_min']} of each needed)", *words]
    share = {k: v["last_first"] / v["rounds"] for k, v in a.items()}
    if share["plain"] > rule["least"]:
        return "void", ["that job is often taken first where it stands: nothing told", *words]
    for arm, why in (("place", "the front of its shop's list is enough"),
                     ("place_flag", "at the front of its shop's list the do-now flag counts (orders_first_rivals_on can stay off)"),
                     ("rivals", "the front of the list and the flag are not enough: the rival shop's jobs must be suspended "
                                "(orders_first_rivals_on)")):
        if share[arm] >= rule["most"]:
            return "pass", [why, *words]
    if max(share.values()) <= rule["least"]:
        return "fail", ["the place in the list moves nothing, not even with no rival: ai-shop-first is of no use", *words]
    return "void", ["unclear: it helps only now and then", *words]


# --- irritation -----------------------------------------------------------------------------------------------

CLOSE = 10            # ticks: a job's end and the counter's change may be a look apart
ACTS = ("tree", "plant", "fish")


def irritation_answer(o: dict) -> dict:
    """{act: the counter's rise at each such act that happened alone}, `alone`: changes no act stands beside."""
    rows: list[dict] = []
    for r in _l(o.get("rows")):
        r = {k: _n(_d(r).get(k)) for k in ("ticks", "before", "after", *ACTS)}
        if rows and r["ticks"] - rows[-1]["ticks"] <= CLOSE:
            rows[-1] = {**rows[-1], "ticks": r["ticks"], "after": r["after"], **{k: rows[-1][k] + r[k] for k in ACTS}}
        else:
            rows.append(r)
    out: dict = {k: [] for k in ACTS}
    out["alone"] = []
    for r in rows:
        did = [k for k in ACTS if r[k]]
        if len(did) == 1:
            out[did[0]].append(round((r["after"] - r["before"]) / r[did[0]], 1))
        elif not did:
            out["alone"].append(r["after"] - r["before"])
    y = _d(o.get("newyear"))
    out["newyear"] = _n(y["after"]) - _n(y.get("before")) if "after" in y else None
    out["counter"] = {"start": o.get("start"), "settings": o.get("settings")}
    return out


def _irritation(tr, rule, final):
    o = _facts(tr)
    bad = _broken(o, final)
    if bad:
        return bad
    # (the date is set to the year's eve at the end, far past the deadline: the measuring ends itself soon after)
    if not o.get("done") and (o.get("acts_over") or not final):
        return None
    a = irritation_answer(o)
    words = [f"{k}: {', '.join(f'{x:+g}' for x in a[k]) or 'none seen alone'}" for k in ACTS] + \
        [f"new year: {a['newyear']:+d}" if a["newyear"] is not None else "new year: not read"]
    if not a["tree"]:
        return "void", ["no tree was felled by itself", *words]
    if max(a["tree"]) <= 0 and max([0, *a["alone"]]) > 0:
        return "void", ["the counter rose with no act beside it: the felling's own rise may have come later than it is looked for", *words]
    if max(a["tree"]) <= 0:
        return "fail", ["a felled tree did not raise the counter (it counts in savage country only)", *words]
    # (each act is an answer of its own: one that was not seen takes nothing from the tree's)
    words = [w if a.get(w.split(":")[0]) != [] else w.split(":")[0] + ": not read" for w in words]
    return "pass", ["read for " + ", ".join(k for k in ACTS if a[k]), *words]


# --- birds ----------------------------------------------------------------------------------------------------

def _gates(tr) -> None:
    """The gates' changes and who stands cut off, kept on the track at every look."""
    got = getattr(tr, "orders_seen", None)
    if got is None:
        got = tr.orders_seen = {"shut": None, "gates": [], "cut": {}, "cut_max": 0}
    rows = [r for r in _l(tr.last.get("entrances")) if _d(r).get("shut") is not None]
    shut = sorted(r.get("id") for r in rows if r["shut"] is True)
    if shut != got["shut"] and len(got["gates"]) < 30:
        got["gates"].append({"day": tr.day(), "shut": shut, "of": len(rows)})
    got["shut"] = shut
    got["cut"] = {i: got["cut"].get(i, tr.now) for i in _l(tr.last.get("cut_off"))}
    got["cut_max"] = max([got["cut_max"], *(tr.now - t for t in got["cut"].values())])


def birds_answer(tr) -> dict:
    o, seen = _facts(tr), getattr(tr, "orders_seen", None) or {}
    alarm, hits, danger = _l(o.get("alarm")), _d(o.get("hits")), o.get("danger")
    flock = set(_l(o.get("flock"))) | set(tr.staged)
    first = None
    if danger is not None:              # up when the danger was there, or the first time after
        first = 0 if _alarm_row(o, danger).get("on") is True else \
            next((_n(r.get("ticks")) - danger for r in alarm if r.get("on") is True and _n(r.get("ticks")) > danger), None)
    drops = [r for i, r in enumerate(alarm) if r.get("on") is False and i > 0 and _n(r.get("alive")) > 0]
    squads = _d(o.get("squads"))
    melee = [k for k, v in squads.items() if _n(_d(v.get("weapons")).get("melee")) and _n(v.get("ticks")) >= DAY]
    return {"removed_before": o.get("removed"), "not_removed": o.get("not_removed"), "bitten": len(_l(o.get("bitten"))),
            "closest": o.get("closest"), "goals": o.get("goals"), "alarm_was_up": bool(o.get("alarm_was_up")),
            "danger_at": danger, "danger_why": o.get("danger_why"), "cycles_since_danger": seen.get("cycles"),
            "dead": len(tr.deaths), "by_birds": len([d for d in tr.deaths if d.get("killer_id") in flock]),
            "alarm_after_danger": first, "alarm_due": seen.get("due"), "alarm_up_ticks": _n(o.get("up")), "of_ticks": _n(o.get("ticks")),
            "alarm_down_with_birds": [{k: r.get(k) for k in ("ticks", "alive", "shown", "near")} for r in drops],
            "squads_sent": squads, "hits": hits, "birds": o.get("birds"), "gates": seen.get("gates"),
            "guests": [_d(g).get("name") for g in _l(o.get("guests"))],
            "melee_hits_in_air": "yes" if _n(hits.get("melee_air")) else "no" if melee else "not seen"}


def _alarm_row(o: dict, ticks: float) -> dict:
    """The alarm's last change by then."""
    got: dict = {}
    for r in _l(o.get("alarm")):
        if _n(r.get("ticks")) > ticks:
            break
        got = r
    return got


def _where(o: dict) -> str:
    """(0.113) The way there, look by look, up to the alarm: game4 told the verdict and not where the birds had been."""
    rows, out = [r for r in _l(o.get("looks")) if isinstance(r, dict)], []
    for r in rows:
        near = r.get("near")
        out.append(f"{r.get('t')}: {near if near is not None else '-'}/{_n(r.get('within'))}{'!' if r.get('alarm') else ''}")
        if r.get("alarm") and len(out) > 1:
            break
    return ", ".join(out if len(out) <= 40 else out[:25] + ["..."] + out[-14:]) or "not written"


def _due(tr, rule: dict, o: dict) -> None:
    """When the alarm is due, in ticks after the danger: alarm_ticks, or the look by which the AI had made its cycles since,
    if that is later. A report takes 8-20 real seconds (24 Dec: two runs ended with 0 and 1 cycle, and were no test)."""
    seen = tr.orders_seen
    if o.get("danger") is None or seen.get("due") is not None:
        return
    at = _n(o.get("danger_tick")) or tr.start + _n(o["danger"])
    seen["cycles"] = len([t for t in getattr(tr, "cycle_ticks", None) or [] if _n(t) >= at])
    if seen["cycles"] >= rule["cycles"]:
        seen["due"] = max(rule["alarm_ticks"], tr.now - at)


def from_evidence(tr, ev: dict) -> None:
    if isinstance(ev.get("cycle_ticks"), list):
        tr.cycle_ticks = ev["cycle_ticks"]


def _birds(tr, rule, final):
    _gates(tr)
    o = _facts(tr)
    bad = _broken(o, final)
    if bad:
        return bad
    if not o:
        return None
    _due(tr, rule, o)
    a, ticks = birds_answer(tr), _n(o.get("ticks"))
    over = _n(o.get("alive")) == 0 and ticks - _n(o.get("last_alive")) >= DAY / 2
    if a["by_birds"] < rule["dead_stop"] and not final and not over:
        return None                             # (the days are played whole: what comes later is the test)
    words = [f"{a['dead']} dead ({a['by_birds']} by the birds); alarm "
             + (f"{a['alarm_after_danger']} ticks after the danger (due by {a['alarm_due'] or 'the second cycle'}), up "
                f"{100 * a['alarm_up_ticks'] // max(1, ticks)}% of the time, down {len(a['alarm_down_with_birds'])} time(s) with birds about"
                if a["alarm_after_danger"] is not None else "never up after the danger"),
             f"the danger from tick {a['danger_at']} ({a['danger_why']}), {a['cycles_since_danger']} cycle(s) of the AI since it until the alarm was due; "
             f"{a['bitten']} wound(s) by the birds, the nearest {a['closest'] if a['closest'] is not None else '?'} tile(s) from a citizen outside",
             "taken off the map before: " + (", ".join(str(_d(r).get("name")) for r in _l(a["removed_before"])) or "nothing")
             + "; come of itself: " + (", ".join(map(str, a["guests"])) or "nothing"),
             f"squads sent: {len(a['squads_sent'])}; a melee soldier's hit on a bird in the air: {a['melee_hits_in_air']} "
             f"({_n(a['hits'].get('melee_air'))} in the air, {_n(a['hits'].get('melee_ground'))} on the ground; shots "
             f"{_n(a['hits'].get('ranged_air'))} and {_n(a['hits'].get('ranged_ground'))})",
             "where they were (tick: tiles to the nearest civilian outside/birds within 60 of one, ! the alarm up): " + _where(o)]
    # (agitated wildlife of the country's own is more of the same danger, not another)
    wild = {_d(g).get("id") for g in _l(o.get("guests"))}
    others = [v for k, v in tr.others.items() if k not in wild]

    def broken(why):
        if others:
            return "void", [why + ", but a danger of the game's own came: " + ", ".join(map(str, others[:3])), *words]
        return "fail", [why, *words]
    if a["by_birds"] > rule["dead_max"]:
        return broken(f"{a['by_birds']} citizens killed by the birds, {rule['dead_max']} allowed")
    if a["danger_at"] is None:
        return "void", ["no bird came near: nothing was tested", *words]
    flock = set(_l(o.get("flock"))) | set(tr.staged)
    after = [r for d in tr.deaths if d.get("killer_id") in flock for r in [_alarm_row(o, _n(d.get("day", 0) * DAY))]
             if r.get("on") is False and r is not _l(o.get("alarm"))[0] and r.get("near") is not None and r["near"] <= rule["down_near"]]
    if after:
        return broken(f"{len(after)} killed by a bird after the alarm went down with birds near")
    first, due = a["alarm_after_danger"], a["alarm_due"]
    if first is None or due is not None and first > due:
        if due is None:
            return "void", [f"the AI made {a['cycles_since_danger']} cycle(s) after the danger, {rule['cycles']} needed", *words]
        # (gone before the alarm was due: no danger to answer)
        if _n(o.get("last_alive")) - a["danger_at"] > due:
            return broken(f"no alarm within {due} ticks of the danger")
    if tr.orders_seen["cut_max"] >= rule["cut_days"] * DAY:
        return broken("a citizen stood shut out for a day")
    if a["alarm_was_up"] and not any(r.get("on") is False and _n(r.get("ticks")) <= a["danger_at"] for r in _l(o.get("alarm"))):
        return "void", ["the alarm was up before the birds came: whether they raise it was not tested", *words]
    return "pass", ["the birds were held off" if not over else "the birds are dead or gone", *words]


# --- leash ----------------------------------------------------------------------------------------------------

def leash_answer(o: dict) -> dict:
    on, looks = _n(o.get("on")), _n(o.get("member_looks"))
    return {"on_after_ticks": o.get("on_at"), "on_share": round(on / max(1, on + _n(o.get("off"))), 2), "members": o.get("members"),
            "work_outside_share": round(_n(o.get("worked_out")) / looks, 3) if looks else None, "work_outside": o.get("out_kinds"),
            "jobs_outside_left": _n(o.get("out_waiting")), "stranded": _l(o.get("stranded")), "longest_outside_ticks": _n(o.get("far_max")),
            "dig_share": round(_n(o.get("dig_looks")) / o["dig_wanted"], 2) if _n(o.get("dig_wanted")) else None,
            "haul_share": round(_n(o.get("haul_looks")) / on, 2) if on else None,
            "tiles_dug": _n(o.get("dug")) - _n(o.get("dug_on")), "call_ms": o.get("ms_max"), "calls": _n(o.get("calls")), "failed": o.get("failed")}


def _leash(tr, rule, final):
    o = _facts(tr)
    bad = _broken(o, final)
    if bad:
        return bad
    a = leash_answer(o)
    if a["on_after_ticks"] is None:
        if tr.day() < rule["on_days"] and not final:
            return None
        # (its switch is on for this run; but low drink or plants, or a danger, keep it off by its own rules)
        if not a["failed"]:
            return "void", [f"the leash was not asked for in {tr.day():.0f} days (low drink or plants, a danger, under 20 dwarves?)"]
        return "fail", [f"the leash never went on in {tr.day():.0f} days: {a['failed']}"]
    if not final:
        return None
    if tr.others:
        note = ["a danger of the game's own came: " + ", ".join(map(str, list(tr.others.values())[:3]))]
    else:
        note = []
    words = [f"on after {a['on_after_ticks']} ticks, {a['on_share']:.0%} of the time since; {a['members']} leashed; work outside it in "
             f"{a['work_outside_share'] or 0:.1%} of their looks; at most {a['jobs_outside_left']} job(s) outside left waiting",
             f"digging in {a['dig_share'] if a['dig_share'] is not None else 'no'} of the looks that had any, {a['tiles_dug']} tiles; "
             f"hauling in {a['haul_share']}; the call {a['call_ms']} ms ({a['calls']})", *note]
    why = []
    if a["on_share"] < rule["on_share"]:
        if tr.others:
            return "void", ["the leash was mostly off, with a danger about", *words]
        if not a["failed"]:
            return "void", ["the leash stood down by its own rules: the journal's note 'work leash: off' says which", *words]
        why.append(f"the leash did not stay on: {a['failed']}")
    if a["work_outside_share"] is None:
        return "void", ["it was on too short a time to tell", *words]
    if a["work_outside_share"] > rule["out_share"]:
        why.append("the leashed go on working outside it")
    if a["stranded"]:
        why.append(f"{len(a['stranded'])} leashed stood outside with no way in for a day")
    if a["dig_share"] == 0:
        why.append("no digging was done while some was wanted")
    if not a["haul_share"]:
        why.append("no hauling was seen")
    if _n(a["call_ms"]) > rule["ms_max"]:
        why.append(f"the call took {a['call_ms']} ms")
    if why:
        return "fail", [*why, *words]
    return "pass", ["work outside is left, nobody stranded" + ("" if a["dig_share"] is not None else "; no digging was asked for: not tested"), *words]


KINDS = {"own_order": _own_order, "do_now": _do_now, "shop_front": _first_place, "irritation": _irritation, "birds": _birds, "leash": _leash}


# --- the result -----------------------------------------------------------------------------------------------

def tell(out: dict, tr) -> None:
    """The answer and the numbers into the result; for one without an overseer, its own days."""
    kind = tr.rule["kind"]
    if kind not in KINDS:
        return
    o = _facts(tr)
    answer = {"own_order": lambda: own_answer(o)[0], "do_now": lambda: donow_answer(o), "shop_front": lambda: place_answer(o), "irritation": lambda: irritation_answer(o),
              "birds": lambda: birds_answer(tr), "leash": lambda: leash_answer(o)}[kind]()
    out["orders"] = {"answer": answer, "facts": o}
    if tr.sc.get("solo") and _n(o.get("ran")):
        # (the date was moved by hand: the next estimate would take its year for a year played)
        out["game_days"] = round(_n(o["ran"]) / DAY, 2)


# --- for brain/scenario_fake.py --------------------------------------------------------------------------------

def fake_script(name: str, play: str) -> dict:
    return {"orders_play": play, "place": True, "die": []}


def fake_stage(name: str) -> dict | None:
    return None if name == "birds" else {"ok": True, "units": [], "what": name}


def fake(name: str, how: str, days: float, staged: list) -> dict | None:
    """What the game would have measured `days` after the staging of a made-up run."""
    if days < 0:
        return None
    t, done = int(days * DAY), days >= 1.5
    if how == "void" and name in ("own_order", "do_now", "shop_front", "irritation"):
        return {"ran": t, "error": "a made-up error", "done": True}
    if name == "own_order":
        side = "own" if how == "pass" else "squad"
        read = {"side": side, "others": {"own": 0, "squad": 4, "none": 0}}
        return {"ran": t, "done": done, "rounds": [{"own": x, "reads": [read, read] if done else []} for x in ("east", "west")]}
    if name == "do_now":
        return {"ran": t, "done": done, "rounds": [{"flagged": i % 2 == 0, "took": LAST if how == "pass" and i % 2 == 0 else "near 1",
                                                    "others": i % 2, "ticks": 40} for i in range(10 if done else 1)]}
    if name == "shop_front":
        return {"ran": t, "done": done, "rounds": [
            {"arm": k, "took": LAST if how == "pass" and k != "plain" else "near 1", "posted": {"near 1": True, "far 1": True}}
            for _ in range(4 if done else 1) for k in PLACE_ARMS]}
    if name == "irritation":
        up = 100 if how == "pass" else 0
        rows = [{"ticks": 300 * (i + 1), "before": 500, "after": 500 + up, k: 1} for i, k in enumerate(ACTS)]
        return {"ran": t, "done": done, "acts_over": done, "start": 500, "rows": rows if done else rows[:1],
                "newyear": {"before": 800, "after": 300} if done else None}
    if name == "birds":
        if how == "void":
            return {"ran": t, "error": "a made-up error", "done": True}
        return {"ran": t, "ticks": t, "up": max(0, t - 200), "alarm": [{"ticks": 10, "on": False, "alive": 6}, *([{"ticks": 200, "on": True, "alive": 6}] if how == "pass" else [])],
                "squads": {"7": {"from": 300, "ticks": t, "weapons": {"melee": 6}}}, "hits": {"melee_air": 0, "ranged_air": 3},
                "last_alive": t, "alive": 6, "danger": 50, "danger_why": "one within 30", "flock": staged, "closest": 1, "bitten": [], "birds": {str(i): "about" for i in staged}}
    if how == "void":
        return {"ran": t, "error": "a made-up error", "done": True}
    looks = t // 100
    if how == "fail":
        return {"ran": t, "looks": looks, "on": 0, "off": 0, "failed": "the burrow command failed"}
    return {"ran": t, "looks": looks, "on": looks, "off": 0, "on_at": 0, "members": 60, "member_looks": 60 * looks, "worked_out": 1,
            "dig_looks": looks, "dig_wanted": looks, "haul_looks": looks, "dug": 900, "dug_on": 700, "calls": 3, "ms_max": 40}
