"""(0.113) Free time: who lacks it, and a few free days for the soldiers whose month off was a month of work.

What the evidence says (fort B: the 279 days of `long`, nine reports and nine looks at each soldier of games 1 to 4):
  * Civilians: 2 to 5 of some 45 idle at a look. Of all jobs under way about a third is eating, drinking, sleeping and
    their own things, a fifth DF's hauling, a tenth each smoothing and crafts. 88 to 125 hauls wait at any time: whoever is
    spared the AI's low-value work carries something instead, so holding it gives nobody free time.
  * They need it little: from autumn on 4 to 12% of them badly miss prayer, 0 to 2% merriment or rest (28 and 7% in summer). Friends they miss (45 to 50%), and
    free time did not bring those: 20 of 638 stays off all work in the recreation burrow met the need.
  * Soldiers: 32 to 41% badly miss prayer, a third rest. Their month off (squad on "Ready") is no time off: seen 7,858
    times they were at a job 79%, at a meal, asleep or in company 15%, free 6%; soldiers in training 24% at work (probes). In the squads that had such a month from autumn on,
    23 badly missed prayer or drink before it and 23 after. Temples were open to all of them, one to every god.

So nothing is held back for civilians. `rule`: while a squad is off duty, those of it who badly miss prayer, merriment, rest
or company do no work for a week, held in no burrow (lua/ai-feat-freetime.lua). Each leave is judged by the need; under
one in ten met after 24 of them it is given up. Workers are not touched, so their share stays.

(0.114) Why a month of rest cures nobody of the prayer (fort B, games 3 and 4):
  * In training nobody prays: 273 looks after the first day, 219 at drill, 48 eating, asleep or dressing, 6 at work, 0 idle or in
    company. The rest is their only chance.
  * In the rest it is work, not drill, that takes it: 7,435 looks at squads on Ready, 5,588 at a job, 11 at an individual drill
    (DF's bug 10930, drill before prayer, does not show here). So nobody's barracks is taken away; free days take the work.
  * The rests went to the wrong squads: at Moonstone 192 and 215 rested (2 of 12 short) while in 200, 203, 206 and 214
    18 of 38 badly missed prayer and trained on. `freetime_pray_on`: the squad most of whom miss it rests first (planner_leisure).
  * 0.113's corner of the tavern is a burrow without a temple: no place for a soldier who misses prayer (the same switch).
Told by the week for each group: how many badly miss prayer, and how many times one of them prayed.

ext["freetime"] = {"said": tick of the last week told, "say": [...]}"""

from __future__ import annotations

from digest import _d, _l
from planner_core import Proposal
from util import int_or_none as _num

CONFIG = {
    "freetime_on": True,
    "freetime_pray_on": True,      # (0.114) rests by who misses prayer; no corner without a temple for them
    "freetime_most": 10,           # soldiers on free days at once...
    "freetime_one_in": 10,         # ...and no more than one in so many of the grown
    "freetime_days": 7,
    "freetime_judged": 24, "freetime_worth": 0.1,      # so many judged leaves, and the share that must have met a need
    "freetime_fed": 1.5,           # drink and meals so many times over the wanted store
    "free_days_cooldown_ticks": 3 * 1200,      # (the bridge ends all leaves after 7 days without a word)
}
BACK = "free_days_end"             # its own rule: the call back never waits out the days given's own pause
WORD_DAYS = 5                      # (the bridge's STALE_DAYS are 7)
NEEDS = ("PrayOrMeditate", "MakeMerry", "TakeItEasy", "Socialize")
WORDS = {"PrayOrMeditate": "prayer", "MakeMerry": "merriment", "TakeItEasy": "rest", "Socialize": "company"}


def _free_sec(s: dict) -> dict | None:
    v = s.get("freetime")
    if not isinstance(v, dict) or v.get("error") or "freetime" in _d(s.get("_errors")) or not isinstance(v.get("out"), list):
        return None
    return v


def verdict(s: dict) -> tuple[int, int]:
    """(judged leaves, those after which a need was met)."""
    t = _d(_d(s.get("freetime")).get("tally"))
    return _num(t.get("n")) or 0, _num(t.get("met")) or 0


def others(s: dict) -> tuple[int, int]:
    """(0.116) The same of the soldiers off duty who got no free days: what the rest alone did for them."""
    t = _d(_d(s.get("freetime")).get("others"))
    return _num(t.get("n")) or 0, _num(t.get("met")) or 0


def matched(s: dict) -> tuple[float, float, float] | None:
    """(0.116) (judged, met with free days, met without) need by need, as many of the one as of the other: the days go to who
    misses prayer first, so the untouched miss other things. None: no need by itself is told."""
    v = _d(s.get("freetime"))
    a, b = (_d(_d(v.get(k)).get("need")) for k in ("tally", "others"))
    if not a or not b:
        return None
    n = met = omet = 0.0
    for k in a:
        x, y = _num(_d(a[k]).get("n")) or 0, _num(_d(b.get(k)).get("n")) or 0
        if x > 0 and y > 0:
            w = min(x, y)
            n, met, omet = n + w, met + w * (_num(a[k].get("met")) or 0) / x, omet + w * (_num(b[k].get("met")) or 0) / y
    return n, met, omet


def worth_it(s: dict, cfg: dict) -> bool:
    from planner_friends import beats
    judged, worth, like = int(cfg["freetime_judged"]), float(cfg["freetime_worth"]), matched(s)
    if like is None and not others(s)[0] and _d(_d(_d(s.get("freetime")).get("tally")).get("need")):
        return bool(helped(s, cfg))                    # (0.119) need by need: those who miss rest don't end the days of those who pray
    if like is None:
        return beats(*verdict(s), *others(s), judged, worth)
    return beats(*verdict(s), 0, 0, judged, worth) and (verdict(s)[0] < judged or like[0] < judged or 2 * like[1] >= 3 * like[2])


def helped(s: dict, cfg: dict) -> list:
    """(0.119) The needs a leave is still given for, each judged by itself. The night of 28 Dec: of the leaves of those who missed rest
    1 in 26, 0 in 15 (War-hold) and 1 in 38 (armies) met it, prayer 15 in 42: one count for all kept them all. The bridge counts
    anew each year, so each has its trial again."""
    need = _d(_d(_d(s.get("freetime")).get("tally")).get("need"))
    out = []
    for k in NEEDS:
        n, met = (_num(_d(need.get(k)).get(x)) or 0 for x in ("n", "met"))
        if n < int(cfg["freetime_judged"]) or met >= n * float(cfg["freetime_worth"]):
            out.append(k)
    return out


def lacking(s: dict, among=NEEDS) -> tuple[str, int]:
    """The need of free time most soldiers badly miss (of `among`), and how many."""
    needs = _d(_d(s.get("needs")).get("needs"))
    n, i = max((_num(_d(needs.get(k)).get("badly_soldiers")) or 0, -i) for i, k in enumerate(NEEDS) if k in among)
    return NEEDS[-i], n


def nobody_new(v: dict, among: list, away: int, most: int) -> bool:
    """(0.119) The report says that an ask now could give nobody a leave, nor call one back."""
    can = v.get("can")
    if not isinstance(can, dict) or away > most:             # (an older bridge: asked as before)
        return False
    return away >= most or not any(_num(_d(can.get("need")).get(k)) for k in among)


def hindrance(s: dict, cfg: dict, away: int = 0) -> str:
    """Why nobody gets a free day now, or ''. `away`: so many are on them: called back at the urgent line itself, not at
    `freetime_fed` times it (0.114: a store about that line gave and took the days again and again)."""
    if {"needs", "others_on_map", "military", "dwarves", "stocks"} & set(_d(s.get("_errors"))):
        return "the report could not be read"
    if s.get("civ_alert") is not False or _num(_d(s.get("others_on_map")).get("threats_that_can_reach_dwarves")) != 0:
        return "danger"
    from dig_keepers import fed
    if not fed(s, cfg, 1.0 if away else float(cfg["freetime_fed"])):
        return "drink or food is short"
    if not worth_it(s, cfg):
        n, met = verdict(s)
        on, omet = others(s)
        return f"of {n} soldiers given free days only {met} had a need met" + (f" ({omet} of {on} without them)" if on else "")
    return ""


def rule(s: dict, ctx, proposals: list, notes: list) -> None:
    v, cfg = _free_sec(s), ctx.cfg
    if v is None:
        return
    from planner_free_squad import trouble, week_on
    if week_on(v):                                     # (0.119) a squad has its free week: nobody else, and only trouble ends it
        why = trouble(s, cfg, len(v["out"]))
        if why:
            proposals.append(Proposal(BACK, {"type": "free_days", "release": True},
                                      f"{why}: the squad on its free week back to work", 3))
        return
    away, why = len(v["out"]), hindrance(s, cfg, len(v["out"]))
    if why:
        if away:
            proposals.append(Proposal(BACK, {"type": "free_days", "release": True},
                                      f"{why}: the soldiers on free days back to work", 3))
        return
    from planner_off_duty import off_squads
    among = helped(s, cfg)
    need, n = lacking(s, among) if among else (NEEDS[0], 0)
    grown = _num(_d(s.get("dwarves")).get("adults")) or 0
    most = min(int(cfg["freetime_most"]), grown // max(1, int(cfg["freetime_one_in"])))
    if away and most < 1 and _num(_d(s.get("dwarves")).get("adults")) is not None:
        proposals.append(Proposal(BACK, {"type": "free_days", "release": True},
                                  "no free days in a fort of this size: the soldiers on free days back to work", 3))
        return
    off = off_squads(s, cfg)
    if not off or most < 1 or n < 1 and not away:
        return
    act = {"type": "free_days", "most": most, "days": int(cfg["freetime_days"]), **({"pray": True} if cfg.get("freetime_pray_on") else {}),
           **({"needs": among} if among and len(among) < len(NEEDS) else {})}
    if away and hindrance(s, cfg):
        # (0.114) enough in store for those who are on them, not to give new ones: one away let nine more go
        proposals.append(Proposal("free_days", {**act, "hold": True}, f"drink or food is short of new free days: the {away} on them stay, nobody joins", 5))
        return
    if not among or nobody_new(v, among, away, most):
        # (0.119) 278 of 556 asks found nobody and 152 changed nothing: only the word, before the bridge takes the brain for silent
        if (away or cfg.get("freetime_pray_on")) and (_num(v.get("word")) is None or v["word"] >= WORD_DAYS):
            proposals.append(Proposal("free_days", {**act, "hold": True}, "nobody else off duty can have free days now: who is on them stays, and "
                                      "who badly misses prayer is kept out of the tavern's corner", 5))
        return
    proposals.append(Proposal("free_days", act,
                              f"{n} soldiers badly miss {WORDS[need]}, and {sum(off.values())} are off duty but at work most of "
                              f"the time: up to {most} of them do no work for {int(cfg['freetime_days'])} days, the temples and taverns open to them", 5))


def off(s: dict, ctx, proposals: list, notes: list) -> None:
    if _l(_d(s.get("freetime")).get("out")):
        proposals.append(Proposal(BACK, {"type": "free_days", "release": True},
                                  "freetime_on is off: the soldiers on free days back to work", 5))


GROUPS = {"worker": "workers", "resting": "soldiers off duty", "leave": "soldiers on free days", "together": "a squad in its free week", "duty": "soldiers on duty"}
KINDS = {"work": "at work", "haul": "hauling", "smooth": "smoothing", "dig": "digging", "body": "eating, sleeping, their own things",
         "social": "in company", "pray": "praying", "drill": "at drill", "free": "free"}


def note(s: dict, memory, cfg: dict) -> list:
    """Once a week, for the journal and the notes: what each group was at."""
    v = _d(s.get("freetime"))
    week, ext = _d(v.get("week")), getattr(memory, "ext", None)
    at = _num(week.get("at"))
    if at is None or not isinstance(ext, dict):
        return []
    book = ext.setdefault("freetime", {})
    if at == book.get("said"):
        return []
    book["said"] = at
    book["say"] = [{"kind": "freetime", "week": week, "away": len(_l(v.get("out"))), "tally": v.get("tally"), "others": v.get("others"), "squads": v.get("squads"), "why": v.get("why")}]
    out = []
    for g, name in GROUPS.items():
        r = _d(week.get(g))
        if _num(r.get("n")):
            out.append(f"{name}: " + ", ".join(f"{r[k]}% {w}" for k, w in KINDS.items() if _num(r.get(k))))
    faith = [f"{name}: {_num(r.get('bad')) or 0} of {r['men']} badly miss it, {_num(r.get('prayed')) or 0} prayers seen"
             for g, name in GROUPS.items() for r in [_d(_d(week.get("prayer")).get(g))] if _num(r.get("men"))]
    faith += [f"{name}: {r['prayed']} prayers seen, none of them there at the last look"
              for g, name in GROUPS.items() for r in [_d(_d(week.get("prayer")).get(g))] if not _num(r.get("men")) and _num(r.get("prayed"))]
    if faith:
        out.append("prayer: " + ", ".join(faith))
    return [f"what kept them busy, the last {week.get('days')} days: " + "; ".join(out)] if out else []


def journal(memory) -> list:
    return _d(_d(getattr(memory, "ext", None)).get("freetime")).pop("say", None) or []
