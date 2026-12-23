"""(29 Nov 2026) The fork-and-compare harness (brain/experiment.py): the
spec's checks, the slot plan, the log reader on the real formats, the F6
noise floor, the exact 3-vs-3 permutation and the verdict.

    python tests/test_experiment.py
"""

from __future__ import annotations

import json
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
import harness  # noqa: E402,F401
from harness import test, finish  # noqa: E402

import experiment as X  # noqa: E402

START = datetime(2026, 12, 1, 10, 0, 0)


def spec(**kw):
    s = {"id": "drink-25", "written": "2026-11-29 19:30", "base": "region4", "preset": "War-hold",
         "hypothesis": "more drink cuts insane deaths",
         "arms": {"control": {}, "drink25": {"adjust": {"drink_per_dwarf": 25}}},
         "seed": 7, "slots": None, "marks_h": [6, 12, 24],
         "primary": {"measure": "deaths_insane_brawl", "mark_h": 24, "better": "lower", "min_effect": 2},
         "guards": [{"measure": "deaths_thirst", "better": "lower"}, {"measure": "tps", "better": "higher"}],
         "noise": {"deaths_insane_brawl": {"24": {"range": 3.0}}, "deaths_thirst": {"24": {"range": 1.0}},
                   "tps": {"24": {"range": 5.0}}}}
    s.update(kw)
    return s


# a citizen death event as the bridge writes it (journal kind "event")
def death(t, uid, **ev):
    e = {"animal": False, "cause": "STRUCK_DOWN", "great": False, "hostile": False, "kind": "death",
         "name": "Urist McTest, Miner", "own_civ": True, "unit_id": uid, "tick": 1, "year": 260}
    e.update(ev)
    return {"time": t.isoformat(timespec="seconds"), "kind": "event", "fort": "X#1", "event": e}


def write_fort(folder: Path, insane=0, thirst=0, tps=30, pop=100, unhappy=10.0, hours=25, dup=False):
    folder.mkdir(parents=True, exist_ok=True)
    rows, uid = [], 1
    rows.append(death(START - timedelta(hours=1), 999, kill_kind="brawl"))          # before the start: not counted
    for i in range(insane):
        rows.append(death(START + timedelta(hours=1 + i), uid, kill_kind="brawl", killer_kind="citizen"))
        uid += 1
    for i in range(thirst):
        rows.append(death(START + timedelta(hours=2 + i), uid, cause="THIRST", mood="Raving"))
        uid += 1
    if dup and rows[1:]:
        rows.append(rows[1])                                                       # the double row
    rows.append(death(START + timedelta(hours=3), 5000, animal=True, kill_kind="brawl"))   # an animal
    rows.append({"time": START.isoformat(), "kind": "decision", "rule": "x"})
    # (23 Dec) a live journal has a row every few minutes: a silent one is no evidence
    rows += [{"time": (START + timedelta(minutes=10 * i)).isoformat(), "kind": "decision", "rule": "x"}
             for i in range(hours * 6 + 1)]
    (folder / "journal.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    perf, tick0 = [], 105_000_000
    for h in (i / 4 for i in range(hours * 4 + 1)):
        perf.append({"time": (START + timedelta(hours=h)).isoformat(timespec="seconds"),
                     "tick": tick0 + int(tps * 3600 * h), "fps": 90, "pop": pop, "full": 1})
    (folder / "perf.jsonl").write_text("\n".join(json.dumps(r) for r in perf) + "\n", encoding="utf-8")
    d0, d1 = tick0 // 1200, perf[-1]["tick"] // 1200
    lines = ["day,pop,drink_pd,meals_pd,plants_pd,unhappy_pct,happy_pct,idle_pct,needs_care,hungry,unpastured,"
             "free_beds,wealth,deaths,threats,drink_ratio,meals_ratio,report_ms,idle_free_pct"]
    for d in range(d0 - 5, d1 + 1, max(1, (d1 - d0) // 20)):
        lines.append(f"{d},{pop},10,50,4,{unhappy},0,3.0,0,0,0,0,9,0,0,1,1,139,0.0")
    (folder / "timeline.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return folder


@test("a whole spec passes the check")
def _():
    assert X.check(spec()) == [], X.check(spec())


@test("a number outside ADJUST_BOUNDS, an unknown key or a held life-saving rule is refused")
def _():
    e = X.check(spec(arms={"control": {}, "x": {"adjust": {"drink_per_dwarf": 99}}}))
    assert any("outside its bounds" in m for m in e), e
    e = X.check(spec(arms={"control": {}, "x": {"adjust": {"min_citizens": 3}}}))
    assert any("not a tunable number" in m for m in e), e
    e = X.check(spec(arms={"control": {}, "x": {"hold": ["shelter"]}}))
    assert any("STEER_PROTECTED" in m for m in e), e
    e = X.check(spec(arms={"control": {}, "x": {"hold": ["build"]}}))
    assert any("holds can't be run yet" in m for m in e), e     # (verifier 141)


@test("the reading rule must exist before the run: no primary, no guards, no noise, no control")
def _():
    s = spec(); s.pop("primary")
    assert any("primary" in m for m in X.check(s))
    assert any("guards" in m for m in X.check(spec(guards=[])))
    assert any("noise" in m for m in X.check(spec(noise=None)))
    assert any("control" in m for m in X.check(spec(arms={"a": {}, "b": {"adjust": {"idle_share": 0.3}}})))
    assert any("mark_h" in m for m in X.check(spec(primary={"measure": "deaths_all", "mark_h": 48, "better": "lower"})))


@test("slots: three and three, the same for the same seed, different for another")
def _():
    a = X.assign(spec())
    assert sorted(a) == list(X.SLOTS) and sorted(list(a.values()).count(n) for n in ("control", "drink25")) == [3, 3]
    assert a == X.assign(spec())
    assert any(X.assign(spec(seed=s)) != a for s in range(1, 6))
    fixed = {"A": "control", "B": "drink25", "C": "control", "D": "drink25", "E": "control", "F": "drink25"}
    assert X.assign(spec(slots=fixed)) == fixed and X.check(spec(slots=fixed)) == []
    assert X.check(spec(slots={**fixed, "F": "control"}))


@test("the plan: per slot stop, close, fresh_fort, the config write, the keeper with its preset; nothing run")
def _():
    rows = X.plan(spec())
    assert [r["fort"] for r in rows] == list(X.SLOTS)
    for r in rows:
        dos = [s["do"] for s in r["steps"]]
        assert dos == ["keepers", "close_game", "fresh_fort", "write_config", "start_keeper", "after_run"], dos
        w = r["steps"][3]["args"]["set"][X.CONFIG_KEY]
        assert w == ({"drink_per_dwarf": 25} if r["arm"] == "drink25" else {})
        assert r["steps"][4]["args"] == {"fort": r["fort"], "preset": "War-hold", "ai": False}
    assert "DRY RUN" in X.plan_text(spec())


@test("a rule-code arm is planned as BLOCKED (release delivers to all six)")
def _():
    rows = X.plan(spec(arms={"control": {}, "code": {"commit": "abc123"}}))
    code = [r for r in rows if r["arm"] == "code"]
    assert all(any(s["do"] == "BLOCKED" for s in r["steps"]) for r in code)


@test("config_adjust: only ADJUST_BOUNDS numbers pass; none without the key")
def _():
    assert X.config_adjust({}) == {}
    assert X.config_adjust({"experiment_adjust": {"drink_per_dwarf": 25, "min_citizens": 1, "idle_share": True}}) \
        == {"drink_per_dwarf": 25}
    assert X.config_adjust({"experiment_adjust": "x"}) == {}


@test("the overseer's config step takes the arm's numbers, clamped")
def _():
    from planner_core_base import effective_config
    adj = {**{"drink_per_dwarf": 10}, **X.config_adjust({"experiment_adjust": {"drink_per_dwarf": 25}})}
    assert effective_config(adj)["drink_per_dwarf"] == 25
    adj = {**{}, **X.config_adjust({"experiment_adjust": {"drink_per_dwarf": 25}})}
    assert effective_config({"drink_per_dwarf": 400})["drink_per_dwarf"] == 40
    src = (ROOT / "brain" / "overseer_cycle.py").read_text(encoding="utf-8")
    assert "config_adjust()" in src


@test("death classes, frozen order: thirst, great beast, were, insane/brawl, other")
def _():
    c = lambda ev: X.death_class(ev, version=2)        # (v3: tests/test_106_verdicts.py)
    assert c({"cause": "THIRST", "great": True}) == "thirst"
    assert c({"cause": "BLEED", "great": True, "kill_kind": "brawl"}) == "great_beast"
    assert c({"killer": "Crawledace, Forgotten Beast"}) == "great_beast"
    assert c({"killer": "Hal Ilolod \"Laudedlarge\", Werepanther Child", "killer_kind": "outsider"}) == "were"
    assert c({"killer": "Adil, Weregiraffe Stone Carver", "kill_kind": "brawl"}) == "were"
    assert c({"kill_kind": "brawl", "killer": "Astesh, Axe Lord"}) == "insane_brawl"
    assert c({"mood": "Berserk", "cause": "STRUCK_DOWN"}) == "insane_brawl"
    assert c({"cause": "DROWN"}) == "other"


@test("read_fort: deaths per mark by class, each unit once, none before the start, no animals; tps, pop, unhappy")
def _():
    with tempfile.TemporaryDirectory() as d:
        f = write_fort(Path(d) / "A", insane=8, thirst=2, tps=30, pop=90, unhappy=12.0, dup=True)
        r = X.read_fort(f, START, [6, 24], version=2)
        assert r[6]["deaths_insane_brawl"] == 6 and r[6]["deaths_thirst"] == 2, r[6]
        assert r[24]["deaths_insane_brawl"] == 8 and r[24]["deaths_all"] == 10, r[24]
        assert r[24]["tps"] == 30.0 and r[24]["pop"] == 90 and r[24]["unhappy_pct"] == 12.0, r[24]
        assert r[24]["covered_h"] == 24


@test("read_fort: rotated journals read too; an empty folder gives unknown deaths, never zeros")
def _():
    with tempfile.TemporaryDirectory() as d:
        f = write_fort(Path(d) / "A", insane=1)
        (f / "journal.1.jsonl").write_text(json.dumps(death(START + timedelta(hours=1), 77, kill_kind="brawl")) + "\n")
        assert X.read_fort(f, START, [24], version=2)[24]["deaths_insane_brawl"] == 2
        e = X.read_fort(Path(d) / "none", START, [24])[24]
        assert e["deaths_all"] is None and e["problems"] and e["tps"] is None and e["covered_h"] == 0


@test("splits: 10 unordered ways; the permutation p over 20 ordered ones, floor 0.1")
def _():
    assert len(X.splits(X.SLOTS)) == 10
    slots = {"A": "control", "B": "control", "C": "control", "D": "x", "E": "x", "F": "x"}
    c = X.compare({"A": 9, "B": 10, "C": 11, "D": 1, "E": 2, "F": 3}, slots, "x")
    assert c["diff"] == -8.0 and c["p"] == 0.1, c
    c = X.compare({"A": 1, "B": 2, "C": 3, "D": 1, "E": 2, "F": 3}, slots, "x")
    assert c["diff"] == 0 and c["p"] == 1.0
    assert X.compare({"A": 1, "B": 2, "C": None, "D": 1, "E": 2, "F": 3}, slots, "x")["diff"] is None


@test("noise_floor: the largest 3-vs-3 mean difference among six identical forts")
def _():
    n = X.noise_floor({"A": 0, "B": 0, "C": 0, "D": 0, "E": 0, "F": 6})
    assert n["range"] == 2.0 and n["min"] == 0 and n["max"] == 6, n
    assert X.noise_floor({"A": 1, "B": 2})["range"] is None


def six(d, vals_arm, vals_ctl, slots, **kw):
    folders = {}
    for f in X.SLOTS:
        v = (vals_arm if slots[f] != "control" else vals_ctl).pop(0)
        folders[f] = write_fort(Path(d) / f, insane=v, **kw)
    return {f: X.read_fort(p, START, [6, 12, 24], version=2) for f, p in folders.items()}


SLOTS_FIXED = {"A": "control", "B": "drink25", "C": "control", "D": "drink25", "E": "control", "F": "drink25"}


@test("verdict keep: the arm better beyond the F6 range and the minimum, guards held")
def _():
    s = spec(slots=SLOTS_FIXED)
    with tempfile.TemporaryDirectory() as d:
        pf = six(d, [1, 2, 1], [8, 9, 10], SLOTS_FIXED)
        j = X.judge(s, pf)
        assert j["verdict"] == "keep" and j["primary"]["call"] == "better", j
        md = X.verdict_md(s, pf, j)
        assert md.startswith("# Experiment drink-25: KEEP") and "| deaths_insane_brawl | primary |" in md


@test("verdict: inside the F6 range is 'no effect seen', whatever the direction")
def _():
    s = spec(slots=SLOTS_FIXED)
    with tempfile.TemporaryDirectory() as d:
        j = X.judge(s, six(d, [3, 4, 5], [5, 6, 7], SLOTS_FIXED))
        assert j["primary"]["diff"] == -2.0 and j["verdict"] == "no effect seen", j


@test("verdict reject: a guard worse beyond its range (thirst deaths up)")
def _():
    s = spec(slots=SLOTS_FIXED)
    with tempfile.TemporaryDirectory() as d:
        folders = {}
        for f in X.SLOTS:
            arm = SLOTS_FIXED[f] != "control"
            folders[f] = write_fort(Path(d) / f, insane=1 if arm else 9, thirst=4 if arm else 0)
        pf = {f: X.read_fort(p, START, [24], version=2) for f, p in folders.items()}
        j = X.judge(s, pf)
        assert j["broken_guards"] == ["deaths_thirst"] and j["verdict"] == "reject", j


@test("a fort whose series ended early is left out and the test gives no verdict")
def _():
    s = spec(slots=SLOTS_FIXED)
    with tempfile.TemporaryDirectory() as d:
        folders = {f: write_fort(Path(d) / f, insane=1 if SLOTS_FIXED[f] != "control" else 9,
                                 hours=10 if f == "B" else 25) for f in X.SLOTS}
        j = X.judge(s, {f: X.read_fort(p, START, [24], version=2) for f, p in folders.items()})
        assert j["lost"] == ["B"] and j["verdict"] == "inconclusive" and "no verdict" in j["primary"]["call"], j


@test("no F6 range for a measure: no verdict, never a call")
def _():
    s = spec(slots=SLOTS_FIXED, noise={"tps": {"24": {"range": 5}}})
    with tempfile.TemporaryDirectory() as d:
        j = X.judge(s, six(d, [1, 1, 1], [9, 9, 9], SLOTS_FIXED))
        assert j["primary"]["call"].startswith("no verdict") and j["verdict"] == "inconclusive"


@test("the CLI: check, plan, noise then read, the noise file feeding the verdict")
def _():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        f6 = {f: write_fort(d / "f6" / f, insane=v) for f, v in zip(X.SLOTS, [2, 3, 4, 2, 3, 4])}
        aa = {"id": "f6", "written": "x", "base": "region4", "preset": "War-hold", "marks_h": [24],
              "started": START.isoformat()}
        (d / "f6.json").write_text(json.dumps(aa))
        assert X.main(["noise", str(d / "f6.json"), *[f"{k}={v}" for k, v in f6.items()],
                       "--out", str(d / "f6-noise.json")]) == 0
        noise = json.loads((d / "f6-noise.json").read_text())
        assert noise["deaths_own_fight"]["24"]["range"] == 1.333, noise["deaths_own_fight"]
        s = spec(slots=SLOTS_FIXED, noise="f6-noise.json", started=START.isoformat(),
                 primary={"measure": "deaths_own_fight", "mark_h": 24, "better": "lower", "min_effect": 2})
        (d / "s.json").write_text(json.dumps(s))
        assert X.main(["check", str(d / "s.json")]) == 0
        assert X.main(["plan", str(d / "s.json")]) == 0
        run = {f: write_fort(d / "run" / f, insane=1 if SLOTS_FIXED[f] != "control" else 6) for f in X.SLOTS}
        assert X.main(["read", str(d / "s.json"), *[f"{k}={v}" for k, v in run.items()],
                       "--out", str(d / "v.md")]) == 0
        assert "KEEP" in (d / "v.md").read_text()


@test("tps counts forward steps only: a reload to an older save moves the tick back")
def _():
    with tempfile.TemporaryDirectory() as d:
        f = write_fort(Path(d) / "A", tps=30, hours=4)
        rows = [json.loads(l) for l in (f / "perf.jsonl").read_text().splitlines()]
        for i in range(12, 17):                           # the reload at 3 h, back to the start
            rows[i]["tick"] = rows[i - 12]["tick"]
        (f / "perf.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
        r = X.read_fort(f, START, [4])[4]
        # (23 Dec) the hour played again is not new game time, and over a tenth of the window: not comparable
        assert r["reloads"] == 1 and r["tps"] is None and any("played again" in p for p in r["problems"]), r
        for i in range(12, 17):                           # a small one (15 min lost): counted, the replay not
            rows[i]["tick"] = rows[i - 1]["tick"] if i == 12 else rows[i - 1]["tick"] + 27000
        rows[12]["tick"] -= 27000
        for i in range(13, 17):
            rows[i]["tick"] = rows[12]["tick"] + 27000 * (i - 12)
        (f / "perf.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
        r = X.read_fort(f, START, [4])[4]
        assert r["reloads"] == 1 and r["tps"] == 26.2 and not r["problems"], r     # 3.5 of 4 hours


# (item4) Fort C's journal, 29 Nov: the forgotten beast "The Acrid Beaches"
# killed by Kulet in a brawl (its death event, 23:11:17), then Kulet dead of
# its gas 34 s later, no killer recorded (23:11:51)
KULET_T = datetime(2026, 11, 29, 23, 11, 51)
BEAST_T = datetime(2026, 11, 29, 23, 11, 17)


def acrid_beaches(t=BEAST_T, **ev):
    e = {"kind": "death", "name": "The Acrid Beaches", "great": True, "hostile": True, "own_civ": False,
         "animal": False, "breath": ["poison_gas", "deadly"], "breath_fx": "kill", "cause": "STRUCK_DOWN",
         "conflict": "Brawl", "killer": "Kulet Ustuthrigoth, Axe Lord", "killer_id": 412, "killer_kind": "citizen",
         "kinds": ["ForgottenBeast"], "unit_id": 3071, "x": 135, "y": 161, "z": 165, "year": 262, "tick": 300000}
    e.update(ev)
    return {"time": t.isoformat(timespec="seconds"), "kind": "event", "fort": "C#1", "event": e}


def kulet(t=KULET_T, **ev):
    e = {"kind": "death", "name": "Kulet Ustuthrigoth, Axe Lord", "cause": "SUFFOCATE", "conflict": "None",
         "great": False, "hostile": False, "own_civ": True, "animal": False, "unit_id": 412,
         "x": 134, "y": 160, "z": 165, "year": 262, "tick": 300040}
    e.update(ev)
    return {"time": t.isoformat(timespec="seconds"), "kind": "event", "fort": "C#1", "event": e}


@test("item4 v2: Kulet suffocated in The Acrid Beaches' gas is a great-beast death; v1 still reads 'other'")
def _():
    rows = [acrid_beaches(), kulet()]
    beasts = X.beast_sightings(rows)
    assert len(beasts) == 1 and beasts[0]["unit_id"] == 3071 and beasts[0]["tick"] == 262 * 403200 + 300000
    ev = kulet()["event"]
    v2 = lambda *a: X.death_class(*a, version=2)
    assert v2(ev, beasts, KULET_T) == X.death_class(ev, beasts, KULET_T) == "great_beast"
    assert X.death_class(ev, beasts, KULET_T, version=1) == "other"       # the frozen reading, reproducible
    assert v2(ev) == "other"                                   # no beasts known: nothing to put it to
    # the beast's own death is no citizen's; the beast it killed counts even with no position
    nopos = dict(ev); nopos.pop("x"); nopos.pop("y"); nopos.pop("z")
    assert v2(nopos, beasts, KULET_T) == "great_beast"
    # the event as the journal line gave it: no game tick, the journal's real time decides (34 s)
    bare = [acrid_beaches(), kulet()]
    for r in bare:
        r["event"].pop("year"); r["event"].pop("tick")
    assert X.death_class(bare[1]["event"], X.beast_sightings(bare), KULET_T) == "great_beast"
    try:
        X.death_class(ev, beasts, KULET_T, version=9)
        raise AssertionError("an unknown version must be refused")
    except ValueError:
        pass


@test("item4 v2: the window, the distance and the cause bound it; a killer stays the killer")
def _():
    beasts = X.beast_sightings([acrid_beaches(killer_id=None)])      # someone else killed the beast
    c = lambda **kw: X.death_class(kulet(**kw)["event"], beasts, KULET_T, version=2)
    assert c() == "great_beast"
    assert c(tick=300000 + 1300) == "other"                          # more than a game day later
    assert c(tick=300000 - 1100) == "great_beast"                    # a day before its death: it was about
    assert c(x=134 + 20) == "other" and c(z=168) == "other"          # far off, or 3 levels away
    assert c(z=167) == "great_beast"
    assert c(cause="DROWN") == "other" and c(cause="STRUCK_DOWN") == "other"
    for cause in ("INFECTION", "BLEED", "FIRE", "DRAGONFIRE", "COLD", "MELT"):
        assert c(cause=cause) == "great_beast", cause
    assert c(cause="THIRST") == "thirst"
    assert c(killer="Astesh, Axe Lord", killer_id=88, kill_kind="brawl", killer_kind="citizen") == "insane_brawl"
    # the real-time fallback has its own bound (5 real minutes)
    far = X.beast_sightings([acrid_beaches(killer_id=None, year=None, tick=None)])
    assert X.death_class(kulet(year=None, tick=None)["event"], far, KULET_T + timedelta(minutes=10),
                         version=2) == "other"
    # an own-civ "great" unit is no beast about; nor is a beast with nothing to place it
    assert X.beast_sightings([acrid_beaches(own_civ=True)]) == []
    # the killer DF calls a great danger, or a known beast's unit id: whatever its name
    assert X.death_class({"cause": "STRUCK_DOWN", "killer": "The Acrid Beaches", "killer_kind": "great beast"}) \
        == "great_beast"
    assert X.death_class({"cause": "STRUCK_DOWN", "killer": "The Acrid Beaches", "killer_id": 3071},
                         X.beast_sightings([acrid_beaches()])) == "great_beast"
    assert X.death_class({"cause": "STRUCK_DOWN", "killer": "The Acrid Beaches", "killer_kind": "great beast"},
                         version=1) == "other"


@test("item4: read_fort classes by the version asked; a beast seen before the start still counts")
def _():
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "C"
        f.mkdir()
        start = BEAST_T + timedelta(seconds=10)                       # the beast's death before the start
        live = [{"time": (start + timedelta(minutes=i)).isoformat(), "kind": "decision",
                 "date": {"year": 262, "tick": 300000 + 1200 * i}} for i in range(61)]
        (f / "journal.jsonl").write_text("\n".join(json.dumps(r) for r in [acrid_beaches(), kulet(), *live]) + "\n")
        r2 = X.read_fort(f, start, [1], version=2)[1]
        r1 = X.read_fort(f, start, [1], version=1)[1]
        assert r2["deaths_great_beast"] == 1 and r2["deaths_other"] == 0 and r2["deaths_all"] == 1, r2
        assert r1["deaths_great_beast"] == 0 and r1["deaths_other"] == 1, r1


@test("item4: the spec reads with its noise's version (unstamped: 1); a stamp is written; a mismatch is refused")
def _():
    assert X.spec_death_version(spec()) == 1                          # an inline noise from before the stamp
    assert X.spec_death_version(spec(noise={"_death_class_version": 2})) == 2
    assert X.spec_death_version(spec(noise="missing.json", _dir="/nonexistent")) == X.DEATH_CLASS_VERSION
    assert any("noise was read with 1" in e for e in X.check(spec(death_class_version=2)))
    assert X.check(spec(death_class_version=1)) == []
    assert any("death_class_version" in e for e in X.check(spec(death_class_version=7)))
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        f6 = {f: write_fort(d / "f6" / f, insane=2) for f in X.SLOTS}
        aa = {"id": "f6", "written": "x", "base": "region4", "preset": "War-hold", "marks_h": [24],
              "started": START.isoformat()}
        (d / "f6.json").write_text(json.dumps(aa))
        assert X.main(["noise", str(d / "f6.json"), *[f"{k}={v}" for k, v in f6.items()],
                       "--out", str(d / "n.json")]) == 0
        assert json.loads((d / "n.json").read_text())["_death_class_version"] == X.DEATH_CLASS_VERSION
        s = spec(noise=str(d / "n.json"), primary={"measure": "deaths_failed_mood", "mark_h": 24, "better": "lower"})
        assert X.spec_death_version(s) == X.DEATH_CLASS_VERSION and X.check(s) == []
        assert f"death_class version {X.DEATH_CLASS_VERSION}" in X.verdict_md(s, {f: X.read_fort(p, START, [24]) for f, p in f6.items()})


if __name__ == "__main__":
    finish()
