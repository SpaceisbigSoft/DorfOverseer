"""(0.109.1 birds) Agitated birds and bird folk: when they sound the alarm, and for how long.

The night of 24 Dec (B, F, A): agitated giant ravens, wrens, sparrows and cardinals killed 17
citizens, 12 of them with the alarm down. A bird in the air stands on no walk group (its row's
can_reach_dwarves is None) and one perched reads True: the same bird was a threat, none, and a
threat again; and after three quiet days the alarm called birds alive over the fort "gone".

One state a bird, kept here from the reports (note(), each cycle before the threats are judged)
and written on its row as `flier_near` (it counts as a threat that can reach the dwarves) and
`flier_hover` (about: nothing is lifted on the ground's account while one is):

  * it counts when it goes for a dwarf, is within `near_threat_tiles` (30) of one, has killed a
    citizen in the last `wild_fliers_kill_ticks` (wherever it is), has ever killed and is within
    `wild_fliers_far_tiles` (60), or is one of three within those 60;
  * until it has been farther than that for `wild_fliers_hold_ticks`. Walled apart (reach False)
    it starts nothing. Smaller ones than a wolf (a raven, a falcon) never count.
  * Birds stay for 160-388 days. Once they have held the alarm for `wild_fliers_alarm_days` the
    work goes on near the gates instead (planner_near_gates' burrow): they count no more for
    `wild_fliers_rest_days` (then twice as long), but for one that kills again.
    Without the burrow: after `wild_fliers_cap_days`.
    (0.119, wild_fliers_in_on) The alarm itself only for the first day of those: for the rest of them the civilians are kept inside
    by the evil weather's keep-in (planner_weather), under which the work inside goes on; one at a civilian or a kill sounds it again.
  * (0.119) The flying mounts of an army that is dead and gone are such birds too (stray_mount): five giant cave swallows held
    battle 5's alarm of 28 Dec for eight days after the last goblin, and drew two sorties that never caught one.
  * Between two looks of the brain the game's own watch sounds the alarm (lua/ai-birds-watch).
    (0.113, wild_fliers_watch_on) By the same marks, 30 tiles and three within 60, not 20 alone; and as it sees a
    flock that only flies by, the alarm comes down once none has been within the 60 for the hold (a day), not after the
    fort's three quiet days more: B, 24 Dec: eight of its nine bird alarms stood 4 days and longer.
  * The gates aren't shut for them alone (they fly over; it shuts out who is out).

It killed: the bridge's death event names the killer (note_kills), and DF gives a wild animal a
name of its own when it kills (`Kithang "Scarcered", Agitated Giant Sparrow`).

State: memory.alarm_gov["fliers"]: b {id: [on, tick last within the far mark, tick of its last kill]},
used (ticks of alarm with them about, going down when it is down), at (tick of the last look), rest {since, till}, rests [ticks], ground
(tick of the last enemy that is none of them), kills {id: tick}."""

from __future__ import annotations

import re

from digest import _d, _l
from util import is_int as _int, is_num as _num

DAY = 1200
CONFIG = {
    "wild_fliers_on": True,
    "wild_fliers_far_tiles": 60,
    "wild_fliers_hold_ticks": DAY,
    "wild_fliers_kill_ticks": 3 * DAY,
    "wild_fliers_alarm_days": 5,        # the alarm for them at a stretch, then work near the gates
    "wild_fliers_in_on": True,          # (0.119) of those days the alarm stands the first only, then a keep-in without it...
    "wild_fliers_in_alarm_days": 1,
    "wild_fliers_mounts_on": True,      # ...and an army's flying mounts with nobody left to ride them are birds too
    "wild_fliers_cap_days": 28,         # ...with no near-gates burrow to work in
    "wild_fliers_rest_days": 10,
    "wild_fliers_gates_on": True,       # no gate shut for them alone
    "wild_fliers_watch_on": True,       # (0.113) the game's own watch has the marks above too, and birds gone by free the alarm sooner
}
OWN_NAME = re.compile(r'".+", Agitated')
KEEP = 40


# kept local: this file's own CONFIG is the default, None too
def _c(cfg, k):
    v = cfg.get(k) if isinstance(cfg, dict) else None
    return CONFIG[k] if v is None else v


def _core(cfg, k, default):
    v = cfg.get(k) if isinstance(cfg, dict) else None
    return default if v is None else v


def small_flier(t, cfg) -> bool:
    """An agitated bird, bat or bird folk of the surface: no invader, no great beast."""
    from planner_core_threats import GREAT_LIKE_KINDS
    if isinstance(t, dict) and t.get("stray_mount") is True:
        return True
    if not isinstance(t, dict) or t.get("agitated") is not True or t.get("flier") is not True:
        return False
    if any(t.get(k) for k in ("invader", "great_danger", "fire_breather", "destroyer", "hidden", "ambush", "thief",
                              "transformed")) \
            or set(_l(t.get("kinds"))) & GREAT_LIKE_KINDS or str(t.get("layer") or "").startswith(("Cavern", "Magma", "Under")):
        return False
    size = t.get("size")
    return _num(size) and _core(cfg, "wild_pack_member_size", 2500) <= size < _core(cfg, "wildlife_alarm_size", 200000)


def _rows(s: dict, cfg) -> list:
    return [t for t in _l(_d(s.get("others_on_map")).get("threats")) if small_flier(t, cfg) and _int(t.get("id"))]


def _mark_mounts(s: dict, cfg) -> None:
    """(0.119) `stray_mount` on each flying animal of an army of which nobody else is left, listed or hidden."""
    from planner_matchup import fire_breather
    rows = [t for t in _l(_d(s.get("others_on_map")).get("threats")) if isinstance(t, dict)]
    left = [t for t in rows if t.get("invader")]
    foes = _d(s.get("alarm_foes"))
    # (cross-check: the hidden not counted, or not all of them, is no "nobody left": the gates are lifted on it)
    known = foes.get("lurk") == 0 and not foes.get("lurk_unread") and "alarm_foes" not in _d(s.get("_errors"))
    stray = bool(_c(cfg, "wild_fliers_mounts_on")) and known and all(
        t.get("animal") is True and t.get("flier") is True and not any(
            t.get(k) for k in ("great_danger", "destroyer", "hidden", "ambush", "transformed")) and not fire_breather(t) for t in left)
    for t in left:
        t["stray_mount"] = stray


def _dist(t: dict):
    d = t.get("distance_to_nearest_dwarf")
    return d if _num(d) else None


def counts(t: dict, cfg):
    """Does this row count as in reach? None: not one of these (or switched off, or bird folk
    before the first look): judged as ever."""
    if not _c(cfg, "wild_fliers_on") or not small_flier(t, cfg):
        return None
    v = t.get("flier_near")
    if isinstance(v, bool):
        return v
    if t.get("animal") is not True:
        return None
    d = _dist(t)
    return t.get("can_reach_dwarves") is not False and bool(t.get("attacking") or (
        d is not None and d <= _core(cfg, "near_threat_tiles", 30)))


def hovering(s: dict, cfg, alarm: bool = False) -> bool:
    """One is about. alarm: asked for the alarm, which they hold only for their days."""
    return bool(_c(cfg, "wild_fliers_on")) and any(
        t.get("flier_hover") is True and not (alarm and t.get("flier_rest")) for t in _rows(s, cfg))


def _rec(memory) -> dict:
    g = getattr(memory, "alarm_gov", None) if memory is not None else None
    return _d(_d(g).get("fliers"))


def note_kills(state: dict, memory, events) -> None:
    """The bridge's death events: who killed one of the fort's own, and when."""
    from planner_core_base import abs_tick
    now = abs_tick(state)
    if memory is None or not _int(now):
        return
    new = {str(e["killer_id"]): now for e in events or [] if isinstance(e, dict) and e.get("kind") == "death" and e.get("own_civ")
           and not e.get("animal") and _int(e.get("killer_id")) and e.get("killer_kind") != "citizen"}
    if new:
        r = dict(_rec(memory))
        r["kills"] = dict(list({**_d(r.get("kills")), **new}.items())[-KEEP:])
        memory.alarm_gov = dict(_d(getattr(memory, "alarm_gov", None)), fliers=r)


def killed_at(memory, i):
    """The tick of the last citizen this one killed (None: none known)."""
    t = _d(_rec(memory).get("kills")).get(str(i))
    return t if _int(t) else None


def _in_ok(s: dict, memory, cfg) -> bool:
    """(0.119) May the keep-in take over from the alarm: it is on, it can be drawn, and it was not refused within the day."""
    from planner_core_base import abs_tick
    from planner_weather import _keep_in_mode, _spell
    return bool(_c(cfg, "wild_fliers_in_on") and s.get("civ_alert_ready") is True and _burrow(s, cfg)
                and _keep_in_mode(_spell(memory), abs_tick(s), cfg))


def keep_in(s: dict, memory, cfg) -> str:
    """(0.119) Why the civilians are kept inside with the alarm down ("" if not): birds about, in the first days of their rest."""
    from planner_core_base import abs_tick
    till, now = _d(_rec(memory).get("rest")).get("in"), abs_tick(s)
    if not _int(till) or not _int(now) or now >= till or not _c(cfg, "wild_fliers_in_on"):
        return ""
    names = sorted({str(t.get("name") or "a bird") for t in _rows(s, cfg) if t.get("flier_hover")})
    return f"{', '.join(names[:2])}{' and more' if len(names) > 2 else ''} over the fort" if names else ""


def _burrow(s: dict, cfg) -> bool:
    from planner_near_gates import _section
    return bool(_core(cfg, "near_gates", True)) and _section(s) is not None


def note(s: dict, memory, cfg: dict) -> None:
    """Each cycle, before anything asks who can reach the dwarves."""
    from planner_core_base import abs_tick
    now = abs_tick(s)
    if memory is None or not _int(now) or not _c(cfg, "wild_fliers_on") or "others_on_map" in _d(s.get("_errors")):
        return
    r = dict(_rec(memory))
    old = {k: v for k, v in _d(r.get("b")).items() if isinstance(v, list) and len(v) == 3}
    if _int(r.get("at")) and r["at"] > now:             # (an older save: nothing of this has happened)
        r, old = {}, {}
    _mark_mounts(s, cfg)
    rows, far = _rows(s, cfg), _c(cfg, "wild_fliers_far_tiles")
    near = _core(cfg, "near_threat_tiles", 30)
    hit = {w.get("id") for w in _l(_d(s.get("field_watch")).get("wild")) if isinstance(w, dict) and w.get("attacking") is True}
    live = [t for t in rows if t.get("can_reach_dwarves") is not False]
    pack = sum(1 for t in live if _dist(t) is not None and _dist(t) <= far) >= int(_core(cfg, "wild_pack_min", 3) or 3)
    birds, killed = {}, False
    al = _d(_d(s.get("arrivals")).get("alarm"))         # the game's own watch sounded it for one (lua/ai-birds-watch)
    if al.get("kind") != "agitated bird" or not _int(al.get("tick")) or not 0 <= now - al["tick"] <= DAY:
        al = {}
    for t in rows:
        k, d = str(t["id"]), _dist(t)
        on, last, kill = old.get(k) or [False, None, None]
        named = OWN_NAME.search(str(t.get("name") or "")) is not None
        ev = _d(r.get("kills")).get(k)
        if _int(ev) and (kill is None or ev > kill):
            kill, killed = ev, killed or ev > _d(r.get("rest")).get("since", now)
        elif named and kill is None:                    # named since the last look: it has killed; known by its name: some time ago
            fresh = k in old
            kill, killed = (now if fresh else 0), killed or fresh
        about = t.get("can_reach_dwarves") is not False and d is not None and d <= far
        recent = kill is not None and 0 <= now - kill < _c(cfg, "wild_fliers_kill_ticks")
        if about or recent:
            last = now
        if t["id"] == al.get("id") or t.get("can_reach_dwarves") is not False and (t["id"] in hit or (d is not None and d <= near) or recent
                                                        or about and (kill is not None or pack)):
            on = True
        elif on and not (_int(last) and 0 <= now - last < _c(cfg, "wild_fliers_hold_ticks")):
            on = False
        birds[k] = [bool(on), last, kill]
    r["b"] = dict(list(birds.items())[:KEEP])

    def hover(k):
        b = birds[k]
        return b[0] or _int(b[1]) and 0 <= now - b[1] < _c(cfg, "wild_fliers_hold_ticks")
    # the alarm's days for them, and the rest after
    up = s.get("civ_alert") is True and bool(getattr(memory, "ai_alert_raised", False))
    step = min(max(0, now - r["at"]), 3 * DAY) if _int(r.get("at")) else 0
    any_ = any(hover(k) for k in birds)
    used = r.get("used") or 0                       # (it goes down four times slower: a bird that comes and goes)
    r["used"] = used + step * bool(any_ or used) if up else max(0, used - step // 4)
    r["at"] = now
    rest = _d(r.get("rest"))
    rests = [x for x in _l(r.get("rests")) if _int(x) and 0 <= now - x < 84 * DAY]
    if rest and (killed and now - rest["since"] > DAY or now >= rest["till"]):
        rest = {}
        if killed:
            rests = []
        r["used"] = 0
    if rest and not any_ and _int(rest.get("in")) and now < rest["in"]:
        rest, rests, r["used"] = {}, rests[:-1], 0      # (0.119) gone within the keep-in: no work under the next that comes
    from planner_weather import _keep_in_mode, _spell
    if rest and _int(rest.get("in")) and now < rest["in"] and not _keep_in_mode(_spell(memory), now, cfg):
        rest, rests = {}, rests[:-1]                    # (cross-check) the keep-in was refused: the alarm's own days for them after all
    inside = _in_ok(s, memory, cfg)
    most = _c(cfg, "wild_fliers_in_alarm_days" if inside else "wild_fliers_alarm_days" if _burrow(s, cfg) else "wild_fliers_cap_days")
    if rest and al.get("attack") is True and al["tick"] > rest["since"]:
        rest = {}                                       # one at a civilian in the rest: a day of alarm, then the rest goes on
        r["used"] = max(0, min(most, _c(cfg, "wild_fliers_alarm_days")) - 1) * DAY
    if not rest and any_ and up and r["used"] >= most * DAY:
        rest = {"since": now, "till": now + _c(cfg, "wild_fliers_rest_days") * DAY * 2 ** min(len(rests), 1)}
        if inside:
            rest["in"] = now + max(0, _c(cfg, "wild_fliers_alarm_days") - most) * DAY
        rests.append(now)
    r["rest"], r["rests"] = rest, rests
    for t in rows:
        k = str(t["id"])
        t["flier_hover"], t["flier_near"] = bool(hover(k)), bool(birds[k][0]) and not rest
        t["flier_rest"] = bool(rest)
    # the last enemy that was none of them, for the gates
    from planner_core import great_present, held_off_threats, reachable_threats
    ours = {t["id"] for t in rows}
    others = [i for i in reachable_threats(s, _d(_d(s.get("settings")).get("traits")), cfg) if i not in ours] \
        or [t for t in held_off_threats(s) if t.get("id") not in ours]
    if others or great_present(s) or not _int(r.get("ground")) and _d(s.get("entrances")).get("armed"):
        r["ground"] = now
    r = {k: v for k, v in r.items() if v or k in ("at", "ground")}
    memory.alarm_gov = dict(_d(getattr(memory, "alarm_gov", None)), fliers=r)


# --- the alarm (features/f_alarm) ---------------------------------------------------------

def calm(s: dict, cfg, quiet: bool, ids: list) -> list:
    """Which of the alarm's enemies (its keys) are birds that hold it no longer: their days are
    over, or, the fort quiet, none of them about."""
    if not _c(cfg, "wild_fliers_on"):
        return []
    here = {str(t["id"]): t for t in _rows(s, cfg)}
    quiet = quiet or bool(_c(cfg, "wild_fliers_watch_on"))          # (0.113) flier_hover has its own day of waiting
    return [k for k in ids if k in here and (here[k].get("flier_rest") or quiet and not here[k].get("flier_hover"))]


def busy(s: dict, cfg) -> set:
    """The keys of the birds that are about: never "gone"."""
    return {str(t["id"]) for t in _rows(s, cfg) if t.get("flier_hover") and not t.get("flier_rest")} \
        if _c(cfg, "wild_fliers_on") else set()


def rest_words(s: dict, memory, cfg) -> str:
    rest = _d(_rec(memory).get("rest"))
    names = sorted({str(t.get("name") or "a bird") for t in _rows(s, cfg) if t.get("flier_rest") and t.get("flier_hover")})
    if not rest or not names:
        return ""
    return (f"{', '.join(names[:2])}{' and more' if len(names) > 2 else ''} may stay for months and the alarm has stood its days "
            f"for them: work goes on {'inside, the civilians kept in' if keep_in(s, memory, cfg) else 'near the gates'} (it sounds again for one that kills, or in {(rest['till'] - rest['since']) // DAY} days)")


def watch_mode(s: dict, memory, cfg) -> str:
    """What the game's own watch answers between two looks (arrivals_set `birds`)."""
    if not _c(cfg, "wild_fliers_on"):
        return "off"
    if _d(_rec(memory).get("rest")):
        return "attack"
    v = _d(_d(s.get("arrivals")).get("birds_watch")).get("v")       # (an older game side refuses 'wide')
    return "wide" if _c(cfg, "wild_fliers_watch_on") and _int(v) and v >= 2 else "on"


# --- the gates, the burrow ----------------------------------------------------------------

def only(s: dict, cfg, traits=None) -> bool:
    """Nothing but birds and bird folk is about: no gate is shut for them."""
    from planner_core import great_present, held_off_threats, reachable_threats
    if not (_c(cfg, "wild_fliers_on") and _c(cfg, "wild_fliers_gates_on")):
        return False
    ours = {t["id"] for t in _rows(s, cfg)}
    ids = reachable_threats(s, traits if traits is not None else _d(_d(s.get("settings")).get("traits")), cfg)
    return bool(ours and ids) and set(ids) <= ours and not great_present(s) \
        and all(t.get("id") in ours for t in held_off_threats(s))


def open_why(s: dict, memory, cfg, traits=None) -> str:
    """Why the armed gates open with birds still about ("" if not)."""
    from planner_core_base import abs_tick
    now, last = abs_tick(s), _rec(memory).get("ground")
    great = getattr(memory, "last_great_tick", None)
    if (not only(s, cfg, traits) or not _int(now) or not _int(last)
            or 0 <= now - last < _core(cfg, "alert_quiet_days", 3) * DAY
            or _int(great) and great and 0 <= now - great < _core(cfg, "alert_quiet_days_great", 7) * DAY):
        return ""
    return "only agitated birds are about, and they fly over a gate: open the gates (shut, they keep the citizens out)"


def work_near(s: dict, memory, cfg) -> list:
    """The birds the outdoor work is kept near the gates for."""
    return [t for t in _rows(s, cfg) if t.get("flier_hover")] if _c(cfg, "wild_fliers_on") else []
