"""(0.109.3) Each squad fight's estimate beside its outcome, one journal line a fight.

The siege bench of 24 Dec was judged 1.2x and ended 47 killed, nobody lost; the night's journals
could not say whether that is usual: `combat_result` has no estimate and a sortie's names only the
enemies left when the gates were last opened (1 of 50 there).

(0.110 5.7) Each such fight teaches the odds (`fightrec_learn_on`): forty enemies judged 1.01x were
beaten 40 to 0, and the next forty would have been judged 1.01x again, the squads held back behind
the gates. What a fight says of its enemies' race goes into memory.fight_factor["race:GOBLIN"], which
planner_beast_factor.learned_factor reads for an invader that is no great danger: every rule that
weighs squads against an army has it. `lesson` says how much a fight may teach.

  note_order     a kill order the game took (the features' record hook): the fight it belongs to (its
                 enemies overlap), who went and the odds of every squad out on it, by planner_matchup.judge.
  note_deaths    the bridge's death events: its enemies dead, the fort's people they killed.
  met            (0.111) whether a soldier of the squads sent was ever seen outside, and who else was: a squad
                 locked in behind the gate is no fight lost, and a lone soldier of another squad who died is
                 not one of theirs (25 Dec: 3.9x, the squad inside, two others dead; the tally said "lost").
  closed         the line, once every enemy is dead or no squad has been out at them for a day (an
                 order given, taken back and given again is one fight).

(0.112) `outcome`: won (half of them or more killed by the fort, none left), lost (more of the fort killed than of
them, or half of them left and a sixth of the squads dead), else undecided: they went away, the squad was called back,
the bench took them off the map. Undecided is no fight lost: `judged` counts it apart. In the four forts' 24 years
(tools/fight_odds.py: 87 fights) 11 orders were judged 2x or better: 7 won, none lost, 4 undecided. And an enemy that
only vanished (cause VANISH) was never killed: the first game's "5 killed" at 3.9x were two, and three taken away.

(0.114) `hurt`: soldiers of the squads sent who needed the hospital after and not before, at the most seen. No log could say it.

The line (kind `fight_record`): enemies {name: n}; est (the odds when the first squads went) and
est_most (when the most enemies were known): {n, need, base, army, ratio, squads, soldiers, skill};
`base` is the enemies' strength by size and kind alone, so need / base is what planner_matchup's
facts and lessons made of it (about 2 for the bench's goblins: their bare-handed attacks and
strength, while a soldier's own strength and every invader's skill, weapon and armour are not
read). killed, by_fort, left, lost, soldiers_now, days."""

from __future__ import annotations

import math

from digest import _d, _l
from planner_core import TICKS_PER_DAY, abs_tick

CONFIG = {
    "fightrec_on": True,
    "fightrec_learn_on": True,         # (0.110 5.7) the fights with ordinary invaders teach the odds
    "fightrec_met_on": True,           # (0.111) a squad that never got out, and the dead of other squads, are no lesson
    "fightrec_learn_min": 3,           # enemies in a fight before it teaches anything
}
FACTOR_LO, FACTOR_HI = 0.5, 3.0        # a race is never taken as weaker or stronger than this
KEY = "race:"
# (the share of the soldiers sent who died, the odds a fight won so stood for): none dead is a clear win,
# a third dead an even fight
WON = ((0.0, 2.5), (0.05, 2.0), (0.15, 1.5), (0.3, 1.2), (1e9, 1.0))
OPEN_MAX, IDS_MAX = 4, 80         # fights under way, and enemies in each (the feature's memory stays small)
IDLE = TICKS_PER_DAY              # no squad out at them this long: over
_NOW: dict = {}                   # the cycle's report (not saved): the record hook gets none


def _own(memory) -> list:
    if not isinstance(getattr(memory, "ext", None), dict):
        return []
    e = memory.ext.setdefault("fightrec", {})
    if not isinstance(e.get("open"), list):
        e["open"] = []
    e["open"] = [f for f in e["open"] if isinstance(f, dict)]
    return e["open"]


def _ids(v) -> list:
    return [i for i in _l(v) if isinstance(i, int) and not isinstance(i, bool)]


def _squads(s: dict) -> dict:
    return {q["id"]: q for q in _l(_d(s.get("military")).get("squads")) if isinstance(q, dict) and q.get("id") is not None}


def _out(s: dict, ids: set) -> set:
    return {k for k, q in _squads(s).items() if q.get("ai_orders") and ids & set(_ids(q.get("kill_ids")))}


def estimate(s: dict, memory, rows: list, squads: list) -> dict:
    """The rules' own reckoning of these squads against these enemies."""
    from planner_beast_factor import learned_factor
    from planner_matchup import judge
    from planner_military_threats import threat_power
    ff = _d(getattr(memory, "fight_factor", None))
    j = judge(rows, squads, lambda t: learned_factor(ff, t))
    size = [int(q.get("members") or 0) for q in squads]
    skill = sum(n * float(_d(q.get("power")).get("skill") or 0) for n, q in zip(size, squads))
    base = sum(threat_power({k: t.get(k) for k in ("size", "kinds", "great_danger")}) for t in rows)
    raw = judge(rows, squads)["need"]            # (0.110) without what was learned: a lesson starts from here
    return {"n": len(rows), "need": round(j["need"], 1), "raw": round(raw, 1), "base": round(base, 1), "army": round(j["army"], 1),
            "ratio": round(j["ratio"], 2), "squads": len(squads), "soldiers": sum(size),
            "skill": round(skill / max(1, sum(size)), 1)}


def race_of(t: dict) -> str:
    """The race an ordinary invader is learned by ("": a great danger, an animal, or not read)."""
    t = _d(t)
    if not t.get("invader") or t.get("great_danger") or t.get("animal") or t.get("transformed"):
        return ""
    return ("UNDEAD " if "Undead" in _l(t.get("kinds")) else "") + str(t.get("race") or "")[:30] if t.get("race") else ""


def lesson(line: dict, f_now: float) -> tuple[float, float] | None:
    """(how strong this fight says they were against the plain reckoning, its weight), or None: it says
    nothing. A fight won without a loss is only a bound (they were no stronger than that): it lowers,
    never raises. One lost counts double."""
    e = _d(line.get("est_most")) or _d(line.get("est"))
    n, men = int(line.get("n") or 0), int(e.get("soldiers") or 0)
    raw, army = float(e.get("raw") or 0), float(e.get("army") or 0)
    if n <= 0 or men <= 0 or raw <= 0 or army <= 0:
        return None
    dead = int(line.get("lost") or 0) / men
    weight = min(1.0, n / 20.0)
    if not line.get("left") and int(line.get("by_fort") or 0) * 2 >= n:
        f = army / raw / next(v for top, v in WON if dead <= top)
        if dead == 0 and f >= f_now:
            return None
    elif int(line.get("left") or 0) * 2 >= n and dead >= 0.15:
        f = army / raw / (0.6 if dead >= 0.3 else 0.8)
        if f <= f_now:
            return None
    else:
        return None                              # called back, traps' work, or they went away: not the squads' measure
    f = min(FACTOR_HI, max(0.3, f))
    return f, weight * (2.0 if f > f_now else 1.0)


def learn(memory, line: dict, races: dict, least: int = 3) -> str:
    """One fight's lesson for each race in it, by its share. The words, or ""."""
    n = sum(v for v in races.values() if isinstance(v, int))
    # (round 2) by its share of all the enemies: three goblins among seventeen others taught as if they were all
    of = max(n, int(line.get("n") or 0))
    if n < least or n * 2 < of:
        return ""
    ff = memory.fight_factor if isinstance(getattr(memory, "fight_factor", None), dict) else {}
    said = []
    for race, k in sorted(races.items()):
        key = KEY + race
        was = ff.get(key) if isinstance(ff.get(key), (int, float)) else 1.0
        got = lesson(line, was)
        if got is None:
            continue
        w0 = 1.0 + (ff.get(key + "#n") if isinstance(ff.get(key + "#n"), (int, float)) else 0.0)
        w = got[1] * k / of
        f = math.exp((w0 * math.log(was) + w * math.log(got[0])) / (w0 + w))
        ff[key], ff[key + "#n"] = round(min(FACTOR_HI, max(FACTOR_LO, f)), 3), round(min(5.0, w0 - 1.0 + w), 2)
        said.append(f"{race.lower()} {was:g} to {ff[key]:g}")
    if said:
        memory.fight_factor = ff
    return ", ".join(said)


def forget(memory) -> None:
    """Switched off: nothing learned so is read."""
    ff = getattr(memory, "fight_factor", None)
    for k in [k for k in ff if str(k).startswith(KEY)] if isinstance(ff, dict) else []:
        del ff[k]


def off(s: dict, ctx, proposals: list, notes: list) -> None:
    """(the feature's off hook) `fightrec_on` False: nothing learned is read either."""
    if ctx.memory is not None:
        forget(ctx.memory)


def note_cycle(s: dict, memory, cfg: dict) -> None:
    _NOW["s"], _NOW["cfg"] = s, cfg
    if memory is not None and not cfg.get("fightrec_learn_on", True):
        forget(memory)
    if memory is not None:
        note_met(s, memory, cfg)


def note_met(s: dict, memory, cfg: dict) -> None:
    """(0.111) While a fight is open: was one of its squads seen outside, and which soldiers of others were."""
    if not cfg.get("fightrec_met_on", True) or not _d(_d(getattr(memory, "ext", None)).get("fightrec")).get("open"):
        return
    sec = _d(s.get("muster"))
    where = _d(sec.get("where"))
    from planner_holdfast import _inside_ids
    within = _inside_ids(s)
    for f in _own(memory):
        if within & (set(_ids(f.get("ids"))) - set(_ids(f.get("dead")))):
            f["met"] = max(int(f.get("met") or 0), 1)          # an enemy in the fort is met without going out
        n = [_d(where.get(str(i))).get("out") for i in f["sq"]]
        n = [v for v in n if isinstance(v, int) and not isinstance(v, bool)]
        if n:
            f["met"] = max(int(f.get("met") or 0), sum(n))
        apart = [r["id"] for r in _l(sec.get("out")) if isinstance(r, dict) and isinstance(r.get("id"), int)
                 and r.get("squad") not in f["sq"]]
        if apart:
            f["apart"] = list(dict.fromkeys(_ids(f.get("apart")) + apart))[-40:]
            of = {**_d(f.get("apart_of")), **{str(r["id"]): r.get("squad") for r in _l(sec.get("out")) if isinstance(r, dict) and r.get("id") in apart}}
            f["apart_of"] = {k: v for k, v in of.items() if int(k) in f["apart"]}


def note_order(action: dict, reply: dict, memory, now: int) -> None:
    s = _NOW.get("s")
    kill = _ids(_d(action).get("kill"))
    if (_d(action).get("type") != "squad_orders" or action.get("clear") or not kill
            or _d(reply).get("ok") is not True or not isinstance(s, dict) or abs_tick(s) != now):
        return
    from planner_holdfast import _target_rows
    left_out = set(_ids(_d(reply).get("skipped")))       # dead or no threat: the game's list hasn't them
    kill = [i for i in kill if i not in left_out]
    if not kill:
        return
    fights = _own(memory)
    f = next((f for f in fights if set(_ids(f.get("ids"))) & set(kill)), None)
    rows = _target_rows(s, kill)
    if f is None:
        if not rows or len(fights) >= OPEN_MAX:
            return                       # a citizen, a stand-in: no enemy the report describes
        f = {"t": now, "on": now, "ids": [], "names": {}, "sq": [], "dead": [], "by_fort": 0, "lost": 0}
        fights.append(f)
    new = [i for i in kill if i not in f["ids"]][:max(0, IDS_MAX - len(f["ids"]))]
    f["ids"] += new
    for t in rows:
        if t.get("id") in new:
            from planner_counter_kit import classify, enabled
            if enabled(_d(_NOW.get("cfg"))) and (kind := classify(t)):
                f.setdefault("counter_kit", {})[str(t["id"])] = kind
            n = str(t.get("name") or "an enemy").split(",")[-1].strip()[:30]
            if n not in f["names"] and len(f["names"]) >= 8:
                n = "others"
            f["names"][n] = f["names"].get(n, 0) + 1
            r = race_of(t)
            if r:
                by = f.setdefault("races", {})
                by[r] = by.get(r, 0) + 1
    f["on"] = now
    sid, squads = action.get("squad_id"), _squads(s)
    if sid not in f["sq"]:
        f["sq"].append(sid)
        f.setdefault("hurt0", {})[str(sid)] = _hurt(squads.get(sid))        # (0.114) the wounded before it went
    if f.get("gave_t") != now:
        f["gave_t"], f["gave"] = now, []
    f["gave"].append(sid)
    out = [squads[k] for k in squads if k in _out(s, set(f["ids"])) | set(f["gave"])]
    est = estimate(s, memory, _target_rows(s, [i for i in f["ids"] if i not in f["dead"]]), out)
    if now == f["t"]:
        f["est"] = est
    most = _d(f.get("est_most"))
    if est["n"] >= most.get("n", 0):
        f["est_most"] = est
    elif est["army"] > most.get("army", 0):
        # (round 2) more squads joined once some enemies were dead: the enemies at their most, the army at its most
        f["est_most"] = dict(most, army=est["army"], squads=est["squads"], soldiers=est["soldiers"], skill=est["skill"],
                             ratio=round(est["army"] / most["need"], 2) if most.get("need") else most.get("ratio"))


def _hurt(q) -> int:
    v = _d(_d(q).get("power")).get("wounded")
    return v if isinstance(v, int) and not isinstance(v, bool) else 0


def note_deaths(memory, events) -> None:
    ext = getattr(memory, "ext", None)
    if not (isinstance(ext, dict) and _d(ext.get("fightrec")).get("open")):
        return
    for f in _own(memory):
        for e in _l(events):
            if not isinstance(e, dict) or e.get("kind") != "death" or e.get("again"):
                continue
            if e.get("unit_id") in f["ids"]:
                if e.get("cause") == "VANISH":                     # (0.112) taken off the map: neither killed nor left
                    if e["unit_id"] not in _ids(f.get("off")):
                        f["off"] = _ids(f.get("off")) + [e["unit_id"]]
                    continue
                if e["unit_id"] not in f["dead"]:
                    f["dead"].append(e["unit_id"])
                    f["by_fort"] += e.get("killer_kind") == "citizen"
                    if e.get("killer_kind") == "citizen" and str(e["unit_id"]) in _d(f.get("counter_kit")):
                        f.setdefault("counter_contact", []).append(e["unit_id"])
            elif e.get("killer_id") in f["ids"] and not e.get("animal") and not e.get("hostile"):
                if e.get("cause") != "VANISH" and str(e["killer_id"]) in _d(f.get("counter_kit")):
                    f.setdefault("counter_contact", []).append(e["killer_id"])
                # (0.111) alone outside, of a squad not sent; (0.118y) sent after all since then: one of theirs
                if e.get("unit_id") in _ids(f.get("apart")) and _d(f.get("apart_of")).get(str(e["unit_id"])) not in f["sq"]:
                    f["lone"] = int(f.get("lone") or 0) + 1
                else:
                    f["lost"] += 1


def outcome(line: dict, won: bool) -> str:
    if won:
        return "won"
    lost, men = int(line.get("lost") or 0), int(_d(line.get("est_most")).get("soldiers") or _d(line.get("est")).get("soldiers") or 0)
    if lost > int(line.get("by_fort") or 0) or lost and int(line.get("left") or 0) * 2 >= line["n"] and men and lost / men >= 0.15:
        return "lost"
    return "undecided"


def closed(s: dict, memory) -> list[dict]:
    """The journal hook: the fights over, a line each."""
    if not _d(_d(getattr(memory, "ext", None)).get("fightrec")).get("open"):
        return []
    fights, now, out = _own(memory), abs_tick(s), []
    if {"military", "others_on_map"} & set(_d(s.get("_errors"))):
        return []                        # not read: nothing ends by it
    for f in list(fights):
        if now < f["t"]:                 # an older save loaded: that fight was never fought
            fights.remove(f)
            continue
        by, h0 = _squads(s), _d(f.get("hurt0"))
        f["hurt"] = max(int(f.get("hurt") or 0), sum(max(0, _hurt(by.get(k)) - h0.get(str(k), 0)) for k in f["sq"] if str(k) in h0))
        living = set(f["ids"]) - set(f["dead"]) - set(_ids(f.get("off")))
        if living and _out(s, living):
            f["on"] = now
        if living and now - f["on"] < IDLE:
            continue
        fights.remove(f)
        here = {t.get("id") for t in _l(_d(s.get("others_on_map")).get("threats")) if isinstance(t, dict)}
        e = _d(f.get("est"))
        days = round((f["on"] - f["t"]) / TICKS_PER_DAY, 1)
        line = {"kind": "fight_record", "enemies": f["names"], "n": len(f["ids"]), "squads": f["sq"], "est": e,
                "est_most": f.get("est_most"), "killed": len(f["dead"]), "by_fort": f["by_fort"],
                "left": len(living & here), "lost": f["lost"], "hurt": f["hurt"],
                "soldiers_now": sum(int(by[k].get("members") or 0) for k in f["sq"] if k in by), "days": days}
        line["text"] = (f"fight: {len(f['sq'])} squad(s) at {line['n']} enemies, judged {e.get('ratio')}x: "
                        f"{line['killed']} killed, {line['left']} left, {line['lost']} of the fort's killed by them, "
                        f"{days} day(s)")
        # (0.111) known where the squads stood, and none of theirs was ever outside, nor did the fort kill half of them
        shut = f.get("met") == 0 and line["by_fort"] * 2 < line["n"]
        if f.get("lone"):
            line["lone"] = f["lone"]
            line["text"] += f"; {f['lone']} soldier(s) of other squads died outside alone"
        if shut:
            line["never_out"] = True
            line["text"] += "; the squads sent never got outside: no word on the odds"
        won = line["left"] == 0 and line["by_fort"] * 2 >= line["n"]
        line["outcome"] = outcome(line, won)
        if f.get("off"):
            line["taken_off"] = len(f["off"])
            line["text"] += f"; {len(f['off'])} of them only vanished"
        most = _d(f.get("est_most")).get("ratio")
        if line["n"] >= 3 and isinstance(most, (int, float)) and not shut:
            # the ledger the milestone asks for: fights won of those judged so
            led = memory.ext["fightrec"].setdefault("judged", {})
            band = "2x or better" if most >= 2 else "1x to 2x" if most >= 1 else "under 1x"
            r = led.setdefault("undecided" if line["outcome"] == "undecided" else band, [0, 0])
            r[0], r[1] = r[0] + won, r[1] + 1
            line["judged"] = {k: list(v) for k, v in led.items()}
        cfg = _d(_NOW.get("cfg"))
        if f.get("counter_contact") or f.get("counter_kills"):
            from planner_counter_kit import enabled, note_fight
            if enabled(cfg):
                note_fight(memory, f, now)
        if cfg.get("fightrec_learn_on", True) and not shut:
            got = learn(memory, line, _d(f.get("races")), int(cfg.get("fightrec_learn_min", 3)))
            if got:
                line["learned"] = got
                line["text"] += f"; the odds learn from it (their strength: {got})"
        out.append(line)
    return out
