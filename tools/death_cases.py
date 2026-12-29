"""(0.110, 2.6) Every death a test: the citizens' deaths of a night's journals as cases, each staged again on a real report.

    python tools/death_cases.py A=<fort's log folder> B=... [--write tests/fixtures/f110/deaths.json]
    python tools/death_cases.py --play [--cases tests/fixtures/f110/deaths.json]

A case: {"fort", "year", "day", "class" (death_ledger), "by" (what kind killed), "did" (what the AI sent in the four weeks before that
answers such a death), "state" (the kept report nearest to it)}. No names: a case is about how, not who.
--play puts the danger of each kind into that report (STAGE: a wild flier over a dwarf outside, a patient who can't get up and thirsts,
a mood that waits for a thing the fort has not, somebody gone berserk, a werebeast on the map, a dwarf shut out), lets the planner look
at it LOOKS times and says which of the steps that answer such a danger (ANSWERS) it sends. None: that death can happen again.
Run it after each night; tests/test_110_replay_deaths.py plays the kept cases.
What it can't show: whether the step helps. That is the effect ledger's word.
"""

from __future__ import annotations

import argparse
import copy
import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATES = ROOT / "tests" / "fixtures" / "f110" / "states"
CASES = ROOT / "tests" / "fixtures" / "f110" / "deaths.json"
LOOKS, YEAR_DAYS = 4, 336
# what the AI can send against each kind of death
ANSWERS = {
    "bird": {"civ_alert", "arrivals_leash", "squad_station", "squad_orders", "hunt_send", "near_gates", "muster_stay", "weather_burrow", "tree_far"},
    "beast": {"civ_alert", "squad_station", "squad_orders", "hunt_send", "shelter_squads", "seal_cavern", "seal_keep"},
    "were": {"civ_alert", "squad_station", "squad_orders", "hunt_send", "weres_watch", "were_vault", "arm_gates", "shelter_squads"},
    "thirst": {"thirst_patient", "patient_water", "held_thirst", "thirst_way", "thirst_unforbid", "thirst_probe", "hospital_burrow", "insane_water"},
    "mood": {"mood_free_items", "mood_rush", "mood_shelter", "mood_place_shop", "place_mood_shop", "mood_fell", "mood_keep", "work_order", "slaughter_one", "hospital_release"},
    "berserk": {"squad_orders", "berserk_kill", "berserk_hold", "hunt_send", "civ_alert", "squad_station"},
    "stranded": {"open_entrance", "open_gates", "dig_way_in", "way_out_open"},
}


def kind_of(d: dict) -> str:
    """The danger to stage for one of death_ledger's deaths."""
    c, killer = d.get("class"), str((d.get("event") or {}).get("killer") or "")
    if c == "were" or d.get("killer_class") == "were":
        return "were"
    if c == "failed_mood":
        return "berserk" if "Berserk" in str(d.get("why")) else "mood"
    if c in ("thirst_inside", "hunger"):
        return "thirst"
    if c == "stranded":
        return "stranded"
    if "Agitated" in killer:
        return "bird"
    return "beast"


def cases(label: str, folder, states=None) -> list[dict]:
    """The deaths of one fort's journals."""
    import death_ledger
    from morning_read import _day, jsonl, rotated
    rows = list(jsonl(rotated(Path(folder), "journal")))
    have = states if states is not None else kept()
    out = []
    for d in death_ledger.deaths(rows):
        if d.get("tick") is None or d.get("class") == "old_age":     # (0.112) nothing to stage
            continue
        day, kind = d["tick"] // 1200, kind_of(d)
        did = sorted({str(r["action"].get("type")) for r in rows if r.get("kind") == "decision" and isinstance(r.get("action"), dict)
                      and r["action"].get("type") in ANSWERS[kind] and _day(r.get("date")) is not None and 0 <= day - _day(r["date"]) <= 28
                      and isinstance(r.get("result"), dict) and r["result"].get("ok") is True})
        near = sorted(have, key=lambda s: (s[0] != label.lower(), abs(s[1] - day), s[2]))
        out.append({"fort": label, "year": day // YEAR_DAYS, "day": day % YEAR_DAYS, "class": d["class"], "by": kind, "did": did, "state": near[0][2] if near else None})
    return out


def read(name: str) -> dict:
    return json.loads(gzip.decompress((STATES / f"{name}.json.gz").read_bytes()))


def kept() -> list[tuple]:
    out = []
    for p in sorted(STATES.glob("*.json.gz")):
        d = read(p.name[:-8])["date"]
        out.append((p.name[0], d["year"] * YEAR_DAYS + d["tick"] // 1200, p.name[:-8]))
    return out


# ---- the dangers ------------------------------------------------------------------------------------------------

def _someone(s: dict) -> dict:
    """A grown dwarf the report names, else a made-up one."""
    q = next((q for q in s.get("nobles") or [] if isinstance(q, dict) and q.get("unit_id")), None) if isinstance(s.get("nobles"), list) else None
    return {"id": q["unit_id"], "name": q["name"]} if q else {"id": 1, "name": "Urist, Miner"}


def _gate(s: dict) -> dict:
    e = (s.get("entrances") or {}).get("entrances") or [{}]
    return {k: e[0].get(k, 100) for k in "xyz"}


def _threat(s: dict, **more) -> None:
    g, o = _gate(s), s.setdefault("others_on_map", {})
    row = {"id": 99001, "hostile": True, "animal": True, "can_reach_dwarves": True, "distance_to_nearest_dwarf": 4, "depot_distance": 20, "facts": 1, "facts_v": 2,
           "great_danger": False, "invader": False, "layer": "surface", "levels_from_nearest_dwarf": 0, "size": 25000, "strength": 2200, "wounds": 0,
           "attacks": {"best": "edged", "count": 3, "edge": 3, "latch": 1, "main": 1}, "pos": {**g, "x": g["x"] + 12}, **more}
    o["threats"] = [*(o.get("threats") if isinstance(o.get("threats"), list) else []), row]
    ent = s.get("entrances")
    if isinstance(ent, dict):
        ent["citizens_outside"] = max(3, ent.get("citizens_outside") or 0)


def bird(s):
    _threat(s, name="Agitated Giant Cardinal", race="BIRD_CARDINAL_GIANT", agitated=True, flier=True)


def beast(s):
    _threat(s, name="Cougar", agitated=False, flier=False)


def were(s):
    _threat(s, name='Nako "Dreadfulscrap", Werellama', race="WERELLAMA", animal=False, were=True, werebeast=True, size=80000, strength=9000)


def thirst(s):
    who, t = _someone(s), s.setdefault("thirst", {})
    t["list"] = [{"id": who["id"], "name": who["name"], "timer": 62000, "level": "dehydrated", "can_stand": False, "resting": True, "unconscious": True, "reason": "injured",
                  "job": "Rest", "was_patient": True, "drink_group": 0, "drink_elsewhere": 900, "forbidden_group": 0, "wells_group": 0, "wells_elsewhere": 1, "water_group": 0,
                  "group": 1, **_gate(s)}]
    t["thirsty"], t["dehydrated"] = 1, 1


def mood(s):
    who = _someone(s)
    s["moods"] = {"list": [{"unit_id": who["id"], "name": who["name"], "mood": "Fey", "job": "StrangeMoodGlassmaker", "workshop": "GlassFurnace", "craft": True, "items_have": 1,
                            "items_needed": 3, "missing": [{"item": "BONE", "quantity": 1, "index": 1, "flags": [], "avail": {"enough": False, "reach": 0, "free": 0}}]}]}


def berserk(s):
    who = _someone(s)
    x = s.setdefault("insane", {})
    x["list"] = [{"id": who["id"], "name": who["name"], "kind": "berserk", "mood": "Berserk", **_gate(s)}]
    _threat(s, name=who["name"], berserk=True, citizen=True, own=True, animal=False, race="DWARF", insane="berserk")
    s["others_on_map"]["threats"][-1]["id"] = who["id"]


def stranded(s):
    who, e = _someone(s), s.setdefault("entrances", {})
    gate = {k: v for k, v in ((e.get("entrances") or [{}])[0]).items() if k in ("id", "x", "y", "z")}
    e["stranded"], e["stranded_total"] = [{"id": who["id"], "name": who["name"], "out_days": 6, "out_ticks": 7200, "cause": "gate_shut", "by_ai": True, "in_cavern": False,
                                            "entrance": {**gate, "kind": "surface"}, **_gate(s)}], 1
    for q in e.get("entrances") or []:
        if isinstance(q, dict):
            q["closed"] = True


STAGE = {"bird": bird, "beast": beast, "were": were, "thirst": thirst, "mood": mood, "berserk": berserk, "stranded": stranded}


def answered(kind: str, state: dict) -> dict:
    """{action type: rule} of what the planner sends in LOOKS looks at the staged report that answers this danger."""
    import planner
    from planner_core import Memory
    from replay_states import later
    m, got = Memory(), {}
    s0 = {k: v for k, v in state.items() if not str(k).startswith("_") or k == "_errors"}
    s0["civ_alert"] = False
    STAGE[kind](s0)
    for i in range(LOOKS):
        s = later(copy.deepcopy(s0), i)
        notes = planner.note_cycle(s, m)
        props, _ = planner.plan(s, m)
        sent, _ = planner.select(props, s, m)
        for p in sent:
            if p.action.get("type") in ANSWERS[kind]:
                got.setdefault(p.action["type"], p.rule)
        planner.record([(p, {"ok": True}) for p in sent], s, m)
        del notes
    return got


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("forts", nargs="*", help="LETTER=log folder")
    ap.add_argument("--write")
    ap.add_argument("--play", action="store_true")
    ap.add_argument("--cases", default=str(CASES))
    a = ap.parse_args(argv)
    for p in (str(ROOT / "brain"), str(ROOT / "tools")):
        if p not in sys.path:
            sys.path.insert(0, p)
    if a.forts:
        if any("=" not in x for x in a.forts):
            print("expected LETTER=log folder")
            return 2
        got = [c for x in a.forts for c in cases(x.split("=", 1)[0], x.split("=", 1)[1])]
        for c in got:
            print(f"{c['fort']} year {c['year']} day {c['day']}: {c['class']} ({c['by']}); sent before: {', '.join(c['did']) or 'nothing against it'}")
        if a.write:
            Path(a.write).write_text("[\n" + ",\n".join(json.dumps(c) for c in got) + "\n]\n", encoding="utf-8")
    elif not a.play:
        ap.print_help()
        return 2
    if not a.play:
        return 0
    bad = 0
    for kind, name in sorted({(c["by"], c["state"]) for c in json.loads(Path(a.cases).read_text(encoding="utf-8"))}):
        got = answered(kind, read(name))
        bad += not got
        print(f"{kind} on {name}: {', '.join(f'{t} ({r})' for t, r in got.items()) or 'NOTHING is sent against it'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
