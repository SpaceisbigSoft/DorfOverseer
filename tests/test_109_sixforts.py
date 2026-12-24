"""(0.109 v3-sixforts) Six forts from one save that differ: seeds, stairs, charters, presets, the report."""

from __future__ import annotations

import copy
import json
import re
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
from harness import make_test, finish  # noqa: E402

sys.path[:0] = [str(ROOT / "brain"), str(ROOT / "tools")]
import planner  # noqa: E402,F401
import defence  # noqa: E402
import dfhack  # noqa: E402
import experiment  # noqa: E402
import fort_differences as FD  # noqa: E402
import fort_seed  # noqa: E402
import leanings  # noqa: E402
import masterplan  # noqa: E402
import overseer_world  # noqa: E402
import ruler_charter as C  # noqa: E402
import ruler_loop  # noqa: E402
import scorecard  # noqa: E402
import six_forts  # noqa: E402
import stairsite  # noqa: E402
from planner_core import Memory  # noqa: E402

test = make_test()
KEY = "Usnuspbuzong#1430"           # the six of 5 Dec: one world, one site
STATE = {"fort": {"save_dir": "region4", "site_id": 1430, "world": "Usnuspbuzong"},
         "date": {"year": 250, "tick": 1200, "season": "spring", "month": "Granite", "day": 2},
         "settings": {"traits": {"militarism": 150}, "preset": "War-hold"}, "dwarves": {"total": 7, "adults": 7}}


def seeds(run="202612231900-44ae"):
    return [fort_seed.make(KEY, run, {}, d, 5000 + i) for i, d in enumerate(six_forts.FORTS.values())]


@test("the fault: one save gave six forts one seed; now culture_update gives each folder and port its own")
def _():
    import tokens
    was, port, got = tokens.FORT_LABEL, dfhack.configured_port, []
    try:
        for i, d in enumerate(six_forts.FORTS.values()):
            tokens.FORT_LABEL, dfhack.configured_port = d, lambda p=5000 + i: p
            m = Memory()
            m.fort_run = "202612231900-44ae"
            overseer_world.say = overseer_world.journal = lambda *_a, **_k: None
            overseer_world.culture_update(copy.deepcopy(STATE), m, [], KEY)
            got.append(m.culture["seed"])
            # a reload: the culture comes back from the save, whatever the run or the folder says now
            m.fort_run, tokens.FORT_LABEL = "202701010000-ffff", "elsewhere"
            overseer_world.culture_update(copy.deepcopy(STATE), m, [], KEY)
            assert m.culture["seed"] == got[-1]
    finally:
        tokens.FORT_LABEL, dfhack.configured_port = was, port
    assert len(set(got)) == 6 and KEY not in got, got


@test("the seed: by folder, by port, by run; a fort from before keeps its own; 0 and a word make twins")
def _():
    assert len(set(seeds())) == 6 and not set(seeds()) & set(seeds("202612240000-0001"))
    assert fort_seed.make(KEY, "r", {}, "DF-AI", 5000) != fort_seed.make(KEY, "r", {}, "DF-AI", 5001)
    old = {"seed": KEY}
    assert fort_seed.settle(old, KEY, "r") == KEY
    assert fort_seed.make(KEY, "r", {"fort_seed": 0}, "DF-AI-B", 5001) == KEY
    assert fort_seed.make(KEY, "r", {"fort_seed": 7}, "DF-AI-B", 5001) == "Usnuspbuzong~7#1430" \
        == fort_seed.make(KEY, "q", {"fort_seed": 7}, "DF-AI-C", 5002)
    # sister forts of one site are still known as such (defence._shared leaves a site's own old runs out)
    assert all(s.rpartition("#")[2] == "1430" for s in seeds())
    was, defence.learning.load_player = defence.learning.load_player, lambda copy=False: {
        "design": {KEY: {"gate:hatch": {"n": 3, "failed": 3}}}}
    try:
        assert defence._shared(NS(culture={"seed": seeds()[2]})) == {}
    finally:
        defence.learning.load_player = was


@test("six seeds are six tastes: leanings, the turn of the levels, the drawn charters")
def _():
    lean = {json.dumps(leanings.own_leanings(s), sort_keys=True) for s in seeds()}
    turns = {json.dumps([masterplan.variety(NS(culture={"seed": s}, atlas={}), k) for k in ("temple", "dining", "jail")])
             for s in seeds()}
    assert len(lean) == 6 and len(turns) >= 5, (len(lean), len(turns))


@test("the founding asks with the fort's own seed, so a founding lost to a crash digs in the same place")
def _():
    def ask(culture, cfg=None):
        p = NS(action={"type": "found_fort"}, reason="")
        stairsite.ask_filter({}, NS(memory=NS(culture=culture, ext={}), cfg=cfg or {}, traits={}), [p], [])
        return p.action["site"].get("seed")
    assert [ask({"seed": s}) for s in seeds()] == seeds()
    assert ask({"seed": "x"}, {"stairsite_seed": 9}) == 9 and ask({}) is None


@test("in the real Lua: six forts of one embark dig in six places, each the same after a reload; the share is saved")
def _():
    try:
        import lupa.lua53  # noqa: F401
    except ImportError:
        return
    import test_109_stairsite as S

    def dig(name, seed, share=True, dry=True):
        S.world(name)
        a = S.ask(seed)
        if share and fort_seed.share(seed):
            a["share"] = S.LUA.table_from(fort_seed.share(seed))
        r = S.B.found_fort(dry, False, a)
        assert r.ok, r.error
        return r.x, r.y
    for run in ("a1", "b2", "c3"):
        for name in ("hills", "river"):
            got = [dig(name, s) for s in seeds(run)]
            assert len(set(got)) == 6, (name, run, got)
            assert min(max(abs(a[0] - b[0]), abs(a[1] - b[1])) for i, a in enumerate(got) for b in got[:i]) >= 4, got
            assert [dig(name, s) for s in seeds(run)] == got
    assert len({dig("hills", s, share=False) for s in seeds("b2")}) < 6      # (by the draw alone two met)
    dig("hills", seeds()[4], dry=False)
    assert list(S.W.persist["ai-overseer/found_seed"]["share"].values()) == [4, 6]
    assert len({dig("hills", KEY) for _ in range(3)}) == 1 and fort_seed.share(KEY) is None
    assert fort_seed.share("Us~7#1430") is None


@test("a named charter in scripted mode; six of the cast at least three fields apart; told to the sisters at once")
def _():
    cast = [C.EXAMPLES[c] for _p, c in six_forts.CAST.values()]
    assert min(C.distance(a, b) for i, a in enumerate(cast) for b in cast[:i]) >= 3
    presets = set(re.findall(r"\['([^']+)'\] = \{\w+ = -?\d", (ROOT / "lua" / "ai-overseer-settings.lua").read_text("utf-8")))
    assert {p for p, _c in six_forts.CAST.values()} <= presets, presets
    for want, by in (("The Hidden", C.EXAMPLES["The Hidden"]), ("", None), ("nobody", None)):
        ruler_loop.reset()
        ruler_loop.LIVE["spot_at"] = 5.0
        book = {"charter": None, "turns": {"council": 10}, "pending": None, "leases": [], "agenda": [], "ledger": []}
        s = copy.deepcopy(STATE)
        cfg = dict(ruler_loop.CONFIG, ruler_mode="scripted", ruler_charter=want)
        ruler_loop._turn(book, lambda: [], None, s, Memory(), cfg, 11, "run", "scripted", True, [])
        assert book["charter"] and (by is None or book["charter"] == by), want
        assert ruler_loop.LIVE["spot_at"] is None
        if by:
            assert book["charter"] is not by
    ruler_loop.reset()


@test("an experiment's identical forts stay identical: fort_seed 0 in every slot, taken out after the run")
def _():
    spec = {"id": "x", "written": "2026-12-23 20:00", "base": "region4", "preset": "War-hold", "seed": 1, "slots": None,
            "marks_h": [6], "arms": {"control": {}, "b": {"adjust": {"drink_per_dwarf": 25}}}}
    for row in experiment.plan(spec):
        sets = [x["args"]["set"] for x in row["steps"] if x["do"] == "write_config"]
        assert sets[0]["fort_seed"] == 0
        assert "fort_seed" in row["steps"][-1]["args"]["remove"]


@test("six_forts: a look writes nothing; --apply writes six configs and the presets; --twins takes it back")
def _():
    with tempfile.TemporaryDirectory() as t:
        docs = Path(t)
        for i, d in enumerate(six_forts.FORTS.values()):
            (docs / d / "brain").mkdir(parents=True)
            (docs / d / "brain" / "fort_seed.py").write_text("")
            (docs / d / "config.json").write_text(json.dumps({"dfhack_port": 5000 + i, "df_save_dir": f"D:\\{d}",
                                                              "df_launch": f"D:\\{d}\\df.exe", "pc_token_cap": 1,
                                                              "fort_seed": 0}), encoding="utf-8")
        cfg = lambda d: json.loads((docs / d / "config.json").read_text("utf-8"))  # noqa: E731
        before = [cfg(d) for d in six_forts.FORTS.values()]
        assert six_forts.main(["--docs", t]) == 0 and [cfg(d) for d in six_forts.FORTS.values()] == before
        assert six_forts.main(["--docs", t, "--apply"]) == 0
        after = [cfg(d) for d in six_forts.FORTS.values()]
        assert len({a["ruler_charter"] for a in after}) == 6 and all(
            a["ruler_mode"] == "scripted" and "fort_seed" not in a and a["pc_token_cap"] == 1 for a in after)
        assert json.loads(next((docs / "DF-AI-C" / "logs" / "config-history").iterdir()).read_text()) == before[2]
        # each line as the launcher's own pattern reads it
        common = (ROOT / "tools" / "launch" / "keepers-common.ps1").read_text(encoding="utf-8")
        rx = re.search(r"\$line -match '([^']+)' -and", common).group(1)
        lines = (docs / "DF-AI" / "logs" / six_forts.PRESETS).read_text("utf-8").splitlines()
        assert {m[1]: m[2] for x in lines if (m := re.match(rx, x))} == {k: p for k, (p, _c) in six_forts.CAST.items()}
        assert "Get-FortPreset $f" in common and "if (-not $preset) { $preset = Get-SharedPreset }" not in common
        assert six_forts.main(["--docs", t, "--twins", "--apply"]) == 0
        assert all(cfg(d)["fort_seed"] == 0 and cfg(d)["ruler_mode"] == "off" for d in six_forts.FORTS.values())
        lines = (docs / "DF-AI" / "logs" / six_forts.PRESETS).read_text("utf-8").splitlines()
        assert not [x for x in lines if re.match(rx, x)]
        # two folders on one game
        p = docs / "DF-AI-B" / "config.json"
        p.write_text(json.dumps(dict(cfg("DF-AI-B"), dfhack_port=5000)), encoding="utf-8")
        assert any("dfhack_port" in w for w in six_forts.look(docs)[1]) and six_forts.main(["--docs", t, "--apply"]) == 1


def fort(root: Path, name: str, preset: str, seed: str, x: int, hall: str, kinds) -> scorecard.Fort:
    d = root / name / "logs" / "forts" / "region4-1430"
    (d / "states").mkdir(parents=True)
    reg = [{"id": i, "kind": k, "phase": "done", "z": 100 - i, "style": {"hall": hall, "orient": i % 4},
            "bounds": {"x1": x, "x2": x + 9, "y1": 50, "y2": 60, "z": 100 - i}} for i, k in enumerate(kinds)]
    date = {"year": 251, "tick": 5000, "season": "spring"}
    (d / "states" / "251-spring.json").write_text(json.dumps({
        "date": date, "registry": reg, "founding": {"site": {"x": x, "y": 55}}, "wealth": 1000 * x,
        "settings": {"preset": preset}, "dwarves": {"adults": 10, "total": 10, "in_squads": 3, "stress": {"happy": 10}},
        "buildings": {"workshops": {"Still": 1}}, "stocks": {}, "military": {"squads": []}}), encoding="utf-8")
    rows = [{"kind": "decision", "date": {"year": 250, "tick": 100 + i}, "action": {"type": "start_project", "kind": k},
             "result": {"ok": True, "kind": k, "z": 100 - i, "tiles": 50}} for i, k in enumerate(kinds)]
    (d / "journal.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    (d / "ruler-log.jsonl").write_text(json.dumps({"event": "founded", "charter": {"obsession": hall, "taboo": None}}) + "\n")
    (d / "memory.json").write_text(json.dumps({"kinds": {"culture": json.dumps({"data": {"seed": seed}})}}), encoding="utf-8")
    return scorecard.Fort(name, root / name)


@test("the difference report: twins read as twins, forts that differ as different; the picture is written")
def _():
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        a = fort(t, "A", "War-hold", "s1", 20, "nave", ["workshops", "jail", "barracks"])
        b = fort(t, "B", "War-hold", "s1", 20, "nave", ["workshops", "jail", "barracks"])
        c = fort(t, "C", "Monastery", "s2", 80, "round", ["temple", "library", "bedrooms"])
        twins, how = FD.report([a, b])
        d = FD.distances(twins)
        assert all(d[p][0] in (0, None) for p in FD.PARTS), d
        said = " ".join(FD.alike(twins))
        assert all(f"the same {x}" in said for x in ("preset", "seed", "first stair", "charter")), said
        pair, how = FD.report([a, c])
        assert FD.alike(pair) == [], FD.alike(pair)
        d = FD.distances(pair)
        assert d["halls"][1]["levels begun, by kind"] == 1 and d["order"][0] == 1 and d["layout"][1]["first stair (x, y)"] == 1, d
        assert "Monastery" in FD.page(pair, how) and "more than luck" in FD.page(pair, how)
        try:
            from PIL import Image
        except ImportError:
            return
        FD.sheet([*twins, *pair], how, t / "x.png")
        assert Image.open(t / "x.png").size[0] == 1560


if __name__ == "__main__":
    finish()
