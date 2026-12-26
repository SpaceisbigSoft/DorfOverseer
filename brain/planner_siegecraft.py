"""(0.112, 5.5) An army that opens a way of its own: what the fort does against each kind of it.

Every rule of a siege here rests on a shut gate: the enemies "held off", the alarm down behind it, the squads waiting
at it until drink runs out. DF 53's armies need no gate (from the wiki; NO GAME of ours has shown one of them yet, the
one real siege read had four with the role RAM and neither trolls nor engineers):

  digger    a troll with a great pick (worlds made since 53.01 only) cuts rock and constructed walls, slowly; down only
            after 84 days, sideways at once
  engineer  builds floors and stairs with blocks it carries: a moat or a cliff is no wall
  ram       breaks constructions and buildings, a raised bridge and a door among them
  breaker   a building destroyer (trolls, ogres): doors and hatches, not walls; planner_holdfast has the gate for it

What is done, from lua/ai-army-kinds.lua (`defence.army`: only those in sight, and the rock they are cutting):

  told      once a siege, which of them came with it and what they can do; once a place, where they cut and how far
            that is from the fort's inside (journal, and the note each cycle)
  manned    they cut within `defence_craft_tiles` of the inside: the free squads stand there before it opens, all at
            one narrow hole and not at a gate nobody comes to (planner_defence.man_the_hole). Moved only for a place
            farther than MOVED away; back to their gate once nobody cuts there any more
  alarm     no "every enemy left is held off outside" while they cut that near: up if it is down, and not lowered.
            An alarm the player took down stays down
  walled    after, by planner_defence.breach_rule: a plain wall at once (0.113; defence_mend_fast_on off: reinforced ones, 30 bars to spare)

Nothing is dug, built or raised here, and nobody is sent out: `defence_craft_on` is ON. Off: as before."""

from __future__ import annotations

from digest import _d, _l
from planner_core import TICKS_PER_DAY, abs_tick
from util import is_int as _is

CONFIG = {
    "defence_craft_on": True,
    "defence_craft_tiles": 10,         # rock between them and the inside: closer, and the squads stand behind it
}
MOVED = 5                               # tiles: another place
KEEP = TICKS_PER_DAY // 2               # nobody seen cutting this long: it is over (a digger falls back and returns)
KINDS = {"digger": ("with picks, who cut through rock and walls", "no shut gate stops them"),
         "ram": ("with a battering ram", "it breaks doors, walls and bridges"),
         "engineer": ("who build", "a moat is no wall to them"),
         "breaker": ("who break buildings", "a door or a hatch won't hold them")}


def on(cfg) -> bool:
    return bool(_d(cfg).get("defence_craft_on", True))


def army(s: dict) -> dict:
    """The section, or {} (not read, an older game side, or nobody of the kind)."""
    d = s.get("defence")
    a = _d(d.get("army")) if isinstance(d, dict) and "error" not in d and "defence" not in _d(s.get("_errors")) else {}
    return a if a.get("ok") is True else {}


def _spot(p) -> bool:
    return isinstance(p, dict) and all(_is(p.get(k)) for k in "xyz")


def _near(a: dict, b: dict) -> bool:
    return abs(a["z"] - b["z"]) <= 1 and max(abs(a["x"] - b["x"]), abs(a["y"] - b["y"])) <= MOVED


def cutting(s: dict) -> dict | None:
    """The place they cut nearest to the fort's inside: {x, y, z, to}; None: nobody does, or not near it."""
    rows = [r for r in _l(army(s).get("digs")) if _spot(r) and _spot(r.get("to")) and _is(r["to"].get("d"))]
    return min(rows, key=lambda r: r["to"]["d"], default=None)


def _mem(memory) -> dict:
    return memory.ext.setdefault("defence", {}) if isinstance(getattr(memory, "ext", None), dict) else {}


def _say(m: dict, line: dict) -> None:
    m["say"] = (_l(m.get("say")) + [dict({"kind": "siege"}, **line)])[-6:]


def _who(kinds: dict) -> str:
    return "; ".join(f"{kinds[k]} {KINDS[k][0]} ({KINDS[k][1]})" for k in KINDS if _is(kinds.get(k)) and kinds[k] > 0)


def note(s: dict, memory, cfg: dict) -> None:
    """Once a cycle: who came with this army, and the place the squads are to stand at. Written nowhere else."""
    _note(s, memory, cfg)
    from planner_defence import _hole
    m = _mem(memory)
    o = (_hole(s) if cfg.get("defence_breach_on", True) else None) or _d(m.get("dig_at"))
    from planner_siege_watch import invaders
    if on(cfg) and _spot(o) and invaders(s):
        m["wait"] = {k: o[k] for k in "xyz"}
    elif cfg.get("defence_siegeway_on") is True and cfg.get("defence_line_on") is True and (w := behind_line(s, memory)):
        m["wait"] = w                            # (0.114) not before the second line: there they would keep it down
    else:
        m.pop("wait", None)


def behind_line(s: dict, memory) -> dict | None:
    """(0.114 siegeway) The gate they come at has a second line that works: the first floor behind its bridge."""
    from planner_defence import line_at
    from planner_siege_watch import gate_they_come_at, invaders
    rows = invaders(s)
    e = gate_they_come_at(s, rows, memory)[0] if rows else None
    b = _d(_d(line_at(s, e) if e else None).get("way")).get("behind")
    return {k: b[k] for k in "xyz"} if _spot(b) and line_at(s, e).get("linked") is True else None


def _note(s: dict, memory, cfg: dict) -> None:
    m, now = _mem(memory), abs_tick(s)
    if not on(cfg):
        m.pop("dig_at", None)
        m.pop("kinds", None)
        return
    if not _is(now) or "defence" not in s or not army(s):
        at = _d(m.get("dig_at"))                 # (not read: what is known stands, a day; 0.118: for ever until then)
        if _is(now) and at and not 0 <= now - (at.get("tick") or 0) < TICKS_PER_DAY:
            m.pop("dig_at", None)
        return
    from planner_siege_watch import invaders
    if not invaders(s):
        m.pop("dig_at", None)
        if m.pop("kinds", None) is not None:
            m.pop("kinds_said", None)
        return
    # the most seen of each: they walk in over a while, and hide
    kinds = {k: max(int(_d(m.get("kinds")).get(k) or 0), n) for k, n in _d(army(s).get("kinds")).items() if k in KINDS and _is(n)}
    m["kinds"] = {**_d(m.get("kinds")), **kinds}
    new = [k for k in KINDS if m["kinds"].get(k) and k not in _l(m.get("kinds_said"))]
    if new:
        m["kinds_said"] = _l(m.get("kinds_said")) + new
        _say(m, {"what": "siege_kinds", "tick": now, "kinds": dict(m["kinds"]), "text": f"With this army come {_who({k: m['kinds'][k] for k in new})}"})
    c, at = cutting(s), _d(m.get("dig_at"))
    if c and c["to"]["d"] <= cfg.get("defence_craft_tiles", 10):
        if not (_spot(at) and _near(at, c["to"])):
            _say(m, {"what": "digging", "tick": now, "x": c["x"], "y": c["y"], "z": c["z"], "tiles": c["to"]["d"],
                     "text": f"They cut through the rock at x{c['x']} y{c['y']} z{c['z']}, {c['to']['d']} tile(s) from the inside of the "
                             f"fort: the squads wait for them at x{c['to']['x']} y{c['to']['y']}"})
            at = {k: c["to"][k] for k in "xyz"}
        m["dig_at"] = dict(at, tick=now, d=c["to"]["d"])
    elif at and not 0 <= now - (at.get("tick") or 0) < KEEP:
        m.pop("dig_at", None)


def dig_at(memory, cfg: dict) -> dict | None:
    """Where the squads are to stand: just inside of the place they cut at now."""
    at = _d(_mem(memory).get("dig_at")) if memory is not None else {}
    return at if on(cfg) and _spot(at) else None


def wait_at(memory) -> dict | None:
    """The hole, open or being cut, the squads wait at instead of a gate (planner_holdfast.siege_gate): both rules
    had the same squads, and sent them to and fro between the two."""
    w = _d(_mem(memory).get("wait")) if memory is not None else {}
    return dict(w) if _spot(w) else None


def dig_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    from planner_defence import _hole, man_the_hole
    at = dig_at(ctx.memory, ctx.cfg)
    if not at or _hole(s) and ctx.cfg["defence_breach_on"]:
        return                                   # (it is open: planner_defence.breach_rule)
    where = f"x{at['x']} y{at['y']} z{at['z']}"
    notes.append(f"besiegers cut through the rock {at.get('d')} tile(s) from the inside at {where}")
    man_the_hole(s, ctx, proposals, at, f"besiegers cut their way in, {at.get('d')} tile(s) of rock before {where}")


def no_wall(s: dict, memory, cfg: dict) -> str:
    """Why "held off outside" is not true now ("" if it is)."""
    at = dig_at(memory, cfg)
    return f"besiegers cut through the rock {at.get('d')} tile(s) from the inside of the fort" if at else ""


def alarm_up(s: dict, memory, cfg: dict) -> str:
    """The alarm up again: it came down on enemies held off, or never sounded for them."""
    if s.get("civ_alert") is not False or s.get("civ_alert_ready") is not True:
        return ""
    from planner_siege_watch import invaders
    gone = set(_l(getattr(memory, "alert_suppressed", None)))
    if {t["id"] for t in invaders(s)} <= gone:
        return ""                                # (the player took it down for every one of them)
    why = no_wall(s, memory, cfg)
    return why + ": the civilians to the shelter before they are through" if why else ""
