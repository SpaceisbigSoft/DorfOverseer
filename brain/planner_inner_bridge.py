"""Plan bridges inside the fort and record their milestones."""
from __future__ import annotations

from math import isfinite

from design_rules import mix_of, nearest_preset
from digest import _d, _l
from planner_core import TICKS_PER_DAY, Proposal, young_fort
from util import int_or_none as _int

# The numbers are guesses.
CONFIG = {
    "inner_bridge_on": True,
    "inner_bridge_raise_on": True,
    "inner_bridge_min_citizens": 50,
    "inner_bridge_fortification": 50,
    "inner_bridge_max": 1,
    "inner_bridge_links_max": 1,
    "inner_bridge_cooldown_ticks": 300,
    "inner_bridge_switch_cooldown_ticks": 300,
}


def section(s: dict) -> dict:
    s = _d(s)
    sec = _d(s.get("inner_bridges"))
    errors = s.get("_errors")
    if "error" in sec or "inner_bridges" in _d(errors) or "inner_bridges" in _l(errors):
        return {}
    return sec


def _rows(sec: dict) -> list[dict]:
    return [row for row in _l(sec.get("bridges")) if isinstance(row, dict)]


def _limit(cfg: dict, key: str) -> int:
    value = _int(_d(cfg).get(key))
    return CONFIG[key] if value is None else value


def _book(memory) -> dict:
    ext = _d(getattr(memory, "ext", None))
    book = ext.setdefault("inner_bridge", {})
    if not isinstance(book, dict):
        book = ext["inner_bridge"] = {}
    return book


def wants_one(traits: dict, citizens: int, cfg: dict) -> tuple[bool, str]:
    count = _int(citizens)
    if count is None or count < _limit(cfg, "inner_bridge_min_citizens"):
        return False, ""

    traits = _d(traits)
    slider = traits.get("fortification")
    numeric = type(slider) is int or (type(slider) is float and isfinite(slider))
    if numeric and slider >= _limit(cfg, "inner_bridge_fortification"):
        return True, f"Fortification {slider}"
    if not numeric and "fortification" in traits:
        traits = traits.copy()
        del traits["fortification"]

    try:
        mixed = mix_of(traits)
        kind = mixed[0][0] if mixed else nearest_preset(traits)
    except (AttributeError, IndexError, KeyError, OverflowError, TypeError, ValueError):
        return False, ""
    if kind in ("War-hold", "Hermit hold"):
        return True, f"{kind} with {count} dwarves"
    return False, ""


def gates_need(s: dict, cfg: dict, memory) -> int:
    from planner_mechanisms import mechanism_demand

    return sum(
        _int(n) or 0
        for what, n, _ in mechanism_demand(_d(s), _d(cfg), memory)
        if what in ("were cells", "gates", "kill zones")
    )


def mechanisms_ahead(s: dict, memory) -> tuple[int, str]:
    sec = section(s)
    if _d(sec.get("switches")).get("on") is not True:
        return 0, ""

    rows = _rows(sec)
    pending = [row for row in rows if row.get("state") not in ("ready", "up", "given_up")]
    n = sum(_int(row.get("mechanisms")) or 0 for row in pending)
    book = _d(_d(getattr(memory, "ext", None)).get("inner_bridge"))
    if not pending and book.get("wanted") is True and not any(row.get("who") == "neck" for row in rows):
        n = 3
    return (n, "a bridge inside the fort: its lever and link") if n > 0 else (0, "")


def switch_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    sec = section(s)
    if not sec:
        return
    cfg = _d(ctx.cfg)
    have = _d(sec.get("switches"))
    on = bool(cfg.get("inner_bridge_on", CONFIG["inner_bridge_on"]))
    want = {"on": on, "raise": on and bool(cfg.get("inner_bridge_raise_on", CONFIG["inner_bridge_raise_on"]))}
    if any((have.get(key) is True) != value for key, value in want.items()):
        proposals.append(Proposal(
            "inner_bridge_switch", {"type": "inner_bridge_switch", "switches": want},
            "the switches of the bridges inside the fort as the settings have them", 6,
        ))


def off(s: dict, ctx, proposals: list, notes: list) -> None:
    have = _d(section(s).get("switches"))
    if have.get("on") is True or have.get("raise") is True:
        proposals.append(Proposal(
            "inner_bridge_switch", {"type": "inner_bridge_switch", "switches": {"on": False, "raise": False}},
            "switch off the bridges inside the fort", 1,
        ))


def rule(s: dict, ctx, proposals: list, notes: list) -> None:
    s = _d(s)
    sec = section(s)
    cfg = _d(ctx.cfg)
    if _d(sec.get("switches")).get("on") is not True or not cfg.get("inner_bridge_on", CONFIG["inner_bridge_on"]):
        return

    m = _book(ctx.memory)
    rows = _rows(sec)
    traits = _d(ctx.traits)
    want, why = wants_one(traits, ctx.citizens, cfg)
    necks = sum(row.get("who") == "neck" for row in rows)
    refusal = _d(_d(sec.get("refused")).get("neck"))
    refused = (_int(refusal.get("retry_days")) or 0) > 0
    m["wanted"] = want and necks == 0 and not refused and _limit(cfg, "inner_bridge_max") > 0
    if refused:
        reason = refusal.get("why")
        if not isinstance(reason, str) or not reason:
            reason = "no reason reported"
        notes.append(f"no place for a bridge inside the fort: {reason}")

    from planner_siege_lane import _links_short, lane_quiet

    if young_fort(s, cfg) or not lane_quiet(s, ctx.memory, traits, cfg) or _links_short(s):
        return

    unfinished = []
    for row in rows:
        state = row.get("state")
        if state in ("asked", "building") or (state == "ready" and row.get("stage") == "neck"):
            bridge_id = _int(row.get("id"))
            if bridge_id is not None:
                unfinished.append((bridge_id, row))

    if unfinished:
        bridge_id, row = min(unfinished, key=lambda entry: entry[0])
        stage = row.get("stage")
        gates = gates_need(s, cfg, ctx.memory)
        need = _int(row.get("mechanisms")) or 0
        free = _int(_d(s.get("entrances")).get("free_mechanisms"))
        if need > 0 and (stage == "link" or row.get("wants") == "lever") and free is not None and free < need + gates:
            notes.append("a bridge inside the fort waits for mechanisms: the gates come first")
            return

        asked = _d(m.get("asked"))
        key = str(bridge_id)
        previous = _int(asked.get(key))
        now = _int(ctx.now)
        # the same step asked for three times running gets nowhere: once a day from then on
        same = _l(m.get("same"))
        tries = (_int(same[2]) or 0) if len(same) == 3 and same[:2] == [bridge_id, stage] else 0
        if (row.get("wait") or tries >= 3) and previous is not None and now is not None and 0 <= now - previous < TICKS_PER_DAY:
            return
        if now is not None:
            asked[key] = now
            m["asked"] = asked
        m["same"] = [bridge_id, stage, tries + 1]

        text = "a bridge inside the fort, its lever on the safe side"
        if isinstance(stage, str) and stage:
            text += f" ({stage})"
        proposals.append(Proposal(
            "inner_bridge", {"type": "inner_bridge", "op": "step", "id": bridge_id, "gates": gates}, text, 5,
        ))
    elif m["wanted"] and necks < _limit(cfg, "inner_bridge_max"):
        proposals.append(Proposal(
            "inner_bridge", {"type": "inner_bridge", "op": "search"}, f"look for a bridge inside the fort: {why}", 5,
        ))
    elif (_int(sec.get("links")) or 0) > 0:
        links = sum(isinstance(who, str) and who.startswith("link:") for who in (row.get("who") for row in rows))
        if links < _limit(cfg, "inner_bridge_links_max"):
            proposals.append(Proposal(
                "inner_bridge", {"type": "inner_bridge", "op": "links"}, "ask for links for bridges inside the fort", 5,
            ))


def note(s: dict, memory, cfg: dict) -> list:
    sec = section(s)
    if not sec:
        return []

    m = _book(memory)
    first = not isinstance(m.get("seen"), dict)
    previous = _d(m.get("seen"))
    seen = {}
    lines = [line for line in _l(m.get("say")) if isinstance(line, str)]
    for row in _rows(sec):
        bridge_id = _int(row.get("id"))
        state = row.get("state")
        if bridge_id is None or state not in ("asked", "building", "testing", "ready", "up", "given_up"):
            continue
        key = str(bridge_id)
        seen[key] = state
        before = previous.get(key)
        if state == "ready" and not first and before not in ("ready", "up"):
            x, y = _int(row.get("x")), _int(row.get("y"))
            where = f" at x{x} y{y}" if x is not None and y is not None else ""
            lines.append(f"a bridge now stands inside the fort{where}, its lever on the safe side")
        elif state == "given_up" and before != "given_up":
            reason = row.get("given_up")
            if isinstance(reason, dict):
                reason = reason.get("why")
            suffix = f": {reason}" if isinstance(reason, str) and reason else ""
            lines.append(f"a bridge inside the fort was given up{suffix}")
    m["seen"] = seen

    last = _d(sec.get("last"))
    tick = _int(last.get("tick"))
    up = last.get("up")
    if tick is not None and tick != _int(m.get("last")) and isinstance(up, bool):
        motion = "raised" if up else "let down"
        reason = last.get("why")
        suffix = f": {reason}" if isinstance(reason, str) and reason else ""
        lines.append(f"a bridge inside the fort was {motion}{suffix}")
        m["last"] = tick
    m["say"] = lines[-6:]
    return []


def journal(s: dict, memory) -> list[dict]:
    m = _d(_d(getattr(memory, "ext", None)).get("inner_bridge"))
    return [{"kind": "defence", "text": line} for line in _l(m.pop("say", None)) if isinstance(line, str)]
