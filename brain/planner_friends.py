"""(0.113) Friends, and the captain nobody could send home.

What the evidence says (B alone, 279 days of 0.111, and thirty season reports of A, B, C and F):
  * "badly misses friends" stood still, 50 of 99 dwarves in summer and 54 in spring. The "65 to 85" of the 0.112 reading is the
    milder count (`distracted`).
  * It is not what makes them unhappy: in those months the unhappy fell from 15% to 6%, and a fort of 13 with 8 who badly
    miss friends had not one unhappy. An unmet need says "boredom", with a stress of about 1.
  * Nobody has time: 0 to 4 grown civilians idle at a look, in every report from the first season on. DF lets two dwarves talk
    only while both are idle and side by side. 23 citizens of 99 had talked with somebody in a month of summer, 13 in winter.
  * The recreation burrow gave none of it: of 638 places for the lonely and for soldiers off duty, seven games together, 20 ended with the need met. It took whoever missed
    friends most, not friends of each other, into a whole tavern and temple; who left for a meal was barred for 28 days.

So: `table`, the burrow's places filled by who knows whom, in a corner of the tavern (lua/ai-feat-friends.lua), the same circle
asked together again (players and the wiki: only neighbours talk, some thirty talks make a friend), each stay judged; and the friends' places given up when fewer than one in ten of the judged stays met the need.
`captain`: a squad's leader was refused every cure (out of the squad, lighter days, the burrow: all bar a leader). The best
of his soldiers takes the office, then he goes home.

ext["friends"] = {"ask": {id: tick first asked}, "tried": {id: tick last refused}, "sent": tick, "said": tick of the last week told, "say": [...]}"""

from __future__ import annotations

from digest import _d, _l
from planner_core import Proposal, abs_tick, player_rules
from util import int_or_none as _num

DAY = 1200
CONFIG = {
    "friends_on": True,                       # the whole file
    "friends_table_on": True,                 # the burrow filled by who knows whom
    "friends_most": 10, "friends_one_in": 3, "friends_soldier_days": 7,
    "friends_judged": 24, "friends_worth": 0.1,          # so many judged stays, and the share that must have met the need
    "friends_captain_on": True,
    "friends_captain_skill": 5, "friends_captain_wait_days": 84,      # a deputy so skilled; after so long, the best there is
    "friends_captain_every_days": 28,
    "captain_relief_cooldown_ticks": 2 * DAY,
}


def friends_on(cfg, name: str) -> bool:
    return isinstance(cfg, dict) and bool(cfg.get("friends_on") and cfg.get(name))


def _friends_book(memory) -> dict:
    ext = getattr(memory, "ext", None)
    return ext.setdefault("friends", {}) if isinstance(ext, dict) else {}


def _friends_sec(s: dict) -> dict:
    v = _d(s.get("friends"))
    return {} if v.get("error") or "friends" in _d(s.get("_errors")) else v


def stays(s: dict) -> tuple[int, int, int]:
    """(judged stays, those who met a friend, those whose need was met), both kinds of place together."""
    rows = [_d(r) for r in _d(_friends_sec(s).get("stays")).values()]
    return tuple(sum(_num(r.get(k)) or 0 for r in rows) for k in ("n", "met", "need"))


def worth_it(s: dict, cfg: dict) -> bool:
    n, _met, need = stays(s)
    return n < int(cfg["friends_judged"]) or need >= n * float(cfg["friends_worth"])


def _nobody_left(s: dict, a: dict) -> bool:
    """With no places for friends or soldiers: is there nobody the burrow would be for?"""
    stress = _d(_d(s.get("dwarves")).get("stress"))
    kinds = ("miserable", "very_unhappy") + (("unhappy",) if a.get("unhappy") else ())
    return not a.get("friends") and not a.get("soldiers") and not any(_num(stress.get(k)) for k in kinds) \
        and not _num(_d(_d(s.get("society")).get("recreation")).get("members"))


def workers_first(s: dict, cfg: dict, proposals: list, notes: list) -> None:
    """The owner: 45% of the adults stay workers. Who sits in the burrow for friends does no work, so those places come out of
    what the fort has over that share, after the unhappiest civilians and the scholars at study. Soldiers are no workers."""
    from planner_army_size import volunteers_room
    room = volunteers_room(s, cfg)
    if room is None:
        return
    rec = _d(_d(s.get("society")).get("recreation"))
    inside = (_num(rec.get("members")) or 0) - (_num(rec.get("for_friends")) or 0) - (_num(rec.get("for_soldiers")) or 0)
    friends_in = _num(rec.get("for_friends")) or 0
    study = _num(_d(_d(s.get("taverns")).get("study")).get("n")) or 0
    for p in list(proposals):
        a = _d(p.action)
        if a.get("type") != "recreation" or a.get("release") or not (a.get("friends") or friends_in):
            continue
        kinds = ("miserable", "very_unhappy") + (("unhappy",) if a.get("unhappy") else ())
        low = sum(1 for x in _l(_d(s.get("needs")).get("stressed")) if isinstance(x, dict) and x.get("stress") in kinds and not x.get("squad"))
        most = max(0, room - study - max(inside, min(low, _num(a.get("max")) or 0)))
        if friends_in > most:                # those already in over that number go back to work too
            a = p.action = {**a, "friends_most": min(most, 10)}
            notes.append(f"{friends_in - most} of the {friends_in} in the recreation burrow for friends go back: 45% of the adults stay at work")
        if (a.get("friends") or 0) <= most:
            continue
        notes.append(f"{most} of {a['friends']} places for friends in the recreation burrow: 45% of the adults stay at work")
        # (`near` stays while somebody is in for friends: his stay is judged as he goes)
        off = ("friends", "friend_days") + (() if a.get("soldiers") else ("circle",) if friends_in else ("circle", "near"))
        p.action = {**a, "friends": most} if most else {k: v for k, v in a.items() if k not in off}
        if _nobody_left(s, p.action):
            proposals.remove(p)


def table(s: dict, cfg: dict, proposals: list, notes: list) -> None:
    """The recreation burrow's friends' places: who knows whom, more of them, or none when they are of no use."""
    if not friends_on(cfg, "friends_table_on"):
        return
    total = _num(_d(s.get("dwarves")).get("total")) or 0
    row = _d(_d(_d(s.get("needs")).get("needs")).get("BeWithFriends"))
    alone = (_num(row.get("badly")) or 0) - (_num(row.get("badly_soldiers")) or 0)
    for p in list(proposals):
        a = _d(p.action)
        if a.get("type") != "recreation" or a.get("release") or not (a.get("friends") or a.get("soldiers")):
            continue
        if not worth_it(s, cfg):
            n, met, need = stays(s)
            p.action = {k: v for k, v in a.items() if k not in ("friends", "friend_days", "soldiers", "soldier_days", "circle")}
            notes.append(f"no places for friends in the recreation burrow: of {n} stays {met} met a friend, {need} no longer missed them")
            if _nobody_left(s, p.action):
                proposals.remove(p)
            continue
        p.action = {**a, "near": True}
        if a.get("friends") and total >= 30:
            p.action["friends"] = max(a["friends"], min(int(cfg["friends_most"]), alone // max(1, int(cfg["friends_one_in"]))))
        if a.get("soldiers"):
            p.action["soldier_days"] = int(cfg["friends_soldier_days"])
        p.reason += "; friends beside friends"


def captains(s: dict, memory, cfg: dict, now: int) -> list:
    """The squad leaders who break down, or do not mend in half a year of command, the worst first."""
    from planner_people_effect import still
    out = []
    for x in _l(_d(s.get("needs")).get("stressed")):
        if not isinstance(x, dict) or x.get("squad") is not True or x.get("leader") is not True or x.get("child") \
                or _num(x.get("id")) is None:
            continue
        near = x.get("stress") == "miserable" or (x.get("stress") == "very_unhappy"
                                                  and (_num(x.get("longterm")) or 0) >= int(cfg.get("homes_danger_longterm", 10000)))
        days = {"very_unhappy": 84, "unhappy": 168}.get(x.get("stress"))
        if near or days and still(memory, x["id"], days, now):
            out.append(x)
    return sorted(out, key=lambda x: (-(_num(x.get("stress_now")) or 0), x["id"]))


def captain(s: dict, memory, cfg: dict, proposals: list) -> None:
    """The deputy takes the squad, the captain goes home: one a month, never while an enemy is about."""
    if not friends_on(cfg, "friends_captain_on") or not player_rules(s).get("fill_squads"):
        return
    if {"needs", "others_on_map", "military", "dwarves"} & set(_d(s.get("_errors"))) or s.get("civ_alert") is not False:
        return
    if _num(_d(s.get("others_on_map")).get("threats_that_can_reach_dwarves")) != 0:
        return
    from planner_comfort import leaving, release_room
    from planner_core import _refused_wait
    book, now = _friends_book(memory), abs_tick(s)
    if not release_room(s, cfg, proposals):
        return
    sent = _num(book.get("sent"))
    if sent is not None and 0 <= now - sent < int(cfg["friends_captain_every_days"]) * DAY:
        return
    # two are out of the squad for a moment: the three of the guard stand even if neither came back (as the bridge asks)
    if _num(_d(s.get("military")).get("soldiers")) - leaving(proposals) - 2 < max(3, int(cfg.get("guard_min_soldiers", 3))):
        return
    rows = captains(s, memory, cfg, now)
    # whoever could not be relieved lately comes after the others: one without a deputy keeps nobody else waiting
    tried = book["tried"] = {str(x["id"]): t for x in rows if (t := _num(_d(book.get("tried")).get(str(x["id"])))) is not None and t <= now}
    rows.sort(key=lambda x: tried.get(str(x["id"]), -1))
    # who is asked for now, and since when (one who mends or whose squad is gone is forgotten)
    ask = book["ask"] = {str(x["id"]): min(now, _num(_d(book.get("ask")).get(str(x["id"]))) or now) for x in rows}
    for x in rows:
        waited = (now - ask[str(x["id"])]) // DAY
        skill = int(cfg["friends_captain_skill"]) if waited < int(cfg["friends_captain_wait_days"]) else 0
        p = Proposal("captain_relief", {"type": "captain_relief", "unit_id": x["id"], "skill": skill},
                     f"{x.get('name') or x['id']} leads a squad and is {str(x.get('stress')).replace('_', ' ')}: the best of the soldiers "
                     + ("takes the office" if not skill else f"takes the office (a skill of {skill} at arms)")
                     + ", the captain goes home, where lighter days and rest can reach them", 2)
        if _refused_wait(memory, p, now) is None:
            proposals.append(p)
            return


def record(a: dict, r: dict, memory, now: int) -> None:
    if a.get("type") != "captain_relief" or a.get("dry_run"):
        return
    book = _friends_book(memory)
    if r.get("ok") is not True:
        book["tried"] = {**_d(book.get("tried")), str(a.get("unit_id")): now}
        return
    book["sent"] = now
    _d(book.get("ask")).pop(str(a.get("unit_id")), None)
    from planner_training import note_training        # not drafted again until content, as every other release
    note_training(Proposal("stress_care", {"type": "squad_release", "unit_id": a.get("unit_id")}, "", 3), r, memory, now)


GROUPS = {"worker": "workers", "soldier": "soldiers on duty", "resting": "soldiers off duty", "office": "office holders"}


def note(s: dict, memory, cfg: dict) -> list:
    """Once a week, for the journal and the notes: who had time, who talked, who met a friend."""
    v, book = _friends_sec(s), _friends_book(memory)
    at = _num(v.get("at"))
    if at is None or not isinstance(v.get("groups"), dict) or at == book.get("said"):
        return []
    book["said"] = at
    book["say"] = [{"kind": "friends", "days": v.get("days"), "groups": v["groups"], "stays": v.get("stays"), "place": v.get("place")}]
    out = []
    for k, r in v["groups"].items():
        r = _d(r)
        if k in GROUPS and _num(r.get("seen")):
            out.append(f"{GROUPS[k]}: free {r.get('free', '?')}% of the time, {r.get('met')} of {r['seen']} met a friend, "
                       f"{r.get('lonely')} badly miss friends ({r.get('none')} have none here)")
    return [f"friends, the last {v.get('days')} days: " + "; ".join(sorted(out))] if out else []


def journal(memory) -> list:
    return _friends_book(memory).pop("say", None) or []
