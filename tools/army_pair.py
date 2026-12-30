import argparse
import json
import math
import re
from collections import Counter
from pathlib import Path

GATE = 6
_NAMES = ("armies", "armies_late")
_FOUGHT = ("held", "breached", "fail")
_RULE_END = "One pair settles nothing by itself: gates_first_on stays on."


def _object(value):
    return value if isinstance(value, dict) else {}


def _items(value):
    return value if isinstance(value, (list, tuple)) else ()


def _label(value, fallback="unknown"):
    return value if isinstance(value, str) and value.strip() else fallback


def _count(value, fallback=0):
    return value if type(value) is int and value >= 0 else fallback


def _days(value):
    if type(value) not in (int, float):
        return 0.0
    try:
        days = float(value)
    except OverflowError:
        return 0.0
    return days if 0 <= days < math.inf else 0.0


def _read_object(path):
    try:
        value = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, RecursionError):
        return None
    return value if isinstance(value, dict) else None


def load(night, name):
    try:
        night = Path(night)
    except (TypeError, ValueError):
        return None
    if not isinstance(name, str):
        return None

    # (0.120) Prefer a readable second game, including a void game.
    for folder in (night / f"{name}-again", night / name):
        game = _read_object(folder / f"{name}.json")
        if game is not None:
            break
    else:
        return None

    outcome = game.get("outcome")
    if outcome == "pass":
        ended = "passed"
    elif outcome == "fail":
        ended = "failed"
    else:
        beside = _object(_read_object(folder / "beside.json"))
        reasons = _items(game.get("reasons"))
        first = _label(reasons[0] if reasons else None, "reason not recorded")
        ended = f"no verdict: {_label(beside.get('stopped'), first)}"

    fought, left_out = [], []
    for part in _items(game.get("parts")):
        if isinstance(part, dict):
            kind = _label(part.get("kind"))
            if kind in _FOUGHT:
                fought.append(part)
            else:
                left_out.append(f"{_label(part.get('name'))} ({kind})")
    return {"name": name, "folder": folder, "ended": ended, "fought": fought, "left_out": left_out}


def _coords(value):
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        return None
    if all(type(axis) is int or (type(axis) is float and math.isfinite(axis)) for axis in value):
        return value
    return None


def place(death, part, gates):
    death = _object(death)
    cause = _label(death.get("cause"), "").upper()
    death_class = death.get("class")
    if death_class == "thirst_inside" or cause in ("THIRST", "HUNGER"):
        return "not in the siege"
    if death_class == "stress_insanity" and not _label(death.get("killer"), ""):
        return "not in the siege"
    if cause == "DRAWBRIDGE":
        return "own bridge"

    where = _coords(death.get("where"))
    if where is None:
        return "not read"

    death_id = death.get("id")
    if type(death_id) is int:
        how = _object(_object(part).get("how"))
        for entry in _items(how.get("lost")):
            entry = _object(entry)
            entry_id = entry.get("id")
            if type(entry_id) is int and entry_id == death_id:
                out = _object(entry.get("last")).get("out")
                if out is False:
                    return "inside"
                if out is True:
                    break

    x, y, z = where
    for gate in _items(gates):
        coords = _coords(gate)
        if coords is not None:
            gx, gy, gz = coords
            if gx - GATE <= x <= gx + GATE and gy - GATE <= y <= gy + GATE and gz - GATE <= z <= gz + GATE:
                return "at a gate"
    return "in the field"


def tally(parts, gates):
    total = {
        "n": 0, "came": 0, "killed": 0, "dead": 0, "soldiers_dead": 0,
        "civilians_dead": 0, "shut_out": 0, "days_shut": 0.0, "held": 0, "of": 0,
    }
    places = Counter()
    for part in _items(parts):
        if not isinstance(part, dict):
            continue
        deaths = [death for death in _items(part.get("deaths")) if isinstance(death, dict)]
        total["n"] += 1
        total["came"] += _count(part.get("army"))
        total["killed"] += _count(part.get("killed"))
        total["dead"] += _count(part.get("lost"), len(deaths))
        total["days_shut"] += _days(part.get("days_shut"))
        if part.get("variant") != "inside":
            total["of"] += 1
            total["held"] += part.get("kind") == "held"

        for death in deaths:
            total["soldiers_dead"] += death.get("soldier") is True
            total["civilians_dead"] += death.get("soldier") is False
            total["shut_out"] += death.get("class") == "stranded"
            places[place(death, part, gates)] += 1

    total["places"] = dict(places)
    return total


def rule(new, late):
    if min(new["n"], late["n"]) < 6:
        words = f"Shut first fought {new['n']} and shut late fought {late['n']}. Each needs at least 6 battles."
        return "VOID", f"{words} {_RULE_END}"

    difference = new["dead"] - late["dead"]
    shut_out = new["shut_out"]
    deaths = f"Shut first had {new['dead']} dead and shut late had {late['dead']} dead"
    stranded = f"Shut first had {shut_out} shut out"
    against = []
    if difference >= 15:
        against.append(f"{deaths}, a difference of {difference}.")
    if shut_out >= 5:
        against.append(f"{stranded}, meeting the threshold of 5.")
    if against:
        return "AGAINST", " ".join([*against, _RULE_END])
    if difference <= -15:
        words = f"{deaths}, {-difference} fewer with the gate shut first. {stranded}, below the threshold of 5."
        return "FOR", f"{words} {_RULE_END}"

    # (0.120) The game file does not give the number of enemies inside the fort.
    words = f"{deaths}. {stranded}. The number of enemies inside the fort was not read."
    return "NOT SHOWN", f"{words} {_RULE_END}"


def _dead_text(total):
    soldiers = total["soldiers_dead"]
    civilians = total["civilians_dead"]
    details = [f"{soldiers} soldiers", f"{civilians} civilians"]
    unclassified = total["dead"] - soldiers - civilians
    if unclassified > 0:
        details.append(f"{unclassified} unclassified")
    return f"dead {total['dead']} ({', '.join(details)})"


def _places_text(total):
    return ", ".join(f"{location} {count}" for location, count in sorted(total["places"].items())) or "none recorded"


def table(game, gates):
    lines = []
    for part in game["fought"]:
        total = tally([part], gates)
        lines.append(
            f"{_label(part.get('name'))} | {_label(part.get('variant'))} | {part['kind']} | "
            f"came {total['came']} | killed {total['killed']} | soldiers at start {_count(part.get('soldiers'))} | "
            f"{_dead_text(total)} | where: {_places_text(total)}"
        )
    if game["left_out"]:
        lines.append("left out: " + ", ".join(game["left_out"]))
    return lines


def _report(night, gates):
    games = [load(night, name) for name in _NAMES]
    lines = []
    for name, game in zip(_NAMES, games):
        if game is None:
            lines.append(f"{name}: no readable game file")
            continue
        ended = game["ended"]
        if ended.startswith("no verdict: "):
            reason = ended[len("no verdict: "):]
            lines.append(f"{name} ended without a verdict: {reason}; its {len(game['fought'])} battles fought are read")
        else:
            lines.append(f"{name}: {ended}")
        lines.extend(table(game, gates))

    new, late = games
    if new is None or late is None:
        return lines, 2 if new is None and late is None else 0

    n = min(len(new["fought"]), len(late["fought"]))
    totals = [tally(game["fought"][:n], gates) for game in games]
    for name, total in zip(_NAMES, totals):
        lines.append(
            f"{name} (first {n} battles): came {total['came']} | killed {total['killed']} | {_dead_text(total)} | "
            f"shut out {total['shut_out']} | days shut {total['days_shut']:g} | held {total['held']}/{total['of']} | "
            f"where: {_places_text(total)}"
        )
    sign, words = rule(*totals)
    lines.append(f"{sign}: {words}")
    return lines, 0


def read(night, gates=()):
    lines, _ = _report(night, gates)
    return lines


def gates_from(text):
    if not isinstance(text, str):
        raise ValueError("gate coordinates must be text")
    if not text.strip():
        return []
    gates = []
    for gate in text.split(";"):
        fields = [field.strip() for field in gate.split(",")]
        if len(fields) != 3 or any(not re.fullmatch(r"[+-]?[0-9]+", field) for field in fields):
            raise ValueError("each gate needs three integer coordinates")
        gates.append([int(field) for field in fields])
    return gates


def main(argv=None):
    parser = argparse.ArgumentParser(description="Read a pair of armies games.")
    parser.add_argument("night", type=Path)
    parser.add_argument("--gates", type=gates_from, default=(), metavar="x,y,z;...")
    args = parser.parse_args(argv)
    lines, status = _report(args.night, args.gates)
    print(*lines, sep="\n")
    return status


if __name__ == "__main__":
    raise SystemExit(main())
