"""Compare fort plans before and after a wave."""

from __future__ import annotations

import argparse
import glob
import json
import multiprocessing
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import fmean, median

TOOLS = str(Path(__file__).resolve().parent)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

import plan_likeness
import plan_noise
import plan_walks

MEASURES = (
    ("forts", "forts drawn"),
    ("failed", "forts failed"),
    ("beds", "beds"),
    ("two_ways", "beds with two ways out, %"),
    ("blind", "blind ends"),
    ("detours", "detours"),
    ("far", "longest walk from a bed"),
    ("near_ore", "beds near ore, %"),
    ("ore_largest", "largest ore body"),
    ("later_cuts", "beds with later digging near, %"),
    ("links", "links standing"),
    ("main_stair", "main stair, wide"),
    ("second_stair", "second stair, wide"),
    ("farm", "first farm day"),
    ("no_farm", "forts without a farm"),
    ("dry", "days without drink"),
    ("hungry", "days without food"),
)
MEANS = ("beds", "blind", "detours", "far", "links", "main_stair", "second_stair", "dry", "hungry")
SHARES = ("two_ways", "near_ore", "later_cuts")
WHOLE = ("forts", "failed", "ore_largest", "farm", "no_farm")


def type_of(stem):
    land, _, rest = stem.partition("-")
    kind, _, seed = rest.rpartition("-")
    return land, kind.replace("_", " ") or "unknown", seed


def _get(obj, key):
    return obj.get(key) if isinstance(obj, dict) else None


def _int_at(obj, key):
    value = _get(obj, key)
    return value if type(value) is int else None


def refusals(land):
    counts = Counter()                    # ("section ...": a report the older code lacks, no action)
    if isinstance(land, dict):
        for key, answer in land.items():
            if not isinstance(key, str) or key.endswith(": yes"):
                continue
            words = key.partition(":")[0].split(maxsplit=1)
            if words and words[0] != "section" and isinstance(answer, list) and len(answer) >= 2 and type(answer[1]) is int:
                counts[words[0]] += answer[1]
    return counts


def _farm_days(days):
    if not isinstance(days, list):
        return None, None
    unknown_fields = False
    for report in days:
        fields = _int_at(report, "fields")
        if fields is None:
            unknown_fields = True
        elif fields > 0:
            return None if unknown_fields else _int_at(report, "day"), 0
    return None, None if unknown_fields else 1


def _drawing_of(stem, fort):
    drawing = _get(fort, "drawing")
    if not isinstance(drawing, dict) or "failed" in fort:
        return None
    return {**drawing, "name": stem}


def _ints(value, length):
    return isinstance(value, (list, tuple)) and len(value) == length and all(type(part) is int for part in value)


def _level_shape(level):
    if _int_at(level, "z") is None or type(level.get("outside")) is not bool:
        return False
    if level["outside"]:
        return True
    rows = level.get("rows")
    return (
        _int_at(level, "x") is not None
        and _int_at(level, "y") is not None
        and isinstance(rows, list)
        and all(isinstance(line, str) for line in rows)
    )


def _plan_shape(drawing):
    levels, marks = drawing.get("levels"), drawing.get("marks")
    return (
        isinstance(levels, list)
        and all(_level_shape(level) for level in levels)
        and isinstance(marks, list)
        and all(_int_at(mark, "z") is not None and isinstance(mark.get("kind"), str) for mark in marks)
    )


def _ground_shape(level):
    return all(runs is None or isinstance(runs, list) and all(_ints(span, 3) for span in runs) for runs in (level.get("land"), level.get("planned")))


def _measure_drawing(row, drawing):
    if not _plan_shape(drawing):
        return
    inner = [level for level in drawing["levels"] if not level["outside"]]
    marks = drawing["marks"]
    if any(_int_at(mark, field) is None for mark in marks for field in ("x1", "y1", "x2", "y2")):
        return

    if _ints(drawing.get("stair"), 2) and all(_int_at(level, "elev") is not None for level in inner):
        walks = plan_walks.measure(drawing)
        for key in ("beds", "blind", "detours"):
            row[key] = walks[key]
        if walks["far"] >= 0:
            row["far"] = walks["far"]
        row["two_ways"] = (walks["beds"] - walks["one_way"], walks["beds"])

    if all(_ground_shape(level) for level in inner):
        noise = plan_noise.measure(drawing)
        row["ore_largest"] = noise["largest"]
        for key in ("near_ore", "later_cuts"):
            row[key] = (noise[key], noise["beds"])


def row_of(stem, fort):
    drawing = _drawing_of(stem, fort)
    row = {"name": stem, "type": type_of(stem)[1], "failed": drawing is None}
    if drawing is None:
        return row

    _measure_drawing(row, drawing)
    links = drawing.get("links")
    if isinstance(links, list) and all(isinstance(_get(link, "state"), str) for link in links):
        row["links"] = sum(link["state"] == "open" for link in links)
    stairs = _get(fort.get("end"), "stairs")
    row["main_stair"] = _int_at(_get(stairs, "main"), "wide")
    row["second_stair"] = _int_at(_get(stairs, "second"), "wide")
    row["farm"], row["no_farm"] = _farm_days(fort.get("days"))
    row["dry"] = _int_at(fort, "dry")
    row["hungry"] = _int_at(fort, "hungry")
    row["refused"] = refusals(fort.get("land"))
    return row


def _values(rows, key):
    return [row[key] for row in rows if row.get(key) is not None]


def rolled(rows):
    rows = list(rows)
    drawn = [row for row in rows if not row["failed"]]
    result = {"forts": len(drawn), "failed": len(rows) - len(drawn)}
    for key in MEANS:
        values = _values(drawn, key)
        result[key] = fmean(values) if values else None
    for key in SHARES:
        counts = _values(drawn, key)
        total = sum(beds for _, beds in counts)
        result[key] = sum(count for count, _ in counts) / total if total else None
    result["ore_largest"] = max(_values(drawn, "ore_largest"), default=None)
    days = _values(drawn, "farm")
    result["farm"] = median(days) if days else None
    result["no_farm"] = sum(_values(drawn, "no_farm"))
    return result


def _refused_means(rows):
    counts = Counter()
    for row in rows:
        counts.update(row.get("refused", {}))
    return counts


def _refused_report(before, after, before_count, after_count):
    old_counts, new_counts = _refused_means(before), _refused_means(after)
    actions = []
    for action in old_counts.keys() | new_counts.keys():
        old = old_counts[action] / before_count if before_count else None
        new = new_counts[action] / after_count if after_count else None
        if max(old or 0, new or 0) >= 0.5:
            change = abs((new or 0) - (old or 0))
            actions.append((change, action, old, new))
    actions.sort(key=lambda item: (-item[0], item[1]))
    return {action: {"before": old, "after": new} for _, action, old, new in actions[:8]}


def _by_type(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row["type"]].append(row)
    return groups


def _summary(before_rows, after_rows):
    before, after = _by_type(before_rows), _by_type(after_rows)
    kinds = sorted((before.keys() | after.keys()) - {"all"})
    summary = {"before": {}, "after": {}, "refused": {}}
    for kind in (*kinds, "all"):
        old_rows = before_rows if kind == "all" else before[kind]
        new_rows = after_rows if kind == "all" else after[kind]
        old, new = rolled(old_rows), rolled(new_rows)
        summary["before"][kind] = old
        summary["after"][kind] = new
        summary["refused"][kind] = _refused_report(old_rows, new_rows, old["forts"], new["forts"])
    return summary


def _cells(key, label, old, new):
    scale = 100 if key in SHARES else 1
    places = 0 if key in WHOLE else 1
    before = "-" if old is None else f"{old * scale:.{places}f}"
    after = "-" if new is None else f"{new * scale:.{places}f}"
    delta = ""
    if old is not None and new is not None and before != after:
        delta = f"{(new - old) * scale:+.{places}f}"
    return label, before, after, delta


def _table(summary, before_rows, after_rows):
    lines = []
    for kind, old in summary["before"].items():
        new = summary["after"][kind]
        cells = [
            _cells(key, label, old[key], new[key])
            for key, label in MEASURES
            if key != "failed" or old[key] or new[key]
        ]
        for action, values in summary["refused"][kind].items():
            cells.append(_cells("refused", f"refused: {action}", values["before"], values["after"]))

        label_width, before_width, after_width = (max(map(len, column)) for column in list(zip(*cells))[:3])
        lines.append(f"== {kind}")
        for label, before, after, delta in cells:
            line = f"  {label:<{label_width}}   {before:>{before_width}} -> {after:>{after_width}}"
            lines.append(f"{line}   {delta}" if delta else line)

    before_names = {row["name"] for row in before_rows}
    after_names = {row["name"] for row in after_rows}
    if before_names != after_names:
        only_before = ", ".join(sorted(before_names - after_names)) or "-"
        only_after = ", ".join(sorted(after_names - before_names)) or "-"
        lines.append(f"only before: {only_before}, only after: {only_after}")
    return "\n".join(lines)


def table(before_rows, after_rows):
    before_rows, after_rows = list(before_rows), list(after_rows)
    return _table(_summary(before_rows, after_rows), before_rows, after_rows)


def _read_fort(path):
    try:
        with path.open(encoding="utf-8") as source:
            return json.load(source)
    except (OSError, ValueError, RecursionError):
        return None


def _worker(filename):
    path = Path(filename)
    return row_of(path.stem, _read_fort(path))


def _folders(patterns):
    folders = {}
    for pattern in patterns:
        literal = Path(pattern)
        matches = [literal] if literal.is_dir() else [
            Path(name) for name in sorted(glob.glob(pattern, recursive=True)) if Path(name).is_dir()
        ]
        if not matches:
            raise ValueError(f"no folders found for {pattern!r}")
        for path in matches:
            folders.setdefault(path.resolve(), path)
    return list(folders.values())


def _type_key(name):
    return name.replace("_", " ").casefold()


def _fort_paths(folders, wanted):
    paths = []
    for folder in folders:
        try:
            entries = sorted(folder.iterdir())
        except OSError as error:
            print(f"cannot list {folder}: {error}", file=sys.stderr)
            continue
        for path in entries:
            if path.suffix.lower() != ".json" or path.name.lower() == "drawings.json" or path.is_dir():
                continue
            if not wanted or _type_key(type_of(path.stem)[1]) in wanted:
                paths.append(path)
    return paths


def _alike_lines(side, paths, rows):
    by_folder = defaultdict(list)
    for path, row in zip(paths, rows):
        if row["failed"]:
            continue
        drawing = _drawing_of(path.stem, _read_fort(path))
        if drawing is not None and _plan_shape(drawing) and _ints(drawing.get("stair"), 2):
            drawing["levels"] = [level for level in drawing["levels"] if not level["outside"]]
            by_folder[path.parent].append(drawing)

    lines = []
    count = 0
    highest = 0.0
    for drawings in by_folder.values():
        for what in ("bedroom", "main"):
            for (a, b), score in plan_likeness._pair_scores(drawings, what, same_land=True):
                count += 1
                highest = max(highest, score)
                if score > 0.5:
                    lines.append(f"alike ({side}): {a} and {b} {score:.2f} ({what})")
    return lines or [f"alike: none of {count} pairs over 0.5 (highest {highest:.2f})"]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", nargs="+", required=True, metavar="F")
    parser.add_argument("--after", nargs="+", required=True, metavar="F")
    parser.add_argument("--type", nargs="+", action="extend", default=[], metavar="NAME")
    parser.add_argument("--jobs", type=int, default=min(8, os.cpu_count() or 1), metavar="N")
    parser.add_argument("--json", dest="output", type=Path, metavar="OUT")
    parser.add_argument("--no-likeness", action="store_true")
    args = parser.parse_args(argv)
    if args.jobs < 1:
        print("--jobs must be at least 1", file=sys.stderr)
        return 2

    try:
        before_folders, after_folders = _folders(args.before), _folders(args.after)
    except (ValueError, OSError) as error:
        print(error, file=sys.stderr)
        return 2

    wanted = {_type_key(name) for name in args.type}
    before_paths = _fort_paths(before_folders, wanted)
    after_paths = _fort_paths(after_folders, wanted)
    filenames = [str(path) for path in (*before_paths, *after_paths)]
    if args.jobs == 1 or not filenames:
        rows = list(map(_worker, filenames))
    else:
        with multiprocessing.Pool(args.jobs) as pool:
            rows = pool.map(_worker, filenames)

    before, after = rows[:len(before_paths)], rows[len(before_paths):]
    summary = _summary(before, after)
    before_names = ", ".join(folder.name for folder in before_folders)
    after_names = ", ".join(folder.name for folder in after_folders)
    print(f"before: {len(before)} forts of {before_names}; after: {len(after)} forts of {after_names}")
    print(_table(summary, before, after))
    if not args.no_likeness:
        for side, paths, side_rows in (("before", before_paths, before), ("after", after_paths, after)):
            print("\n".join(_alike_lines(side, paths, side_rows)))

    if args.output is not None:
        try:
            args.output.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        except OSError as error:
            print(f"cannot write {args.output}: {error}", file=sys.stderr)
            return 2
    return int(not summary["before"]["all"]["forts"] or not summary["after"]["all"]["forts"])


if __name__ == "__main__":
    sys.exit(main())
