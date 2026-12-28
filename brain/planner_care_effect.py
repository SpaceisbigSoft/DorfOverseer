"""(0.110 6.1) The care for needs, judged by the need itself.

Night of 24 Dec: `needs_trinkets` ran 1,877 times in four forts, `recreation` 781 times, every answer "ok", and
badly missing friends were 56 of 93 all the same; nothing ever compared the need before and after. Here each such
action opens one entry (the need's share before), judged 28 days later (56 for a new place): helped, none, hurt,
or met (there was nothing to better). Two in a row that did not help and the action rests a season, then is
tried again. Judged on the group it serves: the recreation burrow holds civilians, a squad's rest soldiers.

The book is memory.ext["health"]["care"]: {now, heads, open, last, tally, rest, wants}. Pure but for that dict."""

from __future__ import annotations

from digest import _d, _l
from util import int_or_none as _num

DAY = 1200
STEP = 3.0                     # points of the citizens (or soldiers) that count as a change...
STEP_REL = 0.1                 # ...and this share of what it was
REST_DAYS = 84
NEW_PLACE = {"tavern": "MakeMerry", "temple": "PrayOrMeditate", "library": "LearnSomething"}
# action type -> (need, whom, days, may it be rested)
KINDS = {
    "give_trinkets": ("AcquireObject", "all", 28, True),
    "recreation": ("BeWithFriends", "civilians", 28, True),
    "recreation_soldiers": ("BeWithFriends", "soldiers", 28, False),      # (0.111) its places for squads off duty, apart
    "social_places": ("BeWithFriends", "all", 28, True),
    "idle_crafting": ("CraftObject", "civilians", 28, False),
    "lavish": ("EatGoodMeal", "all", 28, False),
    "squad_rest": ("PrayOrMeditate", "soldiers", 28, False),
    **{"new_" + k: (need, "all", 56, False) for k, need in NEW_PLACE.items()},
}


# the rule the rest is for, where others use the same action for a reason of their own (stress_care: one dwarf breaking down)
ONLY = {"give_trinkets": "needs_trinkets"}


def kind_of(a: dict) -> str | None:
    t = a.get("type")
    if a.get("release") or t == "idle_crafting" and a.get("shops"):      # (0.118y: the brake on it is no care)
        return None
    if t == "work_order":
        return "lavish" if a.get("recipe") == "prepare_lavish_meal" else None
    if t == "squad_routine":
        return "squad_rest" if str(a.get("routine") or "").lower() in ("ready", "off duty") else None
    if t == "start_project":
        return "new_" + a["kind"] if a.get("kind") in NEW_PLACE else None
    return t if t in KINDS else None


def share(s: dict, need: str, whom: str) -> float | None:
    """How many of a hundred of the group miss it badly; None when not read."""
    if "needs" in _d(s.get("_errors")):
        return None
    row, dw = _d(_d(_d(s.get("needs")).get("needs")).get(need)), _d(s.get("dwarves"))
    n, total, sol = _num(row.get("badly")), _num(dw.get("total")), _num(dw.get("in_squads")) or 0
    if n is None or not total:
        return None
    ns = _num(row.get("badly_soldiers")) or 0
    n, base = (n, total) if whom == "all" else (ns, sol) if whom == "soldiers" else (n - ns, total - sol)
    return round(100.0 * max(0, n) / base, 1) if base > 0 else None


def heads(s: dict) -> dict:
    """(0.111) How many miss each, by the same keys as `readings`. Game 1, 25 Dec: "recreation helped, 51.5% to 38.3% of the
    civilians" was 17 heads before and 18 after: soldiers sent home had made the group larger."""
    out = {}
    for need, whom, _days, _r in KINDS.values():
        row = _d(_d(_d(s.get("needs")).get("needs")).get(need))
        n, ns = _num(row.get("badly")), _num(row.get("badly_soldiers")) or 0
        if n is not None:
            out[f"{need}/{whom}"] = max(0, n if whom == "all" else ns if whom == "soldiers" else n - ns)
    return out


def readings(s: dict) -> dict:
    out = {}
    for need, whom, _days, _r in KINDS.values():
        v = share(s, need, whom)
        if v is not None:
            out[f"{need}/{whom}"] = v
    return out


def verdict(before: float, after: float) -> str:
    if before < STEP and after < STEP:
        return "met"
    step = max(STEP, STEP_REL * before)
    return "helped" if before - after >= step else "hurt" if after - before >= step else "none"


def opened(book: dict, a: dict, now: int, rule: str | None = None, reply: dict | None = None) -> bool:
    """After an action answered ok: its entry, one at a time for each kind. One done for a single dwarf (ONLY) is no
    trial of the fort's share: it would rest the general giving. (0.111) With the bridge's `reply`, a round of the
    recreation burrow that let nobody in is no trial either, and its soldiers are judged apart from its civilians."""
    kind = kind_of(a)
    if not kind or rule and rule != ONLY.get(kind, rule):
        return False
    kinds = [kind]
    added = _d(reply).get("added")
    if kind == "recreation" and (_d(reply).get("unchanged") or isinstance(added, (list, dict))):
        names = [str(x) for x in _l(added)]
        sol = sum("(soldier off duty)" in x for x in names)
        # (0.116) one in for his low spirits is no trial of the need for friends (game 6: two such were judged by it, and
        # the burrow was shut to the very unhappy for a season)
        lonely = sum(x.endswith(("(for friends)", "(a friend of one inside)")) or " (a friend of " in x for x in names)
        kinds = (["recreation"] if lonely else []) + (["recreation_soldiers"] if sol else [])
    done = False
    for kind in kinds:
        need, whom, _days, _r = KINDS[kind]
        was, n = (_d(book.get(k)).get(f"{need}/{whom}") for k in ("now", "heads"))
        if was is None or kind in _d(book.get("open")):
            continue
        book.setdefault("open", {})[kind] = {"at": now, "was": was, **({} if n is None else {"n": n})}
        done = True
    return done


def judge(book: dict, s: dict, now: int) -> list[dict]:
    """The readings renewed, the due entries judged. Returns the verdicts."""
    book["now"], book["heads"], done = readings(s), heads(s), []
    for kind, e in list(_d(book.get("open")).items()):
        if kind not in KINDS or not isinstance(e, dict) or (_num(e.get("at")) or 0) > now:
            del book["open"][kind]            # (an older save loaded: it never happened)
            continue
        need, whom, days, may = KINDS[kind]
        is_ = book["now"].get(f"{need}/{whom}")
        if now - e["at"] < days * DAY or is_ is None:
            continue
        del book["open"][kind]
        v, n, m = verdict(e["was"], is_), _num(e.get("n")), book["heads"].get(f"{need}/{whom}")
        if n is not None and m is not None and (v == "helped" and m >= n or v == "hurt" and m <= n):
            v = "none"                        # (0.111) the group grew or shrank, not the need
        t = book.setdefault("tally", {}).setdefault(kind, {})
        t[v] = t.get(v, 0) + 1
        last = (_l(_d(book.get("last")).get(kind)) + [v])[-2:]
        book.setdefault("last", {})[kind] = last
        row = {"kind": "care", "what": kind, "need": need, "whom": whom, "before": e["was"], "after": is_, "days": (now - e["at"]) // DAY,
               "verdict": v, **({} if n is None or m is None else {"heads": [n, m]})}
        if may and len(last) == 2 and set(last) <= {"none", "hurt"}:        # ("met": nothing to better, no failure)
            book.setdefault("rest", {})[kind] = now + REST_DAYS * DAY
            book["last"][kind] = []           # after the rest it has two tries again
            row["rests_days"] = REST_DAYS
        done.append(row)
    book["rest"] = {k: t for k, t in _d(book.get("rest")).items() if isinstance(t, int) and now < t <= now + REST_DAYS * DAY}
    # things to own: wanted from 3 badly or a tenth distracted, until none is badly and a twentieth distracted
    row, total = _d(_d(_d(s.get("needs")).get("needs")).get("AcquireObject")), _num(_d(s.get("dwarves")).get("total")) or 0
    bad, some = _num(row.get("badly")), _num(row.get("distracted")) or 0
    if bad is not None and total:
        if bad >= 3 or some >= 0.1 * total:
            book["wants"] = True
        elif bad == 0 and some <= 0.05 * total:
            book["wants"] = False
    return done


def held(book: dict, p, now: int) -> str:
    """Why a proposal is left out ("" when it goes)."""
    a = _d(getattr(p, "action", None))
    kind = kind_of(a)
    if kind == "give_trinkets" and p.rule == "needs_trinkets" and book.get("wants") is False:
        return "nobody badly wants something to own"
    till = _d(book.get("rest")).get(kind) if kind and p.rule == ONLY.get(kind, p.rule) else None
    if isinstance(till, int) and now < till:
        need, whom, _d1, _r = KINDS[kind]
        return f"twice it changed nothing for {need} ({whom}): it rests {-(-(till - now) // DAY)} days more"
    return ""


def without_friends(s: dict, a: dict) -> dict | None:
    """(0.116) What is left of the recreation burrow while its friends' places rest: the place of a miserable civilian,
    whom a stay does help (planner_people_effect: 50,000 and up, -5,820 in a season against -620 at work; below that it
    is no better than work), and the soldiers' places, judged apart. None: nobody is left to ask it for."""
    from planner_killers import held_killer_ids
    held_ids = held_killer_ids(s)
    low = [x for x in _l(_d(s.get("needs")).get("stressed")) if isinstance(x, dict) and x.get("stress") == "miserable"
           and not x.get("squad") and not x.get("child") and x.get("id") not in held_ids]
    if a.get("type") != "recreation" or a.get("release") or not low and not a.get("soldiers"):
        return None
    return {k: v for k, v in a.items() if k not in ("friends", "friend_days", *(() if a.get("soldiers") else ("circle",)))}


def words(book: dict) -> str:
    out = []
    for kind, t in sorted(_d(book.get("tally")).items()):
        out.append(f"{kind.replace('_', ' ')} " + ", ".join(f"{v} {n}" for v, n in sorted(_d(t).items())))
    return "; ".join(out)
