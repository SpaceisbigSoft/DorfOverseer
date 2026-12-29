"""(0.119) A peaceful fort shut in for a week by a beast that stays: at good odds its guard goes out.

The Monastery, spring 253: an ettin over the roof, 63 days shut in, and ten axemen worth 27.6 against its 15.4 (1.8x) stood by, for the
preset brings the Rules line "Squads attack: never". The owner, 15 Nov: the most peaceful fort too "need[s] to be able to launch offensive
action against invaders", at even odds or better, beasts too.

  whose   only the preset's "never" (the Monastery's own): one set by hand on the Rules tab or by a request stands
          (`attack_policy_own`, lua/ai-overseer-settings-presets own_rule), and so does "never" under any other preset
  when    the same enemy outside for `shut_in_days`, the AI's gates shut on it; a day out of sight breaks nothing off. (The owner,
          28 Dec 18:02: no hiding from a beast they can kill) a great beast, door-breaker or flier with no army: `shut_in_beast_days`
  odds    every squad fit to go, as many as stand together, by the weapons they hold, against ALL who are outside (planner_war_hold._ratio):
          from `shut_in_ratio` on. After that the usual rules of "ordinary" judge each order, call back and rest as in any fort
  over    nobody of them left, or the odds under even with no squad out at them; not again for a day

While it is so settings.attack_policy_now = "ordinary" stands in the report, read by planner_core.player_rules. The setting itself is not
touched, and planner_hunt asks that: no hunts. State: memory.ext["shut_in"] = {foes: {id: [since, last]}, on, off}."""

from __future__ import annotations

from digest import _d, _l
from planner_core import TICKS_PER_DAY, abs_tick
from util import is_int as _int

CONFIG = {"shut_in_on": True, "shut_in_days": 7, "shut_in_beast_days": 0.25, "shut_in_ratio": 1.25}
KEY, PRESET = "shut_in", "Monastery"


def _own_cfg(cfg, k):
    v = cfg.get(k) if isinstance(cfg, dict) else None
    return CONFIG[k] if v is None else v


def presets_never(s: dict) -> bool:
    st = _d(s.get("settings"))
    return st.get("attack_policy") == "never" and st.get("preset") == PRESET and st.get("attack_policy_own") is not True


def _outside(s: dict, memory, cfg: dict) -> list:
    """The enemies outside that keep a fort shut: none in the caverns or inside, no wild animal, nobody who waits to talk."""
    from planner_core import held_off_threats, reachable_threats
    from planner_core_threats import wildlife_threat
    from planner_holdfast import _inside_ids
    from planner_parley import held_ids
    skip = _inside_ids(s) | held_ids(s, memory, cfg)
    want = {t.get("id") for t in held_off_threats(s)} | set(reachable_threats(s, _d(_d(s.get("settings")).get("traits")), cfg))
    return [t for t in _l(s["others_on_map"].get("threats")) if isinstance(t, dict) and _int(t.get("id")) and t["id"] in want
            and t["id"] not in skip and not t.get("caged") and not wildlife_threat(t) and t.get("in_fort") is not True
            and not str(t.get("layer") or "").startswith("Cavern")]


def odds(s: dict, memory, cfg: dict, rows: list) -> float:
    from planner_lastout import fit
    from planner_muster import held_view
    from planner_recall_hold import together_view
    from planner_war_hold import _ratio
    return _ratio(s, memory, rows, [held_view(together_view(s, q)) for q in fit(s, cfg, [t["id"] for t in rows])])


def note(s: dict, memory, cfg: dict) -> str:
    """Once a cycle, before planning. What is said of it ("": nothing)."""
    ext, now, st = getattr(memory, "ext", None), abs_tick(s), s.get("settings")
    if isinstance(st, dict):
        st.pop("attack_policy_now", None)
    if not isinstance(ext, dict) or not _int(now):
        return ""
    if not _own_cfg(cfg, "shut_in_on") or not isinstance(st, dict) or not presets_never(s):
        if isinstance(st, dict) and "settings" not in _d(s.get("_errors")):
            ext.pop(KEY, None)
        return ""
    rec = dict(_d(ext.get(KEY)))
    if ({"others_on_map", "entrances", "military"} & set(_d(s.get("_errors")))
            or not all(isinstance(s.get(k), dict) for k in ("others_on_map", "entrances", "military"))):
        if _int(rec.get("on")):
            st["attack_policy_now"] = "ordinary"         # not read: as it was
        return ""
    from planner_gates_lockdown import ai_gates_shut
    from planner_lastout import army, hard, out_on
    rows, shut = _outside(s, memory, cfg), ai_gates_shut(s, memory)
    foes = {k: v for k, v in _d(rec.get("foes")).items() if isinstance(v, list) and len(v) == 2 and all(_int(x) for x in v)
            and 0 <= now - v[1] <= TICKS_PER_DAY and v[0] <= now}
    for t in rows:
        k = str(t["id"])
        if k in foes or shut:
            foes[k] = [_d(foes).get(k, [now])[0], now]
    days = max(((now - v[0]) / TICKS_PER_DAY for v in foes.values()), default=0)
    out, on, off = out_on(s, [t["id"] for t in rows]), _int(rec.get("on")), rec.get("off")
    # (each by its own clock: a troll come today isn't six days here because a goblin is)
    alone = not army(s, cfg)
    due = any(str(t["id"]) in foes and (now - foes[str(t["id"])][0]) / TICKS_PER_DAY >= _own_cfg(
        cfg, "shut_in_beast_days" if alone and hard(t) else "shut_in_days") for t in rows)
    r = odds(s, memory, cfg, rows) if rows and (on or due) else 0.0
    if on and (not foes or rows and not out and r < 1.0):
        on = False
        rec.update(off=now)
        rec.pop("on", None)
    elif (not on and due and r >= _own_cfg(cfg, "shut_in_ratio")
          and not (_int(off) and 0 <= now - off < TICKS_PER_DAY)):
        on = True
        rec["on"] = now
    if foes or on:
        ext[KEY] = dict(rec, foes=foes)
    else:
        ext.pop(KEY, None)
    if not on:
        return ""
    st["attack_policy_now"] = "ordinary"
    names = ", ".join(sorted({str(t.get("name") or "an enemy") for t in rows}))[:80] or "the enemy outside"
    return (f"shut in for {days:.0f} day(s) by {names}: the guard may go out ({r:.1f}x all of them), though this kind of fort sends "
            "nobody as a rule")
