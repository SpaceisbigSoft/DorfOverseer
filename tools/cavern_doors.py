"""(0.113) Every way from a cavern into a fort, read from its saved reports: what closes each, since when it is known, who could
come through, and what the bridge does about it.

    python tools/cavern_doors.py C=dir-or-file [E=file ...]
    python tools/cavern_doors.py dir-or-file ...            (the fort's letter from the file's name, c-y254-spring.json.gz)

Reads reports only (.json, .json.gz); no game. A report shows a stair's foot and hatch, not each of its walls, so "hatch" means
that no wall or drawbridge was seen there. "Since" is the first report given that shows the way."""

from __future__ import annotations

import gzip
import json
import re
import sys
from pathlib import Path

SEASONS = ("spring", "summer", "autumn", "winter")
KINDS = {"rescue": "a rescue stair under a cavern well", "shaft": "a cavern well's shaft", "stairs": "a cavern well's own stairs",
         "gallery": "the gallery of a cavern well", "way": "the cavern way", "other": "a stair or floor beside the cavern"}


def _d(v) -> dict:
    return v if isinstance(v, dict) else {}


def _l(v) -> list:
    return [x for x in v if isinstance(x, dict)] if isinstance(v, list) else []


def load(path: Path) -> dict:
    raw = gzip.open(path, "rt", encoding="utf-8") if path.suffix == ".gz" else open(path, encoding="utf-8")
    with raw as f:
        d = json.load(f)
    return _d(d.get("report")) or d


def when(s: dict) -> tuple:
    d = _d(s.get("date"))
    return (d.get("year") or 0, SEASONS.index(d["season"]) if d.get("season") in SEASONS else 0, d.get("tick") or 0)


def _hatch(o: dict | None) -> str:
    if not o or not o.get("building"):
        return "nothing"
    name = str(o["building"]).lower()
    if not o.get("built"):
        return f"a {name} not built yet"
    return f"a {name}, " + ("locked" if o.get("locked") else "shut, not locked" if o.get("closed") else "open")


def beasts(s: dict) -> list[str]:
    return [str(b.get("name") or "a beast") for b in _l(_d(s.get("lures")).get("beasts")) if b.get("cavern")]


def ways(s: dict) -> list[dict]:
    """One report's ways: {key, kind, x, y, z, project_id, closes, solid, who, now}."""
    out: dict[str, dict] = {}
    openings = _d(s.get("threats")).get("openings") or s.get("openings")
    opens = _l(openings if isinstance(openings, list) else _d(openings).get("list"))
    lids = {x.get("project_id"): x for x in _l(_d(s.get("projects")).get("well_lids"))}
    wells = {x.get("project_id"): x for x in _l(_d(s.get("well_safety")).get("wells"))}
    rows = _l(_d(s.get("caverns")).get("feet")) or _l(_d(s.get("well_safety")).get("feet"))
    feet = {(r.get("x"), r.get("y")): r for r in rows if r.get("kind") in ("well", "junction")}
    tops = {r.get("project_id"): r for r in rows if r.get("kind") == "top"}
    walls = {r.get("project_id"): r for r in rows if r.get("kind") in ("plug", "gallery") and r.get("closed")}
    depth = {(_d(x.get("shaft_hatch")).get("z")) for x in lids.values()} | {w.get("hz") for w in wells.values()} | {
        o.get("z") for o in opens if o.get("kind") == "well"} - {None}
    way = _d(s.get("cavern_way"))
    door = _d(way.get("door"))

    def add(kind, x, y, z, closes, solid, who, now, pid=None):
        out[f"{kind} {pid if kind != 'other' else ''} {x},{y}"] = {
            "kind": kind, "x": x, "y": y, "z": z, "project_id": pid, "closes": closes, "solid": solid, "who": who, "now": now}

    def pid_of(o):
        m = re.search(r"cavern well (\d+)", str(o.get("source")))
        return int(m.group(1)) if m else None

    rescued = {r.get("project_id") for r in feet.values() if r.get("kind") == "well"} | {
        pid_of(o) for o in opens if o.get("building") == "Hatch" and o.get("kind") == "gate" and o.get("z") in depth}
    # -- the wells: shaft, stairs, gallery
    pids = {pid_of(o) for o in opens} | set(lids) | set(wells)
    for pid in sorted(p for p in pids if p is not None):
        lid, top = _d(lids.get(pid)), _d(tops.get(pid))
        gone = lid.get("cancelled")
        if "well_safety" in s and not lid and not wells.get(pid):
            continue            # (given up before its shaft was open: only the seal's old record names it, or it is floored over)
        shaft = next((o for o in opens if o.get("kind") == "well" and pid_of(o) == pid), None)
        at = _d(lid.get("shaft_hatch")) or _d(shaft)
        well = _d(wells.get(pid))
        if well.get("phase") == "dig" and well.get("held"):
            continue            # (its last level is still rock)
        if at:
            closes = _hatch(shaft) if shaft and shaft.get("building") else "nothing"
            if lid.get("gate") in ("open", "closed"):
                closes = f"its hatch on a lever, {lid['gate']}" + (", watched" if lid.get("watching") else "")
            add("shaft", at.get("x"), at.get("y"), at.get("z"), closes, False, "fliers and climbers",
                "a floor over it (caverns_cut_on)" if gone else "nothing more: its water comes up there", pid)
        hall = next((o for o in opens if pid_of(o) == pid and o.get("building") == "Hatch" and o.get("kind") == "gate"
                     and o.get("z") not in depth), None)
        if lid or hall:
            x, y, z = (_d(lid or hall).get(k) for k in "xyz")
            stands = "a constructed floor" if top.get("closed") else "a wall in its gallery" if pid in walls else ""
            add("stairs", x, y, z, stands or ("nothing on its top step" if lid.get("state") == "none" else _hatch(hall)), bool(stands),
                "whatever is past the hatches below", "shut" if stands else ("cut and floored for the rescue stair under it" + (" once its hatch may go (caverns_cut_lids_on)" if hall else "")
                                                if pid in rescued else "nothing: only its own shaft comes up there") if not gone else "cut and floored" + (" once its hatch may go (caverns_cut_lids_on)" if hall else ""), pid)
    # -- the rescue stairs: a hatch at the shaft's depth, or a foot the feet's rows know
    seen = set()
    for o in opens:
        pid = pid_of(o)
        if pid is None or o.get("building") != "Hatch" or o.get("kind") != "gate" or o.get("z") not in depth:
            continue
        x, y = o.get("x"), o.get("y")
        foot, top = _d(feet.get((x, y))), _d(tops.get(pid))
        seen.add((x, y))
        solid = foot.get("closed") is True and not foot.get("air")
        add("rescue", x, y, o.get("z"), "walls round its foot" if solid else _hatch(o) + (", its well's stairs floored over" if top.get("closed") else ""),
            solid, "nobody" if solid else "anything on foot, if the hatch is broken or open", "shut" if solid or top.get("closed")
            else "its well's stairs cut at the top and floored over (caverns_cut_on)", pid)
    for (x, y), foot in feet.items():
        if (x, y) not in seen and foot.get("kind") == "well":
            seen.add((x, y))
            solid = foot.get("closed") is True and not foot.get("air")
            add("rescue", x, y, foot.get("z"), "walls round its foot" if solid else "nothing seen on it", solid,
                "nobody" if solid else "anything on foot", "its well's stairs cut at the top and floored over (caverns_cut_on)",
                foot.get("project_id"))
    # -- the cavern way
    if way.get("breached"):
        plug = _d(way.get("plug")).get("state") == "built"
        up = way.get("bridge_linked") and way.get("bridge_up")
        add("way", door.get("x"), door.get("y"), door.get("z"), "a wall in its tunnel" if plug else "its drawbridge, raised" if up
            else "its drawbridge, lowered, watched" if way.get("bridge_linked") else "its door and hatch alone", bool(plug or up),
            "nobody" if plug or up else "anything on foot while it is open", "its own rules (raised at a danger)")
        seen.add((door.get("x"), door.get("y")))
    # -- what else touches a cavern
    for o in opens:
        x, y = o.get("x"), o.get("y")
        if pid_of(o) is None and (x, y) not in seen and "cavern" in str(o.get("source")):
            seen.add((x, y))
            add("other", x, y, o.get("z"), _hatch(o), False, "anything on foot, if it is broken or open", "the seal locks it; walls at a stair's foot")
    return list(out.values())


def fort_table(states: list[dict]) -> list[dict]:
    """The last report's ways, each with the first report that shows it."""
    states = sorted(states, key=when)
    first: dict[tuple, tuple] = {}
    rows: list[dict] = []
    for s in states:
        rows = ways(s)
        for r in rows:
            first.setdefault((r["kind"], r["x"], r["y"]), when(s))
    for r in rows:
        r["since"] = first[(r["kind"], r["x"], r["y"])]
    return rows


def _date(t: tuple) -> str:
    return f"{SEASONS[t[1]]} {t[0]}"


def lines(name: str, states: list[dict]) -> list[str]:
    rows, last = fort_table(states), max(states, key=when)
    here = beasts(last)
    out = [f"## Fort {name}, {_date(when(last))} (bridge {last.get('bridge_version')}), {len(states)} reports: {len(rows)} ways, "
           f"{sum(1 for r in rows if not r['solid'])} without a wall or a raised bridge"
           + (f"; great beasts below: {', '.join(here)}" if here else "")]
    for r in sorted(rows, key=lambda r: (r["solid"], list(KINDS).index(r["kind"]), str(r["project_id"]))):
        well = f" {r['project_id']}" if r["project_id"] is not None else ""
        out.append(f"- {KINDS[r['kind']]}{well} (x{r['x']} y{r['y']} z{r['z']}), since {_date(r['since'])}: {r['closes']}. "
                   f"Who: {r['who']}. Now: {r['now']}.")
    return out


def main(argv: list[str]) -> int:
    forts: dict[str, list[dict]] = {}
    for a in argv:
        name, _, path = a.rpartition("=")
        p = Path(path)
        for f in sorted(x for x in p.rglob("*") if x.name.endswith((".json", ".json.gz"))) if p.is_dir() else [p]:
            try:
                s = load(f)
            except (OSError, ValueError) as e:
                print(f"{f}: not read ({e})", file=sys.stderr)
                continue
            m = re.match(r"([a-g])-y\d+", f.name)
            # (the same letter was played by several versions, each a fort of its own from the first day on)
            letter = name or (f"{m.group(1).upper()} of {'.'.join(str(s.get('bridge_version')).split('.')[:2])}" if m else f.stem)
            if isinstance(s.get("threats"), dict) and s.get("date"):
                forts.setdefault(letter, []).append(s)
    if not forts:
        print(__doc__)
        return 2
    for name in sorted(forts):
        print("\n".join(lines(name, forts[name])) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
