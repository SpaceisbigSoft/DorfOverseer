"""(0.109) The bench's group `firsts`: brain/scenario_firsts.py, lua/ai-scenario-firsts.lua and their
places in scenario_bench.py. No game: whole made-up runs, the judge on reports of real forts (the bench runs
of 23 Dec, F of 5 Dec), the real free chooser, the Lua over strict fakes.

    python tests/test_109_neverseen.py
"""

from __future__ import annotations

import ast
import contextlib
import copy
import gzip
import io
import json
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

import scenario_bench as SB  # noqa: E402
import scenario_defs as SD  # noqa: E402
import scenario_fake as SF  # noqa: E402
import scenario_firsts as F  # noqa: E402
import scenario_times as ST  # noqa: E402

REAL = json.loads(gzip.decompress((ROOT / "tests/fixtures/f109/firsts.json.gz").read_bytes()))

EARLY = json.loads(gzip.decompress((ROOT / "tests/fixtures/f109/firsts_early.json.gz").read_bytes()))


def tick(s):
    return s["date"]["year"] * 403200 + s["date"]["tick"]


def judged(name, reports, ext=None, names=None, others=(), final=True):
    """The judge over rows the overseer's own hook writes from these reports."""
    feature = F.SCENARIOS[name]["rule"]["feature"]
    with tempfile.TemporaryDirectory() as t:
        for i, s in enumerate(reports):
            m = SimpleNamespace(ext=(ext or [{}] * 9)[i], missions_seen={"proven": 1} if i else {},
                                chronicle={"entries": [{"k": "founded", "y": 250}]})
            F.note(Path(t) / F.WATCH, feature, s, m)
        ev = F.read(t)
    base = {"year": 1, "tick": 0, "citizens": [1], "soldiers": [], "outside": [], "beyond": [], "entrances": [], "staged": [], "dangers": []}
    tr = SD.Track(SD.SCENARIOS[name], {"what": "goods"}, {**base, "names": (names or [{}])[0]})
    for d in range(1, 30):
        tr.update({**base, "tick": d * 1200, "names": (names or [{}])[-1], "dangers": [{"id": 5, "name": o} for o in others]})
    return SD.judge(tr, {"cycles": 9, "errors": 0, "restarts": 0, "first": ev}, final=final), ev


def late(change=None):
    s = copy.deepcopy(REAL["late"])
    if change:
        change(s)
    return s


@test("each scenario passes, fails and is void in a whole made-up run; a pass comes early, a fail brings its bundle")
def _():
    for name in F.GROUP:
        for how in ("pass", "fail", "void"):
            r = SF.play(name, how, log=lambda *a: None)
            assert r["outcome"] == how and not r.get("trouble"), (name, how, r["reasons"], r.get("trouble"))
            assert r["first"]["bundle"]["field"] and "first" not in r["ai"], r["first"]
            assert (r["played_days"] < 7) if how == "pass" else True


@test("the messenger, on the real reports of 23 Dec: sent, home, NoContact -> Peace is a pass; the old stopped run is not")
def _():
    (got, why), ev = judged("first_contact", [REAL["before"], REAL["after"]])
    assert got == "pass" and "Pantswordy: NoContact is now Peace" in why[0], (got, why)
    assert ev["good"][0]["f"]["last"]["result"] == "stopped" and ev["good"][1]["f"]["last"]["result"] == "sent"
    (got, why), _ = judged("first_contact", [REAL["before"], REAL["before"]])
    assert got == "fail" and "never sent" in why[0], (got, why)
    home = copy.deepcopy(REAL["after"])
    for x in home["missions"]["sites"]["nearest"]:
        x["relation"] = "NoContact"
    (got, why), _ = judged("first_contact", [REAL["before"], home])
    assert got == "fail" and "still reads NoContact" in why[0], (got, why)


@test("its bundle: the World screen of this run only (the game's file holds other copies' runs), small, with the words read")
def _():
    with tempfile.TemporaryDirectory() as t:
        d = Path(t) / "forts" / "k"
        d.mkdir(parents=True)
        (d / "mission-send.json").write_text(json.dumps({"runs": REAL["runs"]}), encoding="utf-8")
        for s in (REAL["before"], REAL["after"]):
            F.note(Path(t) / F.WATCH, "contact", s, SimpleNamespace())
        b = F.bundle(t, "contact", REAL["journal"])
        text = json.dumps(b)
        assert "Done assigning" in text and b["screen"]["result"] == "sent" and len(text) < 40000, len(text)
        assert [r.get("event") for r in b["journal"]][-1] == "back" and b["journal_n"] == len(REAL["journal"])
        last = REAL["after"]["missions"]["send"]["last"]
        assert F.screens(t, {"tick": last["tick"], "result": "stopped"}) is None
        # nothing new on the screen: another copy's text is not shown as this run's
        (Path(t) / F.WATCH).unlink()
        F.note(Path(t) / F.WATCH, "contact", REAL["before"], SimpleNamespace())
        assert F.bundle(t, "contact", [])["screen"] is None


@test("F of 5 Dec has what the seven late scenarios need, and each effect in its report's own field is a pass")
def _():
    s = late()
    s["renewal"] = {"n": 0, "can": {}, "past": []}
    s["inner_depot"] = {"step": "plan"}

    def after(fn):
        x = copy.deepcopy(s)
        fn(x)
        return x

    def book(x):
        x["paper"]["writing"]["copies"] += 1

    def show(x):
        x["artifacts"]["counts"]["displayed"] = 1

    def ward(x):
        h = next(v for v in x["locations"]["list"] if v["type"] == "HOSPITAL")
        h["have"].update({k: v for k, v in h["want"].items() if k in h["have"]})

    def place(x):
        x["projects"]["open"].append({"id": 80, "kind": "temple", "phase": "dig", "ruler": True, "dig": {"dug": 4, "total": 60}})

    def renew(x):
        x["renewal"] = {"n": 1, "can": {}, "past": [{"n": 1, "kind": "furniture", "ok": True, "what": "4 old tables", "became": "finer"}]}

    def depot(x):
        x["inner_depot"] = {"step": "lower", "inside": True, "joined": 0, "gate_up": True}
    for name, fn in (("first_books", book), ("first_display", show), ("first_hospital", ward), ("first_place", place),
                     ("first_renewal", renew), ("first_depot", depot)):
        (got, why), ev = judged(name, [s, after(fn)])
        assert ev["unread"] is None and got == "pass", (name, got, why, ev["unread"])
        (got, why), _ = judged(name, [s, s])
        assert got == "fail" and why[1].startswith("looked for: "), (name, got, why)
        assert judged(name, [s, s], final=False)[0] is None, name
        (got, why), _ = judged(name, [s, s], others=["a titan"])
        assert got == "void" and "a titan" in why[0], (name, why)
    row = judged("first_hospital", [s, s])[1]["start"]["f"]["short"]
    assert set(next(iter(row.values()))) == {"powder", "soap"}, row      # (no "copies": a hospital has none to keep)


@test("names: a pass needs both, read from the game, and the squad's in the report too")
def _():
    s = late()
    named = late(lambda x: x["military"]["squads"][0].update(name="Ash and Iron"))
    sid = str(s["military"]["squads"][0]["id"])
    both = {"zones": {"30": "Copperwake"}, "squads": {sid: "Ash and Iron"}}
    assert judged("first_names", [s, named], names=[{"zones": [], "squads": []}, both])[0][0] == "pass"
    for names, rep in (({**both, "zones": []}, named), (both, s)):
        assert judged("first_names", [s, rep], names=[{}, names])[0][0] == "fail", names
    # (review) names nobody could read are no proof that none was given
    (got, why), _ = judged("first_names", [s, named], names=[{}, None])
    assert got == "void" and "could not be read" in why[0], (got, why)


@test("a save that can't show it is void at once; a section that was not read is no evidence")
def _():
    small = late(lambda x: x["dwarves"].update(total=11))
    small["inner_depot"] = {"step": "plan"}
    for name in ("first_place", "first_depot"):
        (got, why), _ = judged(name, [small], final=False)
        assert got == "void" and "11 dwarves" in why[0], (name, got, why)
    (got, why), ev = judged("first_books", [late(lambda x: x.update(paper={"error": "x"}))])
    assert got == "void" and "paper was not read" in why[0] and ev["start"] is None, why


@test("the settings each run lays down are the planner's and the ruler's own; the hook writes a row a cycle")
def _():
    import features
    import ruler_loop
    from planner_core import PLANNER_CONFIG
    features.load()
    for n, sc in F.SCENARIOS.items():
        assert set(sc.get("config", {})) <= set(PLANNER_CONFIG), n
        assert set(sc.get("ruler", {})) <= set(ruler_loop.CONFIG), n
    import ruler_arms
    was = ruler_loop.cycle, ruler_arms.scripted
    try:
        with tempfile.TemporaryDirectory() as t:
            assert F.install(t) is None and ruler_loop.cycle is was[0]
            F.write_settings(t, "goblins")
            assert not list(Path(t).iterdir())
            F.write_settings(t, "first_contact")
            assert F.install(t) == "contact" and ruler_arms.scripted is was[1]
            ruler_loop.cycle(REAL["before"], SimpleNamespace(ext={}), {"ruler_mode": "off"})
            assert F.read(t)["start"]["f"]["messenger"] == "Kol Letmosisul"
            F.write_settings(t, "first_place")
            assert F.install(t) == "place" and ruler_arms.scripted is not was[1]
    finally:
        ruler_loop.cycle, ruler_arms.scripted = was


@test("the real free chooser: `place` is offered halls only; `names` decrees one hall and one squad, each once")
def _():
    import ruler_arms
    import ruler_loop
    from ruler_fake import KINDS, World
    seen = []
    offers = [{"id": i, "kind": i.split(":")[0], "title": "x", "params": "name"} for i in ("name_hall:3", "name_hall:4", "name_squad:7")]
    real = ruler_arms.scripted
    try:
        for feature in ("names", "place"):
            w = World().install()
            sys.modules["ruler_catalog"].HALLS = ("temple",)
            sys.modules["ruler_catalog"].decrees = lambda **k: offers
            w.cfg.update(ruler_arm_days=2)

            def spy(book, menu, *a):
                seen.append((feature, {r["kind"] for r in menu}))
                return real(book, menu, *a)
            ruler_arms.scripted = F.narrowed(spy, feature)
            for _ in range(6):
                w.day()
            if feature == "names":
                assert [d["id"] for d in w.book["decrees"]] == ["name_hall:3", "name_squad:7"], w.book["decrees"]
                assert w.book["decrees"][0]["what"] in ruler_arms.HALL_NAMES and w.book["decrees"][1]["what"] in ruler_arms.SQUAD_NAMES
            else:
                assert w.book["leases"][0]["kind"] == "temple", w.book["leases"]
        assert ("names", set(KINDS)) in seen and ("place", {"temple"}) in seen, seen
    finally:
        ruler_arms.scripted = real
        sys.modules.pop("ruler_catalog", None)
        ruler_loop.reset()


@test("the group is reckoned at under 90 real minutes, and `all` leaves it out")
def _():
    assert sum(ST.estimate(n, SD.SCENARIOS[n], None, [])[0] for n in F.GROUP) < 90
    ran = []
    old, SB.one_slot = SB.one_slot, lambda a, names, popen: ran.append(names) or 0
    try:
        assert SB.main(["batch", "--scenarios", "all", "--slot-dir", "a", "--game-dir", "g", "--save", "s", "--out-dir", "o"]) == 0
    finally:
        SB.one_slot = old
    assert "goblins" in ran[0] and not set(ran[0]) & set(F.GROUP)


def save(d: Path, mb: float) -> Path:
    d.mkdir(parents=True)
    (d / "world.sav").write_bytes(b"x" * int(mb * 1000))
    return d


@test("one command: each scenario on its own save; F's largest old one is taken; none found: the early one alone")
def _():
    class Done:
        def wait(self, *_a):
            return 0
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        save(t / "DF-B" / "old-saves" / "2026-12-05-B" / "autosave 2", 90)
        save(t / "DF-F" / "old-saves" / "2026-11-28-F" / "autosave 1", 40)
        best = save(t / "DF-F" / "old-saves" / "2026-12-05-F" / "autosave 2", 80)
        save(t / "Dwarf Fortress" / "old-saves" / "2026-12-05-A" / "autosave 2", 70)
        save(t / "DF-F" / "old-saves-2023" / "waterfallpyramid", 200)       # (the player's own: never)
        import save_check
        cmds = []

        def popen(cmd, **_k):
            cmds.append(cmd)
            return Done()
        old = SB.subprocess.Popen, save_check.damage
        SB.subprocess.Popen, save_check.damage = popen, lambda p: None
        argv = ["firsts", "--slot-dir", str(t / "slot"), "--save", "autosave 3", "--out-dir", str(t / "out")]
        out = io.StringIO()
        try:
            with contextlib.redirect_stdout(out):
                SB.main([*argv, "--game-dir", str(t / "DF-B")])
                n = len(cmds)
                SB.main([*argv[:-1], str(t / "out2"), "--game-dir", str(t / "alone" / "DF-B")])     # (a batch folder is named by the second)
                assert SB.main(["firsts", "--saves", "--game-dir", str(t / "DF-B")]) == 0
                assert SB.main(["firsts", "--game-dir", str(t / "DF-B")]) == 3
        finally:
            SB.subprocess.Popen, save_check.damage = old

        def of(c, k):
            return c[c.index(k) + 1]
        got = {of(c, "--scenario"): of(c, "--save") for c in cmds[:n]}
        assert list(got) == list(F.GROUP) and {got.pop("first_contact"), got.pop("first_names")} == {"autosave 3"} and set(got.values()) == {str(best.resolve())}, got
        assert [of(c, "--scenario") for c in cmds[n:]] == ["first_contact", "first_names"]
        # (review) the six left out are told, so the batch does not read as a whole one that passed
        rows = json.loads(next((t / "out2").glob("*/batch.json")).read_text(encoding="utf-8"))["runs"]
        assert [r["outcome"] for r in rows] == ["void"] * 2 + ["not run"] * 6 and "no late" in rows[-1]["reasons"][0], rows
        assert "waterfallpyramid" not in out.getvalue() and "2026-12-05-B" in out.getvalue()
        assert "2026-12-05-A" in out.getvalue()         # (review) fort A's game folder has no DF- in its name


@test("B's autosave 3 of the bench of 23 Dec (11 dwarves, year 251): the messenger and the names can run on it, the rest is void")
def _():
    s = EARLY["state"]
    s = {**s, "renewal": {"n": 0, "can": {}, "past": []}, "inner_depot": {"step": "plan"}}
    assert s["dwarves"]["total"] == 11 and s["date"]["year"] == 251 and s["military"]["squads"] == []
    void = {n: judged(n, [s], final=False)[0] for n in F.GROUP}
    assert {n for n, v in void.items() if v is None} == {n for n in F.GROUP if F.SCENARIOS[n]["save"] == F.EARLY} \
        == {"first_contact", "first_names"}, void
    (got, why), _ = judged("first_names", [s])           # (the overseer made no squad in all those days)
    assert got == "void" and "none was made" in why[0], (got, why)


@test("on that save the messenger is sent at once, not on day 9: the bench's own gap between two contacts")
def _():
    import planner  # noqa: F401
    import planner_world
    from planner_core import PLANNER_CONFIG
    s = copy.deepcopy(EARLY["state"])
    m = SimpleNamespace(world_seen=copy.deepcopy(EARLY["world_seen"]), missions_seen={}, crisis=None)

    def day(d):
        s["date"]["tick"] = 209 + d * 1200
        x = planner_world._contact_site(s, m, 100830375)
        return x and x["name"]
    assert [day(d) for d in (0, 6, 9)] == [None, None, "Pantswordy"]
    conf = F.SCENARIOS["first_contact"]["config"]
    was = {k: PLANNER_CONFIG[k] for k in conf}
    try:
        PLANNER_CONFIG.update(conf)
        assert day(0) == "Pantswordy" or day(1) == "Pantswordy", day(1)
    finally:
        PLANNER_CONFIG.update(was)


@test("on that save the ruler names both though nothing on its menu can begin; without the hook it never held a council")
def _():
    import ruler_arms
    import ruler_loop
    was = ruler_loop.cycle, ruler_arms.scripted, ruler_arms.feasible, sys.modules.pop("ruler_catalog", None)
    from planner_core import Memory

    def play():
        s, m = copy.deepcopy(EARLY["state"]), Memory()
        s["military"]["squads"] = []
        ruler_loop.reset()
        for d in range(6):
            s["date"]["tick"] = 209 + d * 1200
            if d:                                          # (the overseer's first squad, made on day 1)
                s["military"]["squads"] = [{"id": 192, "name": "", "members": 2, "power": {"armored": 0}}]
            ruler_loop.cycle(s, m, {**ruler_loop.CONFIG, **F.SCENARIOS["first_names"]["ruler"]})
        return [d["id"].split(":")[0] for d in m.ext["ruler"]["decrees"]]
    try:
        assert play() == []
        with tempfile.TemporaryDirectory() as t:
            F.write_settings(t, "first_names")
            F.install(t)
            assert play() == ["name_hall", "name_squad"]
    finally:
        ruler_loop.cycle, ruler_arms.scripted, ruler_arms.feasible, _m = was
        ruler_loop.reset()


def rows_of(feature, *facts, at=None):
    """An `ev` of rows as F.read gives it, a day apart from the staging's tick (403200 + 0) on."""
    good = [{"tick": 403200 + (at[i] if at else (i + 1) * 1200), "pop": 99, "f": f} for i, f in enumerate(facts)]
    return {"rows": len(good), "unread": None, "blind": 0, "start": good[0], "good": good}


def verdict(name, ev, final=True):
    base = {"year": 1, "tick": 0, "citizens": [1], "soldiers": [], "outside": [], "beyond": [], "entrances": [], "staged": [], "dangers": []}
    tr = SD.Track(SD.SCENARIOS[name], {"what": "goods"}, base)
    for d in range(1, 31):
        tr.update({**base, "tick": d * 1200})
    return SD.judge(tr, {"cycles": 9, "errors": 0, "restarts": 0, "first": ev}, final=final)


@test("(review) what was done before the goods came is not their doing")
def _():
    lib = {"id": 5, "paper": 0, "want": 10, "books": 3, "blank": 0, "jobs": {}}

    def f(n):
        return {"writing": {"own": 0, "copies": n}, "libraries": [lib], "sheets": 0, "quires_blank": 0}
    assert verdict("first_books", rows_of("books", f(0), f(1), f(1), at=[-1200, -300, 900]))[0] == "fail"
    assert verdict("first_books", rows_of("books", f(0), f(1), f(2), at=[-1200, 900, 2100]))[0] == "pass"
    assert verdict("first_books", rows_of("books", f(0), f(1), at=[-1200, -300]), final=False) is None


@test("(review) the messenger has to be home: the relation alone changes while he is away")
def _():
    a, b = copy.deepcopy(REAL["before"]), copy.deepcopy(REAL["after"])
    with tempfile.TemporaryDirectory() as t:
        for s, seen in ((a, {}), (b, {"proven": None})):
            F.note(Path(t) / F.WATCH, "contact", s, SimpleNamespace(missions_seen=seen))
        ev = F.read(t)
        got, why = verdict("first_contact", ev)
        assert got == "fail" and "did not come home" in why[0], (got, why)
        F.note(Path(t) / F.WATCH, "contact", b, SimpleNamespace(missions_seen={"proven": 7}))
        assert verdict("first_contact", F.read(t))[0] == "pass"


@test("(review) a ward filled out of another's store is no full hospital; full once, then used by a patient, is one")
def _():
    def f(**short):
        return {"hospitals": 2, "short": {k: v for k, v in short.items()}, "store": {}, "kiln": 1}
    lack = {"powder": [0, 5]}
    assert verdict("first_hospital", rows_of("hospital", f(a=lack, b={}), f(a={}, b=lack)))[0] == "fail"
    assert verdict("first_hospital", rows_of("hospital", f(a=lack, b={}), f(a={}, b={}), f(a=lack, b={})))[0] == "pass"


@test("(0.109.2) a hospital full by DF's count alone is no void: its promised goods must come in; dropped jobs are no pass")
def _():
    def f(waiting, came=0):
        return {"hospitals": 1, "short": {"a": {}}, "store": {}, "kiln": 1,
                "carry": {"waiting": waiting, "by": {"powder": waiting} if waiting else {}, "tried": 3, "came": came, "gone": 0,
                          "plain": 0, "plain_came": 0}}
    assert verdict("first_hospital", rows_of("hospital", f(0), f(0)))[0] == "void"
    assert verdict("first_hospital", rows_of("hospital", f(5), f(2, 3)))[0] == "fail"
    assert verdict("first_hospital", rows_of("hospital", f(5), f(0, 1)))[0] == "fail", "four jobs ended with nothing moved"
    got = verdict("first_hospital", rows_of("hospital", f(5), f(0, 5)))
    assert got[0] == "pass" and "5 powder" in str(got), got


@test("(review) the ruler's hall is seen behind eight projects of the fort's own")
def _():
    s = copy.deepcopy(REAL["late"])
    s["projects"]["open"] = [{"id": i, "kind": "bedrooms", "phase": "dig", "dig": {"dug": 1, "total": 9}} for i in range(9)]
    b = copy.deepcopy(s)
    b["projects"]["open"].append({"id": 80, "kind": "temple", "phase": "dig", "ruler": True, "dig": {"dug": 4, "total": 60}})
    assert judged("first_place", [s, b])[0][0] == "pass"


@test("(review) a report not read for days at the end is no evidence for a fail; one row missed is")
def _():
    for missed, want in ((1, "fail"), (4, "void")):
        with tempfile.TemporaryDirectory() as t:
            for d in range(8):
                s = copy.deepcopy(REAL["late"])
                s["date"] = {"year": 2, "tick": d * 1200}
                if d >= 8 - missed:
                    s["paper"] = {"error": "x"}
                F.note(Path(t) / F.WATCH, "books", s, SimpleNamespace(ext={}))
            got, why = verdict("first_books", F.read(t))
            assert got == want, (missed, got, why)


# --- the Lua ------------------------------------------------------------------------------------------------------

WORLD = next(n.value.value for n in ast.parse((ROOT / "tests/test_106_scenario.py").read_text(encoding="utf-8")).body
             if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "LUA_WORLD")
MORE = r"""
local env, W, src, H = ...
local g, df, S = env.df.global, env.df, H.strict
W.items, W.grade = {}, {}
g.world.raws = {plants = {all = {{id = 'REED', material = {{id = 'STRUCTURAL'}, {id = 'PAPER'}}}}}}
df.item_type = {SHEET = 90, BAG = 33, BOULDER = 5, TABLE = 21, CHAIR = 10}
df.item = {find = function(id) return W.items[id] end}
env.dfhack.matinfo = {find = function(a, b)
    local t = b and (a .. ':' .. b) or a
    if W.no_mat and t:find(W.no_mat) then return nil end
    return {type = 400, index = #t, token = t}
end}
env.dfhack.df2utf = function(s) return s end
env.dfhack.units.isAdult = env.dfhack.units.isAdult or function() return true end
env.dfhack.items = {createItem = function(u, ty, sub, mt, mi, grown)
    assert(u and ty and sub == -1 and mt == 400 and mi and grown == false)
    if W.no_item then return {} end
    W.made = (W.made or 0) + 1
    local id = 7000 + W.made
    W.items[id] = S('item_tablest', {id = id, flags = {on_ground = not W.lost, forbid = true}})
    W.items[id].setQuality = function(_, q) W.grade[id] = q end
    return {W.items[id]}
end}
df.building = {find = function(id) return id == 30 and {name = 'Copperwake'} or nil end}
df.squad = {find = function(id) return id == 7 and {alias = 'Ash and Iron'} or nil end}
local old = env.reqscript
local mod = setmetatable({}, {__index = env})
mod.reqscript = function(n) if n == 'ai-feat-naming' then return {NAMES_KEY = 'ai-overseer/names'} end return old(n) end
env.reqscript = function(n) if n == 'ai-scenario-firsts' then return mod end return old(n) end
assert(load(src, 'ai-scenario-firsts', 't', mod))()
"""


def world(mark="r1"):
    from lupa.lua53 import LuaRuntime
    from strict_fakes import install
    lua = LuaRuntime(unpack_returned_tuples=True)
    h = lua.table()
    install(lua, h)
    env, w = lua.execute(WORLD, (ROOT / "lua/ai-feat-scenario.lua").read_text(encoding="utf-8"), h)
    lua.execute(MORE, env, w, (ROOT / "lua/ai-scenario-firsts.lua").read_text(encoding="utf-8"), h)
    w.decode = lambda t: lua.table_from(json.loads(t))
    tmp = tempfile.TemporaryDirectory()
    w.save_path = tmp.name
    if mark:
        w.site["ai-overseer/run"] = lua.table_from({"id": "any"})
        (Path(tmp.name) / "ai-scenario.json").write_text(json.dumps({"copy": "AI Run X", "run_id": mark}))

    def ask(op, **q):
        def to(v):
            return lua.table_from({k: to(x) for k, x in v.items()}) if isinstance(v, dict) else v
        return env.handle(to({"op": op, "run": "r1", **q}))
    ask.keep = tmp
    return ask, w, lua


@test("Lua: goods are made only on a marked copy, inside, read back free; a dry run and a refusal make nothing")
def _():
    need_lua()
    for what, n in (("sheets", 10), ("plaster", 12), ("furniture", 8)):
        args = {"what": what, "count": 10 if what == "sheets" else 6 if what == "plaster" else 4}
        ask, w, _lua = world()
        r = ask("goods", args=args, dry=True)
        assert r.ok is True and w.made is None, r.error
        r = ask("goods", args=args)
        assert r.ok is True and r.what == what and r.placed == n == w.made and not w["items"][7001].flags.forbid, (what, r.error)
        assert (w.grade[7001] == 5) == (what == "furniture")
        ask, w, _lua = world(mark=None)
        assert ask("goods", args=args).unmarked is True and w.made is None
        ask, w, _lua = world()
        w.halted = True
        assert ask("goods", args=args).rejected is True and w.made is None
        ask, w, _lua = world()
        w.lost = True
        r = ask("goods", args=args)
        assert r.ok is False and not r.rejected and "when read back" in r.error
        ask, w, _lua = world()
        w.no_item = True
        assert "no item" in ask("goods", args=args).error
    ask, w, _lua = world()
    w.no_mat = "GYPSUM"
    assert "gypsum" in ask("goods", args={"what": "plaster"}).error and w.made is None
    assert "what is" in ask("goods", args={"what": "gold"}).error and "count" in ask("goods", args={"what": "sheets", "count": 99}).error


@test("Lua: the names the AI gave are read from the zone and the squad, and only when asked for")
def _():
    need_lua()
    ask, w, lua = world()
    w.site["ai-overseer/names"] = lua.eval("{zones = {['30'] = 'Copperwake', ['31'] = 'gone'}, squads = {['7'] = 'Ash and Iron'}}")
    r = ask("watch", firsts=True)
    assert r.names.zones["30"] == "Copperwake" and r.names.zones["31"] is None and r.names.squads["7"] == "Ash and Iron"
    assert ask("watch").names is None


if __name__ == "__main__":
    finish()
