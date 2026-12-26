"""(0.110) The outside review of the saga, the quiet notes and the camera: each fault it found that was real.

    python tests/test_110_story_review.py
"""

from __future__ import annotations

import json
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
from harness import finish, need_lua, test  # noqa: E402
need_lua()
import harness  # noqa: E402
harness.test = lambda _name: lambda fn: fn          # (the camera's fake game only, not its tests again)
import test_110_story_camera as C  # noqa: E402
harness.test = test
import quiet_notes as Q  # noqa: E402
import saga  # noqa: E402
import saga_from_journals as tool  # noqa: E402
import saga_tales as T  # noqa: E402

Y = saga.YEAR_TICKS


@test("two dwarves the AI couldn't get to a drink are two matters; so are two who lie in bed")
def _():
    for what in ("has no way to drink and the AI could not open one",
                 "is in bed, can't stand to walk to a drink and the AI could not get water to them"):
        a, b = f'Urist Ab "X", Miner {what}', f'Kib Ab "Y", Miner {what}'
        assert Q.matter(a) != Q.matter(b), what
        _todo, own = Q.his([a, b])
        assert len(Q.fresh("k", own, 5, {})) == 2


@test("a note that could not be written to notes.log is written when it can be")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp) / "f"
        Q.SEEN.clear(), Q._FULL.clear()
        n = ["the alarm is up: 3 near"]
        d.write_text("a file where the folder should be")
        Q.printed(d, "k", n, 5, "5 Granite")
        d.unlink()
        Q.printed(None, "k", n, 6, "6 Granite")
        Q.printed(d, "k", n, 7, "7 Granite")
        Q.printed(d, "k", n, 8, "8 Granite")
        assert (d / "notes.log").read_text(encoding="utf-8") == "[7 Granite] the alarm is up: 3 near\n"


def two_seasons(first: bool, second: bool, a, b):
    s = saga.Saga(rows=[], tales=first)
    s.st["seed"] = "f"
    for n, (tales, (pop, away)) in enumerate(((first, a), (second, b))):
        s.tales = tales
        s.add(f"office:{n}", "office", 257 * Y + n * Y // 4 + 5, [], "somebody became mayor", 18)
        s.tell(257 * 4 + n, pop=pop, away=away)
    return [r["text"] for r in s.rows if r["kind"] == "story"][-1]


@test("the way of counting changed between two seasons: no change of numbers is told; the same way: it is")
def _():
    for first, second, a, b in ((False, True, (84, None), (106, 22)), (True, False, (106, 22), (84, None))):
        t = two_seasons(first, second, a, b)
        assert "more" not in t and "fewer" not in t, t
    assert "three fewer" in two_seasons(True, True, (90, None), (87, None))
    assert "three fewer" in two_seasons(False, False, (90, None), (87, None))


@test("a saga rewritten keeps the count of those on the road")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        s = saga.Saga(rows=[], tales=True)
        s.st["seed"] = "f"
        s.add("office:1", "office", 257 * Y + 5, [], "somebody became mayor", 18)
        s.tell(257 * 4, pop=106, away=22)
        (d / "saga.jsonl").write_text("".join(json.dumps(r) + "\n" for r in s.rows), encoding="utf-8")
        (d / "journal.jsonl").write_text(json.dumps({"kind": "mission", "event": "out", "site": "Farhall", "goal": "raid", "date": {
            "year": 257, "month": "Granite", "month_index": 0, "day": 3}}) + "\n", encoding="utf-8")
        text = next(r for r in tool.rewrite(d).rows if r["kind"] == "story")["text"]
        assert "106" in text and "22 of them are out" in text and "at home" not in text, text
        old = next(r for r in tool.rewrite(d, tales=False).rows if r["kind"] == "story")["text"]
        assert "84" in old and "106" not in old, old


def raid(y, site, n=0):
    return {"id": f"raid:{y}:{site}{n}", **saga.when(y * Y + 9000 + n), "t": y * Y + 9000 + n, "y": y, "season": "spring", "kind": "raid",
            "score": 14, "thread": f"site:{site}", "people": [], "what": "x", "came": [], "site": site, "goal": "raid"}


@test("a place with a squad still on its way there isn't said to be left alone")
def _():
    text = T.year_tale([raid(256, "Farhall"), raid(257, "Oldwall")], 257, "f")
    assert "left alone" not in text and "The book has no march on Farhall this year" in text, text


@test("every year has a name, and no two the same: years of births, of levels, of the same siege")
def _():
    rows = []
    for i, kind in enumerate(["birth", "birth", "level", "migrants", "migrants", "siege", "siege", "siege"]):
        y = 250 + i
        rows.append({"id": f"r{i}", **saga.when(y * Y + 9), "t": y * Y + 9, "y": y, "season": "spring", "kind": kind, "score": 20,
                     "thread": "x", "people": [], "what": "Something was", "came": []})
        rows.append({"id": f"story:{y}", "t": y * Y + 99, "y": y, "kind": "story", "span": "year", "people": [],
                     "chapter": T.year_name(rows, y)})
    names = [r["chapter"] for r in rows if r["kind"] == "story"]
    assert all(names) and len(set(names)) == len(names), names


@test("a saga of a hundred years: a season is told in a breath")
def _():
    rows = []
    for i in range(6000):
        t = 250 * Y + i * Y // 60
        ps = [{"part": "killer", "unit": i % 97, "name": "Urist Ab", "call": "Urist", "side": "ours", "role": "axe lord"},
              {"part": "dead", "unit": 1000 + i, "name": "wolf", "call": "a wolf", "role": "wolf"}]
        turned = i % 3 == 0
        rows.append({"id": f"x{i}", **saga.when(t), "t": t, "kind": "turned" if turned else "death" if i % 10 == 1 else "slaying", "score": 10,
                     "thread": f"x{i}", "what": "x", "came": [], "into": "werefox",
                     "people": [{"part": "dwarf", "unit": i % 7, "name": "Led Ab", "call": "Led"}] if turned else ps})
    s = saga.Saga(rows=rows, tales=True)
    s.st["seed"] = "f"
    a = time.process_time()
    s.tell(349 * 4 + 3, pop=9, again=True)
    assert time.process_time() - a < 2.5              # (0.3 s here; 3 s before)
    few = rows[:600]
    assert T.without_moons(few) == [r for r in few if r["kind"] != "turned" or T.told_turning(few, r)]


# --- the camera ------------------------------------------------------------------------------

def queue(env, cat):
    return [e.label for e in env.CAM.queue.values() if e.cat == cat]


@test("a mood's work out of sight, or pushed out of the queue, is still told; ended, it isn't any more")
def _():
    lua, env, W, T_ = C.fresh()
    C.people(lua, W, 3)
    env.ensure()
    env.step()
    W.units[101].mood = 1
    C.job(lua, W, 101, 4)
    look = lua.eval("""function(env, T, seen) env.CAM.taste.polled = 0
        T.stories(env.CAM, {add_event = env.add_event, short_name = function(u) return u.name end,
                            pos_of = function(u) return seen and u.pos or nil end}) end""")
    look(env, T_, False)
    assert not queue(env, "mood_work")
    look(env, T_, True)
    assert len(queue(env, "mood_work")) == 1
    lua.execute("(...).CAM.queue = {}", env)
    look(env, T_, True)
    assert len(queue(env, "mood_work")) == 1
    T_.shown(env.CAM, lua.table_from({"kind": "event", "cat": "mood_work", "unit": 101, "label": "x"}))
    lua.execute("(...).CAM.queue = {}", env)
    look(env, T_, True)
    assert not queue(env, "mood_work")
    env.CAM.taste.moods[101] = None
    look(env, T_, True)
    W.units[101].mood = -1
    look(env, T_, True)
    assert not queue(env, "mood_work")


@test("switched off while it runs: its own news leave the queue and no time is counted on")
def _():
    lua, env, W, T_ = C.fresh()
    C.people(lua, W, 3)
    env.ensure()
    env.step()
    for cat in ("mood_work", "squad", "thief", "artifact"):
        env.add_event(lua.table_from({"x": 1, "y": 1, "z": 1, "prio": 60, "kind": "event", "key": cat, "cat": cat, "label": cat}))
    env.set_brain(lua.table_from({"taste": False}))
    assert [e.cat for e in env.CAM.queue.values()] == ["artifact"]
    W.T += 5000
    env.set_brain(lua.table_from({"taste": True}))
    assert T_.tour_share(env.CAM) == 0


@test("a squad half gone hasn't come home until one of those who left is back")
def _():
    lua, env, W, T_ = C.fresh()
    C.people(lua, W, 4)
    for i in range(4):
        W.figs[i] = lua.table_from({"unit_id": 100 + i, "died_year": -1})
    pos = W.vecof(lua.table_from([lua.table_from({"occupant": i}) for i in range(4)]))
    W.squads[9] = lua.table_from({"assigned_army_controller_id": -1, "positions": pos, "alias": "The Axes"})
    W.entity = lua.table_from({"squads": W.vecof(lua.table_from([9]))})
    lua.execute("local env = ...; env.dfhack.units.isActive = function(u) return not u.gone end", env)
    env.ensure()
    env.step()

    def look(*gone):
        W.T += 61
        for i in range(4):
            W.units[100 + i].gone = i in gone
        lua.execute("(...).CAM.queue = {}", env)
        T_.stories(env.CAM, lua.table_from({"add_event": env.add_event, "pos_of": lua.eval("function(u) return u.pos end"),
                                           "short_name": lua.eval("function(u) return u.name end")}))
        assert not list(dict(env.CAM.taste.errors).items()), dict(env.CAM.taste.errors)
        return queue(env, "squad")
    look()
    W.squads[9].assigned_army_controller_id = 4
    assert look() == ["The Axes marches out"]
    assert not look(0, 1, 2)
    assert not look(0, 1, 2), "nobody came back yet"
    assert not look(0, 1, 2, 3)
    assert look(1, 2, 3) == ["The Axes comes home"]
    assert not look(2, 3)


@test("a small fort with one hall and nobody at work: the tour isn't all there is to see")
def _():
    lua, env, W, T_ = C.fresh()
    C.people(lua, W, 7)
    W.set_buildings(lua.table_from([lua.table_from({"id": 1, "bt": 1, "x1": 5, "x2": 9, "y1": 5, "y2": 9, "z": 5, "type": 5, "name": "Hall"})]))
    env.ensure()
    spent = {}
    for _ in range(2000):
        W.T += 5
        env.step()
        assert not env.CAM.error, env.CAM.error
        k = env.CAM.cur and env.CAM.cur.kind
        spent[k] = spent.get(k, 0) + 1
    assert spent["tour"] / sum(spent.values()) < 0.4 and spent["life"] > 0, spent


@test("one level of a named work isn't the whole of it; the last one is, and is told once")
def _():
    lua, env, W, T_ = C.fresh(works={"12": "The Shield Hall", "13": "The Shield Hall"})
    C.people(lua, W, 1)
    area = lua.table_from({"x1": 1, "x2": 9, "y1": 1, "y2": 9, "z": 4})
    ps = [lua.table_from({"id": i, "kind": "landmark", "phase": "dig", "area": area}) for i in (12, 13)]
    W.projects = lua.table_from(ps)
    env.find_levels()
    ps[0].phase = "done"
    env.find_levels()
    assert queue(env, "level") == ["A level of The Shield Hall is finished"], queue(env, "level")
    ps[1].phase = "done"
    env.find_levels()
    assert queue(env, "level").count("The Shield Hall is finished") == 1, queue(env, "level")


if __name__ == "__main__":
    finish()
