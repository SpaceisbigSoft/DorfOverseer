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
    (folder / "journal.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    perf, tick0 = [], 105_000_000
    for h in range(hours + 1):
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
    c = X.death_class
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
        r = X.read_fort(f, START, [6, 24])
        assert r[6]["deaths_insane_brawl"] == 6 and r[6]["deaths_thirst"] == 2, r[6]
        assert r[24]["deaths_insane_brawl"] == 8 and r[24]["deaths_all"] == 10, r[24]
        assert r[24]["tps"] == 30.0 and r[24]["pop"] == 90 and r[24]["unhappy_pct"] == 12.0, r[24]
        assert r[24]["covered_h"] == 24


@test("read_fort: rotated journals read too; an empty folder gives zeros and no tps")
def _():
    with tempfile.TemporaryDirectory() as d:
        f = write_fort(Path(d) / "A", insane=1)
        (f / "journal.1.jsonl").write_text(json.dumps(death(START + timedelta(hours=1), 77, kill_kind="brawl")) + "\n")
        assert X.read_fort(f, START, [24])[24]["deaths_insane_brawl"] == 2
        e = X.read_fort(Path(d) / "none", START, [24])[24]
        assert e["deaths_all"] == 0 and e["tps"] is None and e["covered_h"] == 0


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
    return {f: X.read_fort(p, START, [6, 12, 24]) for f, p in folders.items()}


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
        pf = {f: X.read_fort(p, START, [24]) for f, p in folders.items()}
        j = X.judge(s, pf)
        assert j["broken_guards"] == ["deaths_thirst"] and j["verdict"] == "reject", j


@test("a fort whose series ended early is left out and the test gives no verdict")
def _():
    s = spec(slots=SLOTS_FIXED)
    with tempfile.TemporaryDirectory() as d:
        folders = {f: write_fort(Path(d) / f, insane=1 if SLOTS_FIXED[f] != "control" else 9,
                                 hours=10 if f == "B" else 25) for f in X.SLOTS}
        j = X.judge(s, {f: X.read_fort(p, START, [24]) for f, p in folders.items()})
        assert j["lost"] == ["B"] and j["verdict"] == "no effect seen" and "no verdict" in j["primary"]["call"], j


@test("no F6 range for a measure: no verdict, never a call")
def _():
    s = spec(slots=SLOTS_FIXED, noise={"tps": {"24": {"range": 5}}})
    with tempfile.TemporaryDirectory() as d:
        j = X.judge(s, six(d, [1, 1, 1], [9, 9, 9], SLOTS_FIXED))
        assert j["primary"]["call"].startswith("no verdict") and j["verdict"] == "no effect seen"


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
        assert noise["deaths_insane_brawl"]["24"]["range"] == 1.333, noise["deaths_insane_brawl"]
        s = spec(slots=SLOTS_FIXED, noise="f6-noise.json", started=START.isoformat())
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
        rows[3]["tick"] = rows[0]["tick"]                 # the reload at 3 h
        rows[4]["tick"] = rows[0]["tick"] + 30 * 3600
        (f / "perf.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
        assert X.read_fort(f, START, [4])[4]["tps"] == 22.5   # 3 of 4 hours counted; the drop never counted negative


if __name__ == "__main__":
    finish()
