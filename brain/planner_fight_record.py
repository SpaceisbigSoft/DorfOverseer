"""(0.109.3) Each squad fight's estimate beside its outcome, one journal line a fight.

The siege bench of 24 Dec was judged 1.2x and ended 47 killed, nobody lost; the night's journals
could not say whether that is usual: `combat_result` has no estimate and a sortie's names only the
enemies left when the gates were last opened (1 of 50 there). Reads only: no rule uses it.

  note_order     a kill order the game took (the features' record hook): the fight it belongs to (its
                 enemies overlap), who went and the odds of every squad out on it, by planner_matchup.judge.
  note_deaths    the bridge's death events: its enemies dead, the fort's people they killed.
  closed         the line, once every enemy is dead or no squad has been out at them for a day (an
                 order given, taken back and given again is one fight).

The line (kind `fight_record`): enemies {name: n}; est (the odds when the first squads went) and
est_most (when the most enemies were known): {n, need, base, army, ratio, squads, soldiers, skill};
`base` is the enemies' strength by size and kind alone, so need / base is what planner_matchup's
facts and lessons made of it (about 2 for the bench's goblins: their bare-handed attacks and
strength, while a soldier's own strength and every invader's skill, weapon and armour are not
read). killed, by_fort, left, lost, soldiers_now, days."""

from __future__ import annotations

from digest import _d, _l
from planner_core import TICKS_PER_DAY, abs_tick

CONFIG = {"fightrec_on": True}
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
    return {"n": len(rows), "need": round(j["need"], 1), "base": round(base, 1), "army": round(j["army"], 1),
            "ratio": round(j["ratio"], 2), "squads": len(squads), "soldiers": sum(size),
            "skill": round(skill / max(1, sum(size)), 1)}


def note_cycle(s: dict, memory, cfg: dict) -> None:
    _NOW["s"] = s


def note_order(action: dict, reply: dict, memory, now: int) -> None:
    s = _NOW.get("s")
    kill = _ids(_d(action).get("kill"))
    if (_d(action).get("type") != "squad_orders" or action.get("clear") or not kill
            or _d(reply).get("ok") is not True or not isinstance(s, dict) or abs_tick(s) != now):
        return
    from planner_holdfast import _target_rows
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
            n = str(t.get("name") or "an enemy").split(",")[-1].strip()[:30]
            if n not in f["names"] and len(f["names"]) >= 8:
                n = "others"
            f["names"][n] = f["names"].get(n, 0) + 1
    f["on"] = now
    sid, squads = action.get("squad_id"), _squads(s)
    if sid not in f["sq"]:
        f["sq"].append(sid)
    if f.get("gave_t") != now:
        f["gave_t"], f["gave"] = now, []
    f["gave"].append(sid)
    out = [squads[k] for k in squads if k in _out(s, set(f["ids"])) | set(f["gave"])]
    est = estimate(s, memory, _target_rows(s, [i for i in f["ids"] if i not in f["dead"]]), out)
    if now == f["t"]:
        f["est"] = est
    if est["n"] >= _d(f.get("est_most")).get("n", 0):
        f["est_most"] = est


def note_deaths(memory, events) -> None:
    ext = getattr(memory, "ext", None)
    if not (isinstance(ext, dict) and _d(ext.get("fightrec")).get("open")):
        return
    for f in _own(memory):
        for e in _l(events):
            if not isinstance(e, dict) or e.get("kind") != "death" or e.get("again"):
                continue
            if e.get("unit_id") in f["ids"]:
                if e["unit_id"] not in f["dead"]:
                    f["dead"].append(e["unit_id"])
                    f["by_fort"] += e.get("killer_kind") == "citizen"
            elif e.get("killer_id") in f["ids"] and not e.get("animal") and not e.get("hostile"):
                f["lost"] += 1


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
        living = set(f["ids"]) - set(f["dead"])
        if living and _out(s, living):
            f["on"] = now
        if living and now - f["on"] < IDLE:
            continue
        fights.remove(f)
        here = {t.get("id") for t in _l(_d(s.get("others_on_map")).get("threats")) if isinstance(t, dict)}
        by, e = _squads(s), _d(f.get("est"))
        days = round((f["on"] - f["t"]) / TICKS_PER_DAY, 1)
        line = {"kind": "fight_record", "enemies": f["names"], "n": len(f["ids"]), "squads": f["sq"], "est": e,
                "est_most": f.get("est_most"), "killed": len(f["dead"]), "by_fort": f["by_fort"],
                "left": len(living & here), "lost": f["lost"],
                "soldiers_now": sum(int(by[k].get("members") or 0) for k in f["sq"] if k in by), "days": days}
        line["text"] = (f"fight: {len(f['sq'])} squad(s) at {line['n']} enemies, judged {e.get('ratio')}x: "
                        f"{line['killed']} killed, {line['left']} left, {line['lost']} of the fort's killed by them, "
                        f"{days} day(s)")
        out.append(line)
    return out
