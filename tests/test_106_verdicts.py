"""(23 Dec 2026) Verdicts that can't be fooled by missing evidence: judge()'s
inconclusive, the 5 Dec death ledger (32 citizens, R3's causes), episodes,
whole evidence or none, the 5% rule, the sequential scenario verdicts, and
the rule-writer's JSON and noise.

    python tests/test_106_verdicts.py
"""

from __future__ import annotations

import json
import math
import random
import sys
import tempfile
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, test  # noqa: E402

import death_ledger as DL  # noqa: E402
import experiment as X  # noqa: E402
import rule_writer as RW  # noqa: E402
import run_digest as RD  # noqa: E402
import scenario_stats as SS  # noqa: E402

START = datetime(2026, 12, 5, 14, 44)           # the 5 Dec run, 0.105.150
# trimmed from the six forts' journals: every person's or beast's death, the
# great beasts' arrivals, the rows that tell of moods, changed citizens and
# those shut outside, and a dated row every 6 minutes
REAL = json.loads((ROOT / "tests" / "fixtures" / "f106" / "verdicts_5dec.json").read_text(encoding="utf-8"))
SLOTS = {"A": "control", "B": "new", "C": "control", "D": "new", "E": "control", "F": "new"}
NEW, CTL = ("B", "D", "F"), ("A", "C", "E")


def put(folder, rows, name="journal.jsonl"):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
    return folder


def spec(**kw):
    s = {"id": "x", "written": "2026-12-23 02:00", "base": "region4", "preset": "War-hold",
         "arms": {"control": {}, "new": {"adjust": {"drink_per_dwarf": 25}}}, "slots": SLOTS, "marks_h": [6],
         "primary": {"measure": "deaths_were", "mark_h": 6, "better": "lower", "min_effect": 1},
         "guards": [{"measure": "deaths_thirst", "better": "lower"}, {"measure": "tps", "better": "higher"}],
         "noise": {"_death_class_version": 3, "deaths_were": {"6": {"range": 2}}, "deaths_thirst": {"6": {"range": 0}},
                   "tps": {"6": {"range": 2}}}}
    s.update(kw)
    return s


def forts(were=((0, 0, 0), (6, 7, 8)), thirst=((0, 0, 0), (0, 0, 0)), tps=((88, 88, 88), (88, 88, 88))):
    """read_fort()-shaped rows: (new arm, control) values."""
    out = {}
    for i, side in enumerate((NEW, CTL)):
        for j, f in enumerate(side):
            out[f] = {6: {"deaths_were": were[i][j], "deaths_thirst": thirst[i][j], "tps": tps[i][j],
                          "covered_h": 6.0, "problems": []}}
    return out


# ------------------------------------------------------------ judge

@test("W8's case: a winning primary with the thirst guard's noise and every tps missing is inconclusive, not keep")
def _():
    s = spec(noise={"_death_class_version": 3, "deaths_were": {"6": {"range": 2}}, "tps": {"6": {"range": 2}}})
    j = X.judge(s, forts(thirst=((10, 10, 10), (0, 0, 0)), tps=((None,) * 3, (None,) * 3)))
    assert j["primary"]["call"] == "better", j["primary"]
    assert j["verdict"] == "inconclusive" and len(j["reasons"]) == 2, j
    assert "deaths_thirst" in j["reasons"][0] and "tps" in j["reasons"][1], j["reasons"]
    md = X.verdict_md(s, forts(tps=((None,) * 3, (None,) * 3)))
    assert "INCONCLUSIVE" in md and "Why no verdict:" in md and "unknown" in md and "1 time in 20" in md
    assert X.judge(spec(), forts())["verdict"] == "keep"
    assert X.judge(spec(guards=[]), forts())["verdict"] == "inconclusive"


@test("a fort missing: inconclusive; a guard shown worse still rejects when another guard is unmeasured")
def _():
    pf = forts()
    pf.pop("F")
    j = X.judge(spec(), pf)
    assert j["verdict"] == "inconclusive" and j["lost"] == ["F"] and any("fort F" in r for r in j["reasons"]), j
    j = X.judge(spec(), forts(thirst=((3, 4, 5), (0, 0, 0)), tps=((None,) * 3, (88, 88, 88))))
    assert j["verdict"] == "reject" and j["broken_guards"] == ["deaths_thirst"] and j["reasons"], j


@test("guards: one extra death passes; 30 in one fort is neither shown nor excluded: inconclusive")
def _():
    assert X.judge(spec(), forts(thirst=((1, 0, 0), (0, 0, 0))))["verdict"] == "keep"       # (B8) F6 range 0
    j = X.judge(spec(), forts(thirst=((30, 0, 0), (0, 0, 0))))
    assert j["verdict"] == "inconclusive" and "arms overlap" in j["guards"]["deaths_thirst"]["call"], j
    g = [{"measure": "deaths_thirst", "better": "lower", "max_harm": 10}, {"measure": "tps", "better": "higher"}]
    assert X.judge(spec(guards=g), forts(thirst=((30, 0, 0), (0, 0, 0))))["verdict"] == "keep"
    assert X.judge(spec(), forts(tps=((80, 81, 82), (88, 88, 88))))["verdict"] == "reject"


@test("min_effect and max_harm: negative, NaN, true or text refused; judge won't keep on one either")
def _():
    prim = spec()["primary"]
    for bad in (-5, float("nan"), float("inf"), True, "2"):
        assert any("min_effect" in e for e in X.check(spec(primary={**prim, "min_effect": bad}))), bad
        g = [{"measure": "tps", "better": "higher", "max_harm": bad}]
        assert any("max_harm" in e for e in X.check(spec(guards=g))), bad
    assert X.check(spec()) == [], X.check(spec())
    assert X.judge(spec(primary={**prim, "min_effect": -5}), forts())["verdict"] == "inconclusive"


@test("the 5% rule: between identical forts 'better' comes up at most 1 time in 20; the F6 range alone called a difference over 12% of the time")
def _():
    rnd = random.Random(5)
    n, new, old = 4000, 0, 0
    for i in range(n):
        draw = (lambda: rnd.gauss(0, 1)) if i % 2 else (lambda: rnd.choice((0, 4, 9, 2, 1, 16)))   # 5 Dec's deaths
        floor = X.noise_floor({f: draw() for f in X.SLOTS})["range"]
        c = X.compare({f: draw() for f in X.SLOTS}, SLOTS, "new")
        new += X._call(c, "lower", floor) == "better"
        old += abs(c["diff"]) > floor                  # the rule before 23 Dec: "better" or "worse"
    assert new / n <= 0.05 and old / n > 0.12, (new / n, old / n)
    # and the test alone, exactly: over the 20 ways to hand out the arms, one split at most
    vals = dict(zip(X.SLOTS, (0, 4, 9, 2, 1, 16)))
    hits = 0
    for a, b in X.splits(X.SLOTS):
        for arm in (a, b):
            hits += X.compare(vals, {f: "new" if f in arm else "control" for f in X.SLOTS}, "new")["p_lower"] <= X.P_CALL
    assert hits == 1, hits


# ------------------------------------------------------------ the 5 Dec run

@test("5 Dec: 32 citizens (A 0, B 4, C 9, D 2, E 1, F 16), by R3's causes, in 14 episodes")
def _():
    n, by, killers, eps = {}, Counter(), Counter(), {}
    for f, rows in REAL.items():
        ds = DL.deaths(rows)
        n[f], eps[f] = len(ds), DL.episodes(ds)
        by.update((f, d["class"]) for d in ds)
        killers.update(d["killer_class"] for d in ds)
    assert n == {"A": 0, "B": 4, "C": 9, "D": 2, "E": 1, "F": 16}, n
    assert eps == {"A": 0, "B": 4, "C": 4, "D": 2, "E": 1, "F": 3}, eps
    assert by == {("B", "failed_mood"): 2, ("B", "drowned"): 1, ("B", "stranded"): 1,
                  ("C", "stranded"): 5, ("C", "great_beast"): 3, ("C", "semi_megabeast"): 1,
                  ("D", "failed_mood"): 2, ("E", "were"): 1,
                  ("F", "were"): 13, ("F", "failed_mood"): 1, ("F", "other_enemy"): 2}, by
    assert killers["semi_megabeast"] == 5, killers     # C's Cyclops 4 and Giantess, whatever shut them out


@test("5 Dec through read_fort at 6 h: the same 32, whole evidence, and a sane tps")
def _():
    with tempfile.TemporaryDirectory() as d:
        got = {}
        for f, rows in REAL.items():
            r = X.read_fort(put(Path(d) / f, rows), START, [6])[6]
            got[f] = r["deaths_all"]
            assert r["problems"] == [] and 80 <= r["tps"] <= 90, (f, r["problems"], r["tps"])
            if f == "C":
                assert r["deaths_stranded"] == 5 and r["deaths_thirst"] == 1 and r["episodes_all"] == 4, r
        assert sum(got.values()) == 32 and got["F"] == 16, got
        dg = RD.digest(Path(d) / "F")
        assert dg["deaths"]["were"] == 13 and dg["episodes"] == 3 and dg["problems"] == [], dg["deaths"]


# ------------------------------------------------------------ whole evidence or none

def _unknown(r, word):
    return r["deaths_all"] is None and r["deaths_were"] is None and r["episodes_all"] is None \
        and any(word in p for p in r["problems"])


@test("a journal missing, unreadable, torn, cut short, silent, or short of a rotated file: deaths unknown, never 0")
def _():
    rows = REAL["F"]
    perf = [{"time": x["time"], "tick": DL.tick_of(x["date"]), "pop": 90} for x in rows if x.get("date")]
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)

        def read(name, js, mark=6):
            f = put(d / name, perf, "perf.jsonl")
            if js is not None:
                put(f, js)
            return X.read_fort(f, START, [mark])[mark]

        assert _unknown(read("none", None), "no journal")
        r = read("empty", [])
        assert _unknown(r, "empty") and r["tps"] is not None, r      # the clock is whole: the speed is known
        cut = [x for x in rows if X._time(x["time"]) <= START + timedelta(hours=5.4)]     # the last tenth gone
        r = read("cut", cut)
        assert _unknown(r, "partial run") and r["seen_deaths"] > 0, r
        gone = [x for x in rows if not START + timedelta(hours=3) < X._time(x["time"]) < START + timedelta(hours=4)]
        assert _unknown(read("silent", gone), "silent")
        assert read("whole", rows)["deaths_all"] == 16
        # torn lines: one that may be a death, one that is plainly a decision
        f = d / "whole" / "journal.jsonl"
        text = f.read_text(encoding="utf-8")
        f.write_text(text + '{"time": "2026-12-05T20:00:00", "kind": "decision", "rule": "sla', encoding="utf-8")
        assert X.read_fort(f.parent, START, [6])[6]["deaths_all"] == 16
        f.write_text(text + '{"time": "2026-12-05T20:00:00", "kind": "event", "event": {"kind": "dea', encoding="utf-8")
        assert _unknown(X.read_fort(f.parent, START, [6])[6], "can't be read")
        # rotated files: 1 and 3 with 2 missing
        g = d / "rot"
        put(g, rows[:50], "journal.3.jsonl"), put(g, rows[50:80], "journal.1.jsonl"), put(g, rows[80:])
        assert _unknown(X.read_fort(g, START, [6])[6], "missing between")
        # the timeline knows of deaths the journal lost
        h = put(d / "tl", [x for x in rows if x["kind"] != "event"])
        day = 252 * 336 + 200
        (h / "timeline.csv").write_text(f"day,pop,deaths\n{day},60,2\n{day + 1},60,0\n", encoding="utf-8")
        assert _unknown(X.read_fort(h, START, [6])[6], "timeline.csv has 2")
        # and such a fort never gives a verdict
        per = {f: X.read_fort(d / ("whole" if f != "B" else "none"), START, [6]) for f in X.SLOTS}
        assert X.judge(spec(), per)["verdict"] == "inconclusive"
        assert RD.digest(d / "none")["deaths"]["were"] is None
        assert "were: unknown" in RD.markdown(RD.digest(d / "none"))


@test("a reload: hours played again are no new game time; the deaths seen before it stay; an id used again is another dwarf")
def _():
    def dec(i, tick):
        return {"time": (START + timedelta(minutes=5 * i)).isoformat(), "kind": "decision", "rule": "x",
                "date": {"year": 252, "tick": tick}}

    def dead(i, tick, uid, name):
        return {"time": (START + timedelta(minutes=5 * i, seconds=1)).isoformat(), "kind": "event", "event": {
            "kind": "death", "own_civ": True, "unit_id": uid, "name": name, "cause": "THIRST", "year": 252, "tick": tick}}
    rows = [dec(i, 1000 * i) for i in range(40)] + [dead(39, 39000, 7, "Urist Ablel, Miner")]
    rows += [dec(i, 1000 * (i - 40)) for i in range(40, 73)]              # the old save: back to the start
    rows.insert(60, dead(59, 19000, 7, 'Urist Ablel "Nick", Miner'))      # dies again: once
    rows.insert(62, dead(61, 21000, 7, "Kol Eshtan, Farmer"))             # a newcomer with the same id
    assert len(DL.deaths(rows)) == 2
    with tempfile.TemporaryDirectory() as d:
        r = X.read_fort(put(Path(d) / "A", rows), START, [6])[6]
        assert r["reloads"] == 1 and r["seen_deaths"] == 2 and _unknown(r, "played again") and r["tps"] is None, r


# ------------------------------------------------------------ the classes

@test("classes: names that only look like a were or a beast, moods apart from stress, no killer is unknown")
def _():
    def c(ev, rows=(), **kw):
        ev = {"kind": "death", "own_civ": True, "unit_id": 7, "name": "Urist Ablel, Miner", "year": 252, "tick": 90000,
              "cause": "STRUCK_DOWN", **ev}
        return X.death_class(ev, X.beast_sightings(rows), None, **kw)
    # was the name's tail searched for "were" and "roc": a nickname and a mason were beasts
    assert c({"name": 'Urist "Powerevil"', "cause": "BLEED"}) == "unknown"
    assert c({"name": 'Urist "Powerevil"', "cause": "BLEED"}, version=2) == "were"
    assert c({"killer": "Reg Kol, Procurer", "killer_kind": "citizen"}) == "own_fight"
    assert c({"killer": "Reg Kol, Giant Chipmunk", "killer_kind": "animal"}) == "other_enemy"
    assert c({"killer": "Ama, Giantess", "killer_kind": "outsider"}) == "semi_megabeast"
    assert c({"killer": "x", "killer_kind": "were"}) == "were"           # (0.105.151's kinds)
    assert c({"cause": "THIRST"}) == "thirst_inside"
    assert c({}) == "unknown"
    mood = lambda day: [{"kind": "mood", "unit_id": 7, "day": day, "date": {"year": 252, "tick": 50000}}]
    assert c({"mood": "Raving", "cause": "BLEED"}, mood(41)) == "failed_mood"
    assert c({"mood": "Raving", "cause": "BLEED"}, mood(6)) == "stress_insanity"     # that mood ended well
    assert X.death_class({"mood": "Raving", "name": "U, Miner"}) == "unknown"        # no journal to tell
    assert c({"killer": "Reg Kol, Miner", "killer_kind": "citizen", "killer_mood": "Berserk"}) == "stress_insanity"
    # shut out: the last word counts; seen back inside, it is no longer so
    scan = lambda t, ids: {"kind": "decision", "rule": "entrances", "date": {"year": 252, "tick": t},
                           "result": {"scanned": True, "stranded_total": len(ids), "stranded": [{"id": i} for i in ids]}}
    assert c({"cause": "THIRST"}, [scan(88000, [7])]) == "stranded"
    assert c({"cause": "THIRST"}, [scan(88000, [7]), scan(89000, [])]) == "thirst_inside"
    assert c({"cause": "THIRST"}, [scan(80000, [7])]) == "thirst_inside"             # 8 days ago
    # a beast that came after the death did not cause it (v2's window ran both ways)
    beast = {"kind": "event", "event": {"kind": "arrival", "great": True, "unit_id": 99, "x": 5, "y": 5, "z": 5,
                                        "year": 252, "tick": 90500}}
    here = {"cause": "BLEED", "x": 5, "y": 5, "z": 5}
    assert c(here, [beast]) == "unknown" and c(here, [beast], version=2) == "great_beast"


@test("episodes: a chain under a month apart is one; a death with no date: unknown")
def _():
    m = DL.EPISODE_TICKS
    assert DL.episodes([]) == 0
    assert DL.episodes([{"tick": t} for t in (0, m - 1, 2 * m - 2, 3 * m)]) == 2
    assert DL.episodes([{"tick": 5}, {"tick": None}]) is None


# ------------------------------------------------------------ scenarios

@test("scenario_verdict: 6 of 6 good, 3 of 6 poor, 4-5 of 6 go on; exact errors 2.1% and 1.9% in batches of six")
def _():
    v = SS.scenario_verdict
    assert [v(s, 6) for s in (6, 5, 4, 3, 0)] == ["good", "go on", "go on", "poor", "poor"]
    assert v(0, 0) == "go on" and v(11, 12) == "good"
    assert SS.scenario_report(45, 60)["capped"] is True and SS.scenario_report(4, 6)["capped"] is False

    def run(p):
        live, end, n = {0: 1.0}, Counter(), 0
        while n < SS.CAP and live:
            nxt = Counter()
            for s, w in live.items():
                for i in range(7):
                    nxt[s + i] += w * math.comb(6, i) * p ** i * (1 - p) ** (6 - i)
            n, live = n + 6, {}
            for s, w in nxt.items():
                a = v(s, n)
                if a == "go on":
                    live[s] = w
                else:
                    end[a] += w
        return end
    assert run(0.5)["good"] <= 0.022 and run(0.9)["poor"] <= 0.02 and run(0.9)["good"] > 0.97
    for bad in ((7, 6), (-1, 6), (True, 6), (1.5, 6)):
        try:
            v(*bad)
            raise AssertionError(bad)
        except ValueError:
            pass
    try:
        v(1, 2, good=0.5, poor=0.9)
        raise AssertionError("good under poor")
    except ValueError:
        pass


@test("two arms: 12/12 against 4/12 better, turned round worse; false calls under 5% whatever the rate; strata pooled inside each save")
def _():
    v = SS.two_arm_verdict
    assert v(12, 12, 4, 12) == "better" and v(4, 12, 12, 12) == "worse" and v(3, 3, 1, 3) == "go on"
    assert v(6, 6, 1, 6) == "better" and v(6, 6, 2, 6) == "go on" and v() == "go on"
    assert SS.two_arm_report(20, 30, 18, 30)["capped"] is True
    # an easy and a hard save, unequal shares: pooled the new arm looks better, save by save it is the same
    strata = [(22, 24, 5, 6), (0, 6, 2, 24)]
    assert v(22, 30, 7, 30) == "better" and v(strata=strata) == "go on"

    memo = {}

    def call(a, b, n):
        if (a, b, n) not in memo:
            memo[a, b, n] = v(a, n, b, n)
        return memo[a, b, n]
    for p in (0.1, 0.3, 0.5, 0.7, 0.9):
        live, false = {(0, 0): 1.0}, 0.0
        step = [math.comb(3, i) * p ** i * (1 - p) ** (3 - i) for i in range(4)]
        for look in range(1, 11):
            nxt = Counter()
            for (a, b), w in live.items():
                for i in range(4):
                    for j in range(4):
                        nxt[a + i, b + j] += w * step[i] * step[j]
            live = {}
            for (a, b), w in nxt.items():
                c = call(a, b, 3 * look)
                if c == "better":
                    false += w
                elif c == "go on":
                    live[a, b] = w
        assert false <= 0.05, (p, false)


# ------------------------------------------------------------ the rule-writer

@test("the answer's JSON is found with braces in the prose before and after it")
def _():
    ans = {"proposals": [{"kind": "idea", "rule": "r", "idea": "i {now}", "why": "w"}]}
    text = "The set {drink, food} matters; e.g. {\"a\": 1}.\n```json\n" + json.dumps(ans) + "\n```\nDone {really}."
    assert RW._json_of(text) == ans
    assert RW.specs_from(text)[0]["problems"] == []
    r = RW.specs_from({"proposals": [{"kind": "adjust", "adjust": {"drink_per_dwarf": 25}, "primary": "deaths_were"}]})
    assert any("primary is an object" in p for p in r[0]["problems"]), r


@test("ask: no usable --noise, nothing is sent; with one its version and ranges reach the spec")
def _():
    sent = []

    class Reply:
        budget_tokens = 10
        text = json.dumps({"proposals": [{"kind": "adjust", "adjust": {"drink_per_dwarf": 25},
                                          "primary": {"measure": "deaths_were", "better": "lower", "min_effect": 1}}]})
    keep = RW.ask, RW.OUT_DIR
    try:
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            RW.ask, RW.OUT_DIR = (lambda dg, fort="", version=0: sent.append(version) or Reply()), d / "out"
            f = str(put(d / "F", REAL["F"]))
            base = ["ask", f, "--spend-tokens"]
            (d / "v9.json").write_text('{"_death_class_version": 9}')
            (d / "bare.json").write_text('{"_death_class_version": 3, "tps": {"6": {"range": null}}}')
            for extra in ([], ["--noise", str(d / "no.json")], ["--noise", str(d / "v9.json")],
                          ["--noise", str(d / "bare.json")]):
                assert RW.main(base + extra) == 2 and sent == [], extra
            (d / "n.json").write_text(json.dumps({"_death_class_version": 3, "deaths_were": {"24": {"range": 4}}}))
            assert RW.main(base + ["--noise", str(d / "n.json")]) == 0 and sent == [3]
            res = json.loads(next((d / "out").glob("proposals-*.json")).read_text())
            assert res[0]["problems"] == [], res
    finally:
        RW.ask, RW.OUT_DIR = keep


if __name__ == "__main__":
    finish()
