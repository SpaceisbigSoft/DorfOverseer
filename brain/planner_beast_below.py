"""(0.119) A great beast behind the cavern seal: judged by what is known of its kind, what is lacking asked for, the reason told.

The owner, 28 Dec 18:02: "dwarves shouldnt just hide forever, if the beast is something they can kill they should attack it or lure
it into a trap if either makes sense to do at the time". Fort B, 28 Dec: Alu, a flier nobody ever saw, 995 days below, "the squads
could take it once the fort sees it" and "no free squad of crossbows can go" in one report, and nothing was done or asked for.

Once a beast has been held `beastbelow_after_days` (a season), each cycle:
  odds     the smallest party that clears the bar for going out (planner_matchup.full_go: 1.25x; 2x for fire and unread powers, and
           here for webs, dust and clouds) and leaves the hunt's reserve at home. Only crossbows count against a flier or one no melee
           may face. Seen or not: the hunt report has its body, attacks and strength
  ask      too few archers for such a one: memory.ranged_need (bowyer, a crossbow squad, bolts). The pocket is planner_lure's
  way      whether the AI's own way leads into ITS cavern, through, with its drawbridge up (the only lock a beast doesn't break)
  tell     one journal line a beast and season: the odds, what is lacking, which way there is

It opens nothing, at any odds. The kill plan (planner_threats._beast_hunt) would unlock every door of the seal, wells' too, and post
the squads at doors behind the raised drawbridge; `caverns_hunt_keeps_seal` holds it back. A sally through the way alone is not built:
docs/beasts.md, "Behind the seal", says what it needs."""

from __future__ import annotations

from digest import _d, _l
from planner_core import TICKS_PER_DAY, abs_tick
from util import is_int as _int

CONFIG = {
    "beastbelow_on": True,
    "beastbelow_after_days": 84,
}
SEASON = 84 * TICKS_PER_DAY


def conf(cfg, k):
    v = cfg.get(k) if isinstance(cfg, dict) else None
    return CONFIG[k] if v is None else v


def held(s: dict, cfg: dict) -> list:
    """[(the hunt's row, days held)] of the great beasts behind the seal for a season or longer."""
    if not _d(s.get("hunt")) or {"hunt", "threats"} & set(_d(s.get("_errors"))):
        return []
    sealed = _d(_d(_d(s.get("threats")).get("sealed")).get("all caverns")).get("days")
    if not _int(sealed):
        return []
    shut_in = set(_l(_d(s.get("lures")).get("held_beasts")))
    out = []
    for t in _l(_d(s.get("hunt")).get("targets")):
        if not isinstance(t, dict) or not _int(t.get("id")) or t["id"] in shut_in or t.get("great_danger") is not True \
                or t.get("region") != "cavern" or t.get("can_reach_dwarves") is True or _d(t.get("route")).get("ok"):
            continue
        known = t.get("seen_ticks")             # (one new behind an old seal is not held as long as the seal is)
        days = min(sealed, known // TICKS_PER_DAY) if _int(known) else sealed
        if days >= conf(cfg, "beastbelow_after_days"):
            out.append((t, days))
    return out


def judge(s: dict, memory, cfg: dict, t: dict) -> dict:
    """{ok, r, bar, why, shot}: may a party of the squads at home beat it, by the bars for going out? shot: only archers count."""
    import planner_hunt as H
    from planner_matchup import full_go, melee_bar
    bar, why = full_go([t], cfg)
    bad = melee_bar(t)
    clear = float(cfg.get("fight_ratio", 2.0))
    if bad and bar < clear:
        bar, why = clear, f"{bad}: a clear win ({clear:g}x)"
    rows = _l(_d(s.get("hunt")).get("squads"))
    home = [q for q in rows if isinstance(q, dict) and q.get("at_home") is True and (q.get("soldiers") or 0) > 0]
    free = [q for q in home if q.get("players") is not True and (q.get("soldiers") or 0) >= int(cfg.get("min_squad_to_fight", 3))]
    shot = bool(bad or t.get("flier") or t.get("fire_breather"))
    if shot:
        free = [q for q in free if H.is_ranged(q)]
    need = max(1.0, H.need_of(t, memory))
    party, lack = H.party_for(t, free, sum(q["soldiers"] for q in home), len(home), sum(q["soldiers"] for q in home), need, bar, cfg)
    return {"ok": party is not None, "r": round(H._party_power(t, free) / need, 2), "bar": bar, "why": why, "lack": lack, "shot": shot}


def way(s: dict, t: dict) -> tuple[bool, str]:
    """(a lock that can be shut again leads to it, words)."""
    w = _d(s.get("cavern_way"))
    if w.get("state") in (None, "none", "refused"):
        return False, "the fort has no way of its own into the caverns"
    if w.get("layer") != t.get("layer"):
        return False, f"the fort's way leads to {w.get('layer') or 'another cavern'}, not to {t.get('layer') or 'its cavern'}: a new one " \
                      "would open that cavern to the fort"
    if w.get("state") != "ready":
        return False, "the fort's way is not dug through to its cavern, and is not while it lives there"
    if w.get("guard") != "bridge" or w.get("bridge_linked") is not True or w.get("bridge_up") is not True:
        return False, "the fort's way has no raised drawbridge, and a beast breaks doors"
    return True, "the fort's way with its drawbridge leads there"


def note(s: dict, memory, cfg: dict) -> None:
    """Before planning: the archers it takes are asked for."""
    if memory is None:
        return
    for t, days in held(s, cfg):
        j = judge(s, memory, cfg, t)
        if j["shot"] and not j["ok"]:            # (strong enough only with those who must stay at home: too few as well)
            memory.ranged_need = {"tick": abs_tick(s), "why": f"{t.get('name') or 'a great beast'}, {days} days in the caverns, which "
                                                              "only archers may answer"}
            return


def _text(name: str, days: int, j: dict, open_: bool, words: str) -> str:
    if j["ok"]:
        fight = f"the squads could beat it ({j['r']:.1f}x, {j['bar']:g}x needed)"
        end = "; nobody goes: a way opened to a great beast is not tried yet" if open_ else ""
    else:
        end = ""
        if j["r"] < j["bar"]:
            fight = f"too strong for the {'archers, and only they may answer it' if j['shot'] else 'squads'} " \
                    f"({j['r']:.2f}x, {j['bar']:g}x needed); waits for " + ("more archers and bolts" if j["shot"] else "stronger squads")
        else:
            fight = f"nobody can be spared for it: {j['lack']}"
    return f"{name} is held behind the cavern seal, {days} days: {fight}; {words}{end}"


def journal(s: dict, memory) -> list[dict]:
    """A line a beast and season."""
    from planner_core import PLANNER_CONFIG as cfg
    now, told = abs_tick(s), _d(memory.ext.setdefault("beastbelow", {}).get("told"))
    out = []
    for t, days in held(s, cfg) if _int(now) else ():
        last = told.get(str(t["id"]))
        if _int(last) and 0 <= now - last < SEASON:
            continue
        told[str(t["id"])] = now
        j, (open_, words) = judge(s, memory, cfg, t), way(s, t)
        out.append({"kind": "beast_below", "beast": t.get("name"), "days": days, "odds": j["r"], "bar": j["bar"], "could": j["ok"],
                    "way": open_, "text": _text(str(t.get("name") or "a great beast"), days, j, open_, words)})
    memory.ext["beastbelow"]["told"] = dict(sorted(told.items(), key=lambda kv: kv[1])[-20:])
    return out
