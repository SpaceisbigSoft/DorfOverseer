"""(0.112, 4.3 and 4.2) What a mission came to: the fallen, the finds, the goal reached or not, what the peoples
think of the fort since; and what is learned from it.

Four forts, six years each, 74 missions home: every one was told as "came back", its report's title and a number of
items. Nobody counted the soldiers who didn't, a demand for tribute would have been told as "spoils", and that the
raids of 252 fell on a people whose caravans came every summer stood in no line.

  outcomes (missions_outcomes_on)
    * set_out()    the squads' strength and every people's standing written down when a mission leaves;
    * came_home()  DF's own report of this mission (the one whose title names the site, not simply the last: the
                   messenger comes home in between) read: the fallen, the tribute, the captives freed, the livestock;
    * note_watch() news travels: for WATCH_DAYS after the return each people's standing, and the trade feeling of the
                   people gone to, are told when they change; what changed is told as "since", never as "because";
    * hard sites   a mission that lost a quarter of its soldiers (two at least): that site rests a year, and the next
                   time half as many again are asked for each such mission. A rescue is not made to wait, only stronger;
    * nothing won  tribute refused, an artifact not brought: that goal at that site rests a year;
    * soured       a people that thinks worse of the fort since: no peaceful errand of the squads to it for a year.
  strength (missions_need_on)
    * a rescue, an artifact or an exploration is judged by who lives there, as a raid is: the least strong squad that
      clearly beats them, more squads if one doesn't, nobody if all of them don't.

The book: memory.missions_seen["outcomes"] = {hard: {site: [n, tick]}, empty: {"goal:site": tick}, sour: {civ: tick},
watch: [...], late: [...], dead: n}. Read only while planning.
"""

from __future__ import annotations

from digest import _d, _l, game_text
from planner_core import TICKS_PER_DAY, TICKS_PER_YEAR, abs_tick
from planner_messenger import on
from util import int_or_none as _int

__all__ = ["set_out", "came_home", "note_watch", "note_late", "need_of", "beats", "rests", "need_factor", "report_of", "WATCH_DAYS"]

WATCH_DAYS = 112                      # so long after a mission's return a change of standing is told as "since" it
WATCH_MAX = 6
LATE_DAYS = 14                        # (0.118v) a soldier not on the map so long after his mission ended is lost
REST_DAYS = 336                       # a site that cost dear, a goal that brought nothing, a people soured
HARD_YEARS = 3                        # ...and how long a dear one counts in what the next must be able to beat
KEEP = 60
HOSTILE = ("TotalWar", "Skirmishing")
PEACEFUL = ("explore", "recover_artifact")
GOAL_TITLES = {"explore": "Explore", "raid": "Raid", "pillage": "Pillage", "tribute": "tribute", "rescue": "Rescue",
               "recover_artifact": "Recover", "conquer": "", "make_contact": "contact", "improve_trade": "Improve trade",
               "open_trade": "Open trade", "request_peace": "peace"}


def book(memory, create: bool = False) -> dict:
    ms = getattr(memory, "missions_seen", None) if memory is not None else None
    if not isinstance(ms, dict):
        return {}
    b = ms.get("outcomes")
    if not isinstance(b, dict):
        if not create:
            return {}
        b = ms["outcomes"] = {}
    if create:
        for k in ("hard", "empty", "sour"):
            if not isinstance(b.get(k), dict):
                b[k] = {}
        if not isinstance(b.get("watch"), list):
            b["watch"] = []
    return b


# --- how strong ------------------------------------------------------------------------------------------------

def _row(s: dict, sid) -> dict:
    return next((_d(r) for r in _l(_d(_d(s.get("missions")).get("raid_sites")).get("rows")) if _d(r).get("site_id") == sid), {})


def need_factor(s: dict, site_id, memory, cfg=None) -> float:
    """What a site must be beaten by, more for each mission it cost dear: 1, 1.5, 2, 2.5 at most."""
    h = _l(_d(book(memory).get("hard")).get(str(site_id)))
    if not on("missions_outcomes_on", cfg) or len(h) != 2 or not 0 <= abs_tick(s) - h[1] < HARD_YEARS * TICKS_PER_YEAR:
        return 1.0
    return 1.0 + 0.5 * min(3, h[0])


def need_of(s: dict, t: dict, cfg: dict, memory=None) -> float | None:
    """The strength an errand must clearly beat, in the raids' measure; None: how many live there isn't known, or nobody does (a ruin)."""
    if not on("missions_need_on", cfg):
        return None
    from planner_raids import site_strength
    r = _row(s, t.get("site_id"))
    pop = _int(t.get("pop")) or _int(r.get("pop"))
    dear = need_factor(s, t.get("site_id"), memory, cfg)
    if not pop and (t.get("goal") != "rescue" or dear <= 1):      # (all go for a citizen, once; not again as weak)
        return None
    return site_strength({"pop": pop, "type": t.get("type") or r.get("type")}, cfg) * dear


def beats(s: dict, t: dict, squads: list, cfg: dict, memory=None) -> bool:
    """Whether these squads clearly beat whoever lives there; True when it isn't asked or isn't known."""
    need = need_of(s, t, cfg, memory)
    if need is None:
        return True
    from planner_missions_party import _power, party
    if not on("missions_party_on", cfg):          # (all of them go then: party() judges nothing)
        return sum(_power(q) for q in squads) >= need * float(cfg.get("raid_ratio", 2.0))
    return bool(party(s, cfg, {**t, "need": need}, squads, memory))


# --- what is learned (read while planning) ----------------------------------------------------------------------

def rests(s: dict, t: dict, memory, cfg: dict) -> bool:
    """By what came of the last ones, this target is not to be gone to now."""
    if not on("missions_outcomes_on", cfg):
        return False
    b, now, goal = book(memory), abs_tick(s), t.get("goal")

    def fresh(at) -> bool:
        return _int(at) is not None and 0 <= now - at < REST_DAYS * TICKS_PER_DAY
    h = _l(_d(b.get("hard")).get(str(t.get("site_id"))))
    if goal != "rescue" and len(h) == 2 and fresh(h[1]):
        return True
    if fresh(_d(b.get("empty")).get(f"{goal}:{t.get('site_id')}")):
        return True
    return goal in PEACEFUL and fresh(_d(b.get("sour")).get(str(t.get("civ_id"))))


# --- out ----------------------------------------------------------------------------------------------------------

def standings(s: dict) -> dict:
    """civ id (as text) -> DF's word for how it stands to the fort: the known civs, and the owners of the sites in reach."""
    out = {}
    for r in _l(_d(_d(s.get("missions")).get("raid_sites")).get("rows")):
        r = _d(r)
        if _int(r.get("civ_id")) is not None and isinstance(r.get("relation"), str) and r["relation"] != "unknown":
            out[str(r["civ_id"])] = r["relation"]
    for c in _l(_d(s.get("world")).get("civs")):
        c = _d(c)
        if _int(c.get("id")) is not None and isinstance(c.get("relation"), str) and c["relation"] != "unknown":
            out[str(c["id"])] = c["relation"]
    return out


def _names(s: dict) -> dict:
    out = {str(_d(r).get("civ_id")): _d(r).get("civ") for r in _l(_d(_d(s.get("missions")).get("raid_sites")).get("rows"))}
    out.update({str(_d(c).get("id")): _d(c).get("name") for c in _l(_d(s.get("world")).get("civs"))})
    return out


def _civ_at(s: dict, sid) -> int | None:
    n = _int(_row(s, sid).get("civ_id"))
    if n is not None:
        return n
    ms = _d(s.get("missions"))
    for x in _l(_d(ms.get("sites")).get("nearest")):
        if _d(x).get("id") == sid:
            return _int(x.get("owner_civ"))
    return next((_int(_d(t).get("civ_id")) for t in _l(ms.get("targets")) if _d(t).get("site_id") == sid), None)


def _feel(memory, civ):
    return (_l(_d(_d(_d(getattr(memory, "ext", None)).get("tradewide")).get("feel")).get(str(civ))) or [None])[0]


def set_out(s: dict, memory, t: dict, squads, cfg=None) -> None:
    """The followed mission `t` (memory's own row) told who went and how the peoples stood."""
    if not on("missions_outcomes_on", cfg):
        return
    rows = {_d(q).get("id"): _d(q) for q in _l(_d(s.get("missions")).get("squads"))}
    # (the bridge counts nobody as `gone` in a squad with a controller: how many were, before it had one)
    before = _d(book(memory).get("off_map"))
    t["gone"] = {str(i): before[str(i)] for i in squads or [] if _int(before.get(str(i))) is not None}
    t["men"] = {str(i): (_int(_d(rows.get(i)).get("members")) or 0) - (t["gone"].get(str(i)) or _int(_d(rows.get(i)).get("gone")) or 0)
                for i in squads or []}
    civ = _civ_at(s, t.get("site_id"))
    if civ is not None:
        t["civ"], t["feel"] = civ, _feel(memory, civ)
    t["stand"] = standings(s)


def note_gone(s: dict, memory, cfg=None) -> None:
    """How many of each squad at home are on its roll but gone from the map, for the next mission's count."""
    if on("missions_outcomes_on", cfg) and memory is not None:
        old = _d(book(memory).get("off_map"))
        rows = [_d(q) for q in _l(_d(s.get("missions")).get("squads"))]
        book(memory, True)["off_map"] = {str(q["id"]): old.get(str(q["id"])) if _int(q.get("controller")) is not None else _int(q.get("gone")) or 0
                                         for q in rows if q.get("id") is not None}


# --- home ---------------------------------------------------------------------------------------------------------

def report_of(s: dict, goal: str, site, since=None) -> dict:
    """DF's report of the mission to this site: of the last few the newest whose title names it (the bridge's
    `recent`; an older bridge's `last`, if it does). `since`: how many reports there were as it left: those are others'."""
    r = _d(_d(s.get("missions")).get("reports"))
    name = str(site or "").strip('"').lower()
    rows = [_d(x) for x in _l(r.get("recent"))] or [_d(r.get("last"))]
    if _int(since) is not None and _int(r.get("n")) is not None:
        rows = rows[:max(0, r["n"] - since)]
    hits = [x for x in rows if name and name in str(x.get("title") or "").lower()]
    word = GOAL_TITLES.get(goal, "").lower()
    return next((x for x in hits if word and word in str(x.get("title")).lower()), hits[0] if hits else {})


def _missing(s: dict, was: dict) -> int:
    """How many more of these squads are on the roll but nowhere on the map than before they left (`was`); a squad out again counts none."""
    rows = {str(_d(q).get("id")): _d(q) for q in _l(_d(s.get("missions")).get("squads"))}
    return sum(max(0, (_int(rows[k].get("gone")) or 0) - (_int(g) or 0)) for k, g in was.items()
               if k in rows and _int(rows[k].get("controller")) is None)


def _roll(s: dict, ids) -> dict:
    rows = {str(_d(q).get("id")): _int(_d(q).get("members")) or 0 for q in _l(_d(s.get("missions")).get("squads"))}
    return {str(k): rows[str(k)] for k in ids if str(k) in rows}


def _lost(s: dict, t: dict, rep: dict) -> tuple:
    """(the fallen, those off the squads' roll, those on it but not on the map yet). The fallen: DF's own count, or how many
    fewer the squads are (their empty places are not filled while away). (0.118v) Who isn't on the map yet is no loss: DF ends
    the mission days before its soldiers have walked in (24 to 27 Dec: 14 of 53 missions told as "9 of 10 did not come home" and the like,
    DF's report without one dead, the squad whole in the next state): note_late looks again."""
    n = _int(rep.get("dead"))
    men, was = _d(t.get("men")), _d(t.get("gone"))
    if not men:
        return (n if n else None), 0, 0
    rows = {str(_d(q).get("id")): _d(q) for q in _l(_d(s.get("missions")).get("squads"))}
    off = sum(max(0, m + (_int(was.get(k)) or 0) - (_int(rows[k].get("members")) or 0))
              for k, m in men.items() if k in rows and isinstance(m, int))
    late = _missing(s, {k: was.get(k) for k in men})
    if n == 0 and not rep.get("full"):      # DF's report says nobody fell: one out of the squad since is no loss
        return 0, 0, late                   # (a list of events that is full may have left out the last deaths)
    lost = max(n or 0, off)
    return lost, off, max(0, off + late - lost)     # (one of the fallen may still stand on the roll)


def _dear(b: dict, sid, goal, lost: int, went: int, now: int) -> list:
    """A mission that cost a quarter of its soldiers, two at least: its site booked; the words for it."""
    if lost < max(2, went / 4):
        return []
    h = _l(_d(b["hard"]).get(str(sid)))
    n = h[0] if len(h) == 2 and 0 <= now - h[1] < HARD_YEARS * TICKS_PER_YEAR else 0
    b["hard"][str(sid)] = [n + 1, now]
    return ["too dear: the site is left alone for a year, and more are sent if ever again" if goal != "rescue"
            else "too dear: more are sent the next time"]


def note_late(s: dict, memory, cfg=None) -> list:
    """[(line, journal entry)]: those not on the map as their mission ended looked for again: all in, nothing is said;
    not in LATE_DAYS after, they are lost."""
    rows = [x for x in _l(book(memory).get("late")) if isinstance(x, dict)]
    if not on("missions_outcomes_on", cfg) or not rows:
        return []
    b, now, keep, out = book(memory, True), abs_tick(s), [], []
    for x in rows:
        still = _missing(s, _d(x.get("gone")))
        if _d(x.get("roll")):            # (DF's list was full, or none came: a late one struck off the roll since is no man come home)
            now_on = _roll(s, x["roll"])
            struck = sum(max(0, n - now_on[k]) for k, n in x["roll"].items() if k in now_on)
            still += min(struck, max(0, (_int(x.get("late")) or 0) - still))
        lost, told = max(x["lost"], x["off"] + still), x["lost"]
        if lost <= told or now < x["since"]:
            continue
        if now - x["since"] < LATE_DAYS * TICKS_PER_DAY:
            keep.append(x)
            continue
        from planner_missions_base import MISSION_WORDS
        b["dead"] = (_int(b.get("dead")) or 0) + lost - told
        words = [f"{lost} of the {x['went']} sent to {MISSION_WORDS.get(x['goal'], x['goal'])}"
                 + (f" {x['site']}" if x.get("site") else "") + " never came home"]
        if told < max(2, x["went"] / 4):
            words += _dear(b, x["site_id"], x["goal"], lost, x["went"], now)
        out.append(("; ".join(words), {"event": "missing", "goal": x["goal"], "site": x.get("site"), "site_id": x["site_id"],
                                       "went": x["went"], "lost": lost}))
    b["late"] = keep
    return out


def _watch(b: dict, t: dict, now: int) -> None:
    if isinstance(t.get("stand"), dict):
        b["watch"].append({"goal": t.get("goal"), "site": t.get("site"), "civ": t.get("civ"), "stand": t["stand"],
                           "feel": t.get("feel"), "since": now})
        del b["watch"][:-WATCH_MAX]


# what DF's own events say of an envoy's errand
SAID = (("WAR_PEACE_ACCEPTED", "peace made"), ("WAR_PEACE_REJECTED", "the peace refused"), ("TOPICAGREEMENT_REJECTED", "they said no"),
        ("DIPLOMAT_LOST", "the envoy was lost"), ("TOPICAGREEMENT_MADE", "they agreed"), ("TOPICAGREEMENT_CONCLUDED", "it is agreed"))


def envoy_home(s: dict, memory, t: dict, e: dict, cfg=None) -> list:
    """The messenger's errand over: what DF's report says of it, and the peoples' standing watched from here on."""
    if not on("missions_outcomes_on", cfg) or memory is None:
        return []
    ev = _d(report_of(s, t.get("goal"), t.get("site"), t.get("reports")).get("events"))
    words = [w for k, w in SAID if ev.get(k)][:1]
    if ev:
        e["events"] = {game_text(str(k), 40): v for k, v in list(ev.items())[:10]}
    if words:
        e["outcome"] = words[0]
    _watch(book(memory, True), t, abs_tick(s))
    return words


def came_home(s: dict, memory, t: dict, e: dict, cfg=None) -> list:
    """The words for what came of it; the journal's entry `e` filled; what is learned booked."""
    if not on("missions_outcomes_on", cfg):
        return []
    b, now = book(memory, True), abs_tick(s)
    goal, sid = t.get("goal"), t.get("site_id")
    rep = report_of(s, goal, t.get("site"), t.get("reports"))
    ev, words = _d(rep.get("events")), []
    sp = _d(_d(_d(s.get("missions")).get("spoils")).get("last"))
    went = sum(v for v in _d(t.get("men")).values() if isinstance(v, int))
    lost, off, late = _lost(s, t, rep)
    if lost is not None and went:
        e["went"], e["lost"] = went, lost
        words.append(f"{lost} of {went} did not come home" if lost else "all of them home" if not late else "nobody known to have fallen")
        if late:
            e["late"] = late
            words.append(f"{late} not on the map yet")
            b.setdefault("late", []).append({"goal": goal, "site": t.get("site"), "site_id": sid, "went": went, "lost": lost, "off": off,
                                             "gone": {k: _int(_d(t.get("gone")).get(k)) or 0 for k in _d(t.get("men"))}, "since": now,
                                             **({"late": late, "roll": _roll(s, _d(t.get("men")))}
                                                if _int(rep.get("dead")) is None or rep.get("full") else {})})
            del b["late"][:-WATCH_MAX]
        if lost:
            b["dead"] = (_int(b.get("dead")) or 0) + lost
        words += _dear(b, sid, goal, lost, went, now)
    if ev:
        e["events"] = {game_text(str(k), 40): v for k, v in list(ev.items())[:10]}
    if ev.get("HF_FREED"):
        words.append(f"{ev['HF_FREED']} captive(s) freed")
    if e.get("spoils") and _int(sp.get("livestock")):
        e["spoils"]["livestock"] = sp["livestock"]
        words.append(f"{sp['livestock']} head of livestock driven home")
    if goal == "tribute":
        if ev.get("WAR_SITE_TRIBUTE_FORCED") or ev.get("SITE_SURRENDERED") or _d(e.get("spoils")).get("kind") == "tribute":
            e["outcome"] = "tribute"
            words.append("they pay tribute")
        elif rep and not e.get("spoils"):          # (DF's report is there, and nothing of a tribute in it)
            e["outcome"] = "refused"
            words.append("no tribute came of it")
            b["empty"][f"tribute:{sid}"] = now
    if goal == "recover_artifact" and e.get("outcome") == "not recovered":
        b["empty"][f"{goal}:{sid}"] = now
    if goal == "rescue" and e.get("outcome") == "held":
        f = _d(_d(getattr(memory, "missions_seen", None)).get("turns")).get("failed")
        if isinstance(f, dict) and _int(t.get("hf_id")) is not None:       # behind the others, and its rest (planner_errands)
            old = _l(f.get(f"rescue:{t['hf_id']}"))
            f[f"rescue:{t['hf_id']}"] = [(old[0] if len(old) == 2 else 0) + 1, now]
    _watch(b, t, now)
    for k in ("hard", "empty", "sour"):
        d = b[k]
        for x in sorted(d, key=lambda x: d[x][1] if isinstance(d[x], list) else d[x])[:max(0, len(d) - KEEP)]:
            del d[x]
    return words


# --- how they feel since ------------------------------------------------------------------------------------------

def _worse(a: str, b: str) -> bool | None:
    """From standing a to b: True worse, False better, None neither."""
    def r(x):
        return 0 if x == "TotalWar" else 1 if x == "Skirmishing" else 2 if x == "NoContact" else 3
    return None if r(a) == r(b) else r(b) < r(a)


# (0.118) DF's own names of a standing stood in the fort's story: "The Saturnine Kingdom: Peace now, NoContact before"
STAND = {"NoContact": "no contact", "TotalWar": "at war with us", "Skirmishing": "skirmishing with us", "Peace": "at peace with us", "Alliance": "our ally", "unknown": "nothing known"}


def note_watch(s: dict, memory, cfg=None) -> list:
    """[(line, journal entry)]: each change of a people's standing, and of the trade feeling of the people gone to,
    since the last mission home; told once, under the newest mission it can follow from."""
    if not on("missions_outcomes_on", cfg):
        return []
    b = book(memory)
    w = [x for x in _l(b.get("watch")) if isinstance(x, dict)]
    if not w:
        return []
    from planner_missions_base import MISSION_WORDS
    from planner_trade_wide import rank
    now, cur, names, out = abs_tick(s), standings(s), _names(s), []
    keep = []
    told: set = set()
    ms = _d(getattr(memory, "missions_seen", None))
    outs = [t for k in ("out", "trips") for t in _d(ms.get(k)).values() if isinstance(t, dict)]
    if "world" in _d(s.get("_errors")) or "missions" in _d(s.get("_errors")):
        return []
    for x in reversed(w):                             # the newest first
        days = (now - (_int(x.get("since")) or 0)) // TICKS_PER_DAY
        if not 0 <= days < WATCH_DAYS:
            continue
        keep.append(x)
        after = (f"since the fort's mission to {MISSION_WORDS.get(x.get('goal'), str(x.get('goal')).replace('_', ' '))}"
                 + (f" {x['site']}" if x.get("site") else "") + f" (home {days} day(s) ago)")
        stand = _d(x.get("stand"))
        for civ, a in list(stand.items()):
            if civ not in cur or cur[civ] == a:
                continue
            stand[civ] = cur[civ]
            if ("r", civ) in told:
                continue
            told.add(("r", civ))
            bad = _worse(a, cur[civ])
            who = game_text(names.get(civ) or f"civ {civ}", 40)
            # (0.119) squads out at that very people come first ("at war with us now, since ... ask for more trade Aquaowl", while they
            # raided its Braveknives), and told once: a mission still out set off with the old standing and told it again as it came home
            y = max((t for t in outs if str(t.get("civ")) == civ), key=lambda t: _int(t.get("since")) or 0, default=None)
            for t in outs:
                if civ in _d(t.get("stand")):
                    t["stand"][civ] = cur[civ]
            if bad and civ in (str(x.get("civ")), str(_d(y).get("civ"))):
                b.setdefault("sour", {})[civ] = now
            g, when = y or x, after
            if y:
                goal = y.get("goal") or "make_contact"
                when = (f"while the fort's mission to {MISSION_WORDS.get(goal, str(goal).replace('_', ' '))}"
                        + (f" {y['site']}" if y.get("site") else "") + " is out")
            out.append((f"{who}: {STAND.get(cur[civ], cur[civ])} now, {STAND.get(a, a)} before, {when}" + (" (worse)" if bad else " (better)" if bad is False else ""),
                        {"event": "feelings", "goal": g.get("goal"), "site": g.get("site"), "civ": _int(civ) if _int(civ) is not None else civ,
                         "name": who, "before": a, "now": cur[civ], "days": days if not y else max(0, now - (_int(y.get("since")) or now)) // TICKS_PER_DAY,
                         **({"out": True} if y else {})}))
        f = _feel(memory, x.get("civ")) if x.get("civ") is not None else None
        if f and f != x.get("feel"):
            a, x["feel"] = x.get("feel"), f
            if ("f", x["civ"]) not in told:
                told.add(("f", x["civ"]))
                ra, rb = rank(a), rank(f)
                bad = None if ra is None or rb is None or ra == rb else rb < ra
                if bad:
                    b.setdefault("sour", {})[str(x["civ"])] = now
                who = game_text(names.get(str(x["civ"])) or f"civ {x['civ']}", 40)
                out.append((f"{who}: their word on trade with the fort is {game_text(f, 30)} now"
                            + (f", {game_text(a, 30)} before" if a else "") + f", {after}",
                            {"event": "feelings", "goal": x.get("goal"), "site": x.get("site"), "civ": x["civ"], "name": who,
                             "trade_before": a, "trade_now": f, "days": days}))
    b["watch"] = keep[::-1]
    return out
