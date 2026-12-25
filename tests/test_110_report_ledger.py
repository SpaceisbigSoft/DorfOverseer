"""(0.110, 1.6) The effect files' loader and the effect ledger: seen, late, never, undone; a broken file costs only itself.

    python tests/test_110_report_ledger.py
"""

from __future__ import annotations

import contextlib
import json
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace as N

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402

import effect_ledger as L  # noqa: E402
import effects  # noqa: E402
import memstore  # noqa: E402

GOOD = '''
PACKAGE = "9.9"; SWITCH = "marks_on"; TITLE = "A test"; DONE = "it is done"
def grew(b, n, a, r):
    return None if "x" not in n else n["x"] > b.get("x", 0)
EFFECTS = [{"action": "grow", "what": "x grew", "within_days": 3, "check": grew, "class": "survival"},
           {"action": "grow2", "what": "x grew", "within_days": 3, "check": grew, "hold_days": 0},
           {"action": "bad", "what": "no check"}]
MEASURES = [{"name": "x now", "read": lambda s: s.get("x"), "good": ">= 2"}, {"name": "breaks", "read": lambda s: 1 / 0, "good": "0"}]
'''


def report(day, **more):
    return {"date": {"year": 250 + day // 336, "tick": day % 336 * 1200}, "tier": "daily", "dwarves": {"total": 7}, **more}


@contextlib.contextmanager
def ledger(*files):
    """The ledger over a folder of effect files of its own. Gives play(day, x, action) and rows()."""
    with tempfile.TemporaryDirectory() as d:
        for i, text in enumerate(files):
            (Path(d) / f"t{i}_x.py").write_text(text, encoding="utf-8")
        real, key = effects.load, f"T#{id(d)}"
        effects.load = lambda *a, **k: real(d)
        path = memstore.fort_dir(key) / L.FILE

        def play(day, x=None, act=None, **state):
            s = report(day, **({} if x is None else {"x": x}), **state)
            said = L.cycle(s, key, {})
            if act:
                L.note_actions([(N(action={"type": act}, rule="r"), {"ok": True})], s, key, {})
            return said

        def rows(kind="effect"):
            return [r for r in map(json.loads, path.read_text(encoding="utf-8").splitlines()) if r["kind"] == kind] if path.exists() else []
        play.key = key
        try:
            yield play, rows
        finally:
            effects.load = real
            L._FORTS.pop(key, None)
            real(again=True)


def verdicts(rows):
    return [r["verdict"] for r in rows()]


@test("seen: true in its days and still true after; one line however often it was asked meanwhile")
def _():
    with ledger(GOOD) as (play, rows):
        play(1, 0, "grow")
        play(2, 0, "grow")
        play(3, 1)
        assert rows() == []
        for d in (4, 5, 6):
            play(d, 1)
        r = rows()
        assert [(x["verdict"], x["took"], x["asked"], x["class"], x["package"]) for x in r] == [("seen", 2, 2, "survival", "9.9")], r


@test("late: only after its days; never: not in twice its days")
def _():
    with ledger(GOOD) as (play, rows):
        play(1, 0, "grow2")
        for d in range(2, 6):
            play(d, 0)
        play(6, 1)
        assert verdicts(rows) == ["late"]
        play(7, 5, "grow2")
        for d in range(8, 20):
            play(d, 5)
        assert verdicts(rows) == ["late", "never"] and rows()[-1]["day"] == 250 * 336 + 13, rows()


@test("undone: true, then two looks running not; one look alone is no way back")
def _():
    with ledger(GOOD) as (play, rows):
        play(1, 0, "grow")
        play(2, 1)
        play(3, 0)
        play(4, 1)
        play(5, 1)
        assert verdicts(rows) == []                      # the days it must hold begin anew
        play(6, 1)
        assert verdicts(rows) == ["seen"], rows()
        play(7, 0, "grow")
        for d, x in ((8, 1), (9, 0), (10, 0)):
            play(d, x)
        assert verdicts(rows) == ["seen", "undone"], rows()
        play(20, 0, "grow")
        for d in range(21, 27):
            play(d, d % 2)                               # to and fro
        assert verdicts(rows) == ["seen", "undone", "undone"], rows()


@test("(2.7) a day report may say seen, never 'never': a slow section in it may be days old, the full report has the word")
def _():
    with ledger(GOOD) as (play, rows):
        play(1, 0, "grow2")
        for d in range(2, 9):
            play(d, 0, tier="day")
        assert rows() == []
        play(9, 0)
        assert verdicts(rows) == ["never"], rows()
        play(10, 0, "grow2")
        play(11, 1, tier="day")
        assert verdicts(rows) == ["never", "seen"], rows()


@test("a section that failed is missing, not empty: no verdict from it but unknown")
def _():
    with ledger(GOOD) as (play, rows):
        play(1, 5, "grow2")
        for d in range(2, 9):
            play(d, 0, _errors={"x": "boom"})
        assert verdicts(rows) == ["unknown"]


@test("a restart keeps what is followed; an older save loaded drops what was ordered after it")
def _():
    with ledger(GOOD) as (play, rows):
        play(10, 0, "grow2")
        L.save(play.key)
        L._FORTS.pop(play.key)
        play(11, 3)
        assert verdicts(rows) == ["seen"] and len(rows("start")) == 2
        play(20, 0, "grow2")
        play(12, 9)
        play(13, 9)
        assert verdicts(rows) == ["seen"], rows()


@test("refused, waiting, nothing to do, dry runs: not followed; the switch off: nothing written")
def _():
    with ledger(GOOD) as (play, rows):
        play(1, 0)
        for r in ({"ok": False}, {"ok": True, "waiting": 3}, {"ok": True, "nothing_to_do": True}, None):
            assert L.note_actions([(N(action={"type": "grow"}, rule="r"), r)], report(1, x=0), play.key, {}) == 0
        n = len(rows("day"))
        L.cycle(report(2, x=1), play.key, {"effect_ledger_on": False})
        assert L.note_actions([(N(action={"type": "grow"}, rule="r"), {"ok": True})], report(2, x=0), play.key, {"effect_ledger_on": False}) == 0
        assert len(rows("day")) == n


@test("measures: once a day, only what changed; one that raises is no number and stops nothing")
def _():
    with ledger(GOOD) as (play, rows):
        for d, x in ((1, 1), (1, 7), (2, 1), (3, 4)):
            play(d, x)
        assert [(r["day"] - 250 * 336, r["m"]) for r in rows("day")] == [(1, {"t0_x.py": {"x now": 1.0}}), (3, {"t0_x.py": {"x now": 4.0}})], rows("day")


@test("broken files and entries: named and said once, the rest works")
def _():
    with ledger(GOOD, "def (", "import sys; sys.exit(3)", "TITLE = 'no number'") as (play, rows):
        said = play(1, 0, "grow2")
        assert len(said) == 1 and all(x in said[0] for x in ("t1_x.py", "t2_x.py", "t3_x.py", "t0_x.py:EFFECTS[2]")), said
        assert play(2, 2) == [] and verdicts(rows) == ["seen"]
        assert set(rows("start")[0]["broken"]) == {"t1_x.py", "t2_x.py", "t3_x.py", "t0_x.py:EFFECTS[2]"}
        assert rows("start")[0]["packages"]["t0_x.py"] == {"n": "9.9", "title": "A test", "on": None}, rows("start")


@test("good: the ways a wanted number is written")
def _():
    g = effects.good_test
    assert g("<= 5")(5) and not g("<= 5")(6) and g(">= 45%")(45) and g("0")(0) and not g("== 0")(1) and g("< 3")(2.9) and g(3)(3)
    assert g("fewer") is None and g(None) is None


@test("the repo's own files all load; the base keeps every check of its own")
def _():
    packs = effects.load(again=True)
    assert not effects.BROKEN, effects.BROKEN
    base = next(q for q in packs if q["file"] == "report_base.py")
    import effects.report_base as B
    assert len(B.EFFECTS) >= 40 and len(base["effects"]) == len(B.EFFECTS)


VARIANTS = '''
PACKAGE = "9.1"; SWITCH = None; TITLE = "Kills only"; DONE = ""
def beaten(b, n, a, r):
    return None if not a.get("kill") or "foes" not in n else n["foes"] == 0
EFFECTS = [{"action": "order", "what": "the foes are gone", "within_days": 3, "check": beaten, "hold_days": 0},
           {"action": "make", "rule": "mandate", "what": "fewer wanted", "within_days": 3, "check": lambda b, n, a, r: True, "hold_days": 0},
           {"action": "brew", "when": lambda a, r: a.get("of") == "wine", "what": "wine", "within_days": 3, "check": lambda b, n, a, r: True, "hold_days": 0}]
'''
PLAIN = '''
PACKAGE = "1.6"; BASE = True; SWITCH = None; TITLE = "The rest"; DONE = ""
def told(b, n, a, r):
    return n.get("orders") == 0 if "orders" in n else None
EFFECTS = [{"action": k, "what": "base " + k, "within_days": 1, "check": told, "class": "defence", "hold_days": 0} for k in ("order", "make", "brew")]
'''


@test("a package's check for one variant of an action leaves the base's check to the others; its \"unknown\" is not written")
def _():
    with ledger(VARIANTS, PLAIN) as (play, rows):
        def go(day, act, rule="r", **state):
            L.note_actions([(N(action=act, rule=rule), {"ok": True})], report(day, **state), play.key, {})
        play(1)
        go(1, {"type": "order", "clear": True})                       # only the base can tell, and it says no
        go(1, {"type": "order", "kill": [1]})                         # the package tells; the base's word is not needed
        go(1, {"type": "make"}), go(1, {"type": "make", "n": 2}, "mandate")
        go(1, {"type": "brew", "of": "ale"}), go(1, {"type": "brew", "of": "wine"})
        for d in range(2, 9):
            play(d, orders=1, foes=0)
        got = sorted((r["what"], r["target"].count("clear") + r["target"].count("wine"), r["verdict"], r["class"]) for r in rows())
        assert got == [("base brew", 0, "never", "defence"), ("base make", 0, "never", "defence"), ("base order", 1, "never", "defence"),
                       ("fewer wanted", 0, "seen", "defence"), ("the foes are gone", 0, "seen", "defence"), ("wine", 1, "seen", "defence")], got
        assert not L._FORTS[play.key]["open"]


LATE_OWN = '''
PACKAGE = "9.1"; SWITCH = None; TITLE = "Slow to tell"; DONE = ""
EFFECTS = [{"action": "order", "what": "own", "within_days": 9, "check": lambda b, n, a, r: n.get("own"), "hold_days": 0},
           {"action": "order", "what": "other", "within_days": 9, "check": lambda b, n, a, r: None, "hold_days": 0}]
'''


@test("one action, one word: the base's waits while the package's may still tell, also over a restart; the next time it counts anew")
def _():
    with ledger(LATE_OWN, PLAIN) as (play, rows):
        play(1, None, "order")
        play(2, orders=0)                                             # the base could say "seen" here
        L.save(play.key)
        L._FORTS.pop(play.key)
        play(3, orders=0)
        assert rows() == []
        play(4, orders=0, own=True)
        assert [(r["what"], r["verdict"]) for r in rows()] == [("own", "seen")], rows()
        for d in range(5, 10):
            play(d)
        assert len(rows()) == 1 and not L._FORTS[play.key]["open"], rows()
        play(10, None, "order")
        for d in range(11, 20):
            play(d, orders=0)                                         # this time only the base can tell
        assert [(r["what"], r["verdict"]) for r in rows()][1:] == [("base order", "seen")], rows()


@test("an older save: what the days after it showed is forgotten; a \"no\" of its last day and nothing after is unknown")
def _():
    with ledger(GOOD) as (play, rows):
        play(10, 0, "grow")
        play(12, 1)
        play(11, 0)
        x = L._FORTS[play.key]["open"][0]
        assert x["took"] is None and not x["told"], x
        play(30, 0, "grow2")
        play(33, 0)
        for d in range(34, 40):
            play(d)
        assert rows()[-1]["verdict"] == "unknown", rows()


@test("the repo's packages: an order cleared, an order to brew and a mandate's order each go to the check that can tell")
def _():
    by = effects.by_action(effects.load(again=True))

    def files(action, rule):
        return [(q["file"], spare) for q, e, spare in effects.chosen(by[action["type"]], action, {"ok": True}, rule)]
    assert ("report_base.py", True) in files({"type": "squad_orders", "clear": True}, "squad_recall")
    brew = files({"type": "work_order", "recipe": "brew_drink"}, "drink")
    assert ("report_base.py", False) in brew and ("world_mandates.py", False) not in brew, brew
    assert files({"type": "work_order", "recipe": "iron_bed"}, "mandate") == [("world_mandates.py", False)]


@test("a hold needs a look that says yes; one that nobody can read ends as unknown, not never and not open for ever")
def _():
    with ledger(GOOD) as (play, rows):
        play(1, 0, "grow")
        play(2, 1)
        for d in range(3, 20):
            play(d)                                                   # the section is gone
        assert verdicts(rows) == ["unknown"], rows()
        play(20, 0, "grow")
        play(21, 1), play(22, 0)
        for d in range(23, 40):
            play(d)
        assert verdicts(rows) == ["unknown", "unknown"] and not L._FORTS[play.key]["open"], rows()
        play(40, 0, "grow")
        play(41, 1), play(42), play(43), play(44), play(45, 1)
        assert verdicts(rows)[2:] == ["seen"], rows()


@test("a section kept from before the action is no witness; read anew, it is, and not late for it")
def _():
    with ledger(GOOD) as (play, rows):
        play(1, 0, "grow2")
        for d in range(2, 6):
            play(d, 7, perf={"kept_age": {"x": {"days": d - 0.5, "real_s": 9}}})
            assert rows() == [], (d, rows())
        play(6, 7, perf={"kept_age": {"x": {"days": 0.5}}, "cache_age": {"x": 6}})     # the bridge's own cache is older still
        assert rows() == []
        play(7, 7, perf={"kept_age": {"x": {"days": 0.5}}})
        assert [(r["verdict"], r["took"]) for r in rows()] == [("seen", 6)], rows()


@test("the base checks: the squad's barracks, the shooting slits, the cavern way's step, on report rows as the game gives them")
def _():
    import effects.report_base as B
    zone = next(e["check"] for e in B.EFFECTS if e["action"] == "water_zone")
    assert [zone({}, {"thirst": {"water_zones": n}}, {}, {}) for n in (0, 1, None)] == [False, True, None]
    c = {e["action"]: e["check"] for e in B.EFFECTS}
    old = {"military": {"barracks": [{"id": 9, "squads": [1]}, {"id": 8, "squads": {}}]}, "cavern_way": {"state": "breach"},
           "siege": {"entrances": [{"id": 1, "x": 133, "y": 127, "z": 165, "fortifications": 0}]}}
    new = json.loads(json.dumps(old).replace('"id": 8, "squads": {}', '"id": 8, "squads": [2]').replace('"breach"', '"ready"').replace('"fortifications": 0', '"fortifications": 1'))
    for a, act in (("gear_barracks_move", {"squad_id": 2, "zone_id": 8}), ("fortify_post", {"entrance_id": 7, "entrance_spot": "133,127,165"}), ("cavern_way", {})):
        assert c[a](old, new, act, {}) is True and c[a](old, old, act, {}) is False and c[a]({}, {}, act, {}) is None, a


@test("every base check and measure on a real report, whatever the action holds: a verdict or None, no error")
def _():
    import effects.report_base as B
    s = json.loads((ROOT / "tests/fixtures/real/region2-0.83-y62-spring.json").read_text(encoding="utf-8"))
    for e in B.EFFECTS:
        for a in ({"type": e["action"]}, {"type": e["action"], "squad_id": 1, "entrance_id": 1, "project_id": 1, "on": True, "units": [3], "orders": [1], "job": "mining",
                                          "zone_id": 2, "kind": "Still", "squads": [1], "entrance_spot": "1,2,3", "routine": "Ready", "site_id": 4, "lever_id": 5}):
            for r in ({"ok": True}, {"ok": True, "marked": 3, "order_id": 4, "squad_id": 1, "sent": [{"unit_id": 3}]}):
                for b, n in ((s, s), ({}, s), (s, {})):
                    assert e["check"](b, n, a, r) in (True, False, None), e["action"]
    for m in B.MEASURES:
        assert m["read"]({}) is None and (m["read"](s) is None or m["read"](s) >= 0), m["name"]


@test("the overseer calls it, and config.json can switch it off")
def _():
    src = (ROOT / "brain" / "overseer_cycle.py").read_text(encoding="utf-8")
    assert "effect_ledger.cycle(state, key" in src and "effect_ledger.note_actions(results, state, key" in src
    import switches_off
    assert switches_off.ELSEWHERE["effect_ledger_on"] == "effect_ledger" and L.CONFIG["effect_ledger_on"] is True


if __name__ == "__main__":
    finish()
