"""(0.110, 1.4) The speed measured by a night queue, and fights held at 100 (tools/measure_speed.py,
brain/game_speed.py, lua/ai-feat-fps.lua).

    python tests/test_110_speed_measure.py
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import make_test, finish  # noqa: E402
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tools"))

import features  # noqa: E402
import game_speed as gs  # noqa: E402
import measure_speed as ms  # noqa: E402
from planner_core import PLANNER_CONFIG  # noqa: E402

features.load()
TMP = Path(tempfile.mkdtemp())
CALM = {"others_on_map": {"threats": []}, "civ_alert": False, "threats": {"were": []}, "world": {}, "hazards": {},
        "tantrums": {}, "military": {}}


def _before():
    gs.reset()
    PLANNER_CONFIG["fps_fights_on"] = True


test = make_test(before=_before)


def row(cap, tps, looks=1.1, **kw):
    return {"cap": cap, "ticks_per_s": tps, "ai_share": 0.1, "days_between_looks": looks, "free_mb": 9000, "spoiled": None, **kw}


@test("the verdict: the fastest cap with looks enough, memory left and a gain past the noise")
def _():
    v = ms.verdict([row(100, 98.0), row(200, 180.0), row(300, 240.0, 1.6), row(500, 243.0, 1.7), row(100, 95.0, again=True)])
    assert v["cap"] == 300 and v["why"].startswith("500:") and v["noise"] == 0.031, v
    assert ms.verdict([row(100, 98.0), row(200, 180.0, 3.1), row(300, 240.0)])["cap"] == 100, "no step over an unsafe one"
    assert ms.verdict([row(100, 98.0), row(200, 180.0, free_mb=700)])["cap"] == 100
    assert ms.verdict([row(100, 98.0), row(200, 180.0, spoiled="a danger")])["cap"] == 100
    assert ms.verdict([{"cap": 100, "error": "x"}])["cap"] is None
    assert ms.verdict([row(100, 98.0, None)])["cap"] is None


class Fake:
    def __init__(self, rows):
        self.rows, self.asked = list(rows), []

    def row(self, cap, seconds, again=False):
        self.asked.append(cap)
        r = {**self.rows.pop(0), "cap": cap, "game_mb": 1.0, **({"again": True} if again else {})}
        return r

    def act(self, a):
        return {"ok": True}

    check = pause = lambda self: None
    bridge = property(lambda self: self)


@test("a job: a spoiled row is measured once more, the spoiled one kept; the file is whole after each row")
def _():
    p = TMP / "a" / "r.json"
    m = Fake([row(0, 98.0), row(0, 100.0, spoiled="a danger: x"), row(0, 190.0), row(0, 97.0)])
    doc = ms.measure(m, [100, 200], 60.0, {"label": "alone"}, p, 1)
    assert m.asked == [100, 200, 200, 100] and doc["done"] and doc["verdict"]["cap"] == 200, doc
    assert [r["ticks_per_s"] for r in doc["spoiled_rows"]] == [100.0]
    assert json.loads(p.read_text())["verdict"]["cap"] == 200
    assert "190.0 t/s" in ms.compare([doc, doc]) and ms.main(["--compare", str(p), str(p)]) == 0
    assert ms.main(["--compare", str(TMP / "none.json")]) == 2


@test("a job waits for the game and the copy, and gives up with the reason")
def _():
    from dfhack import DFHackError
    clock, n = [0.0], [0]

    def bridge():
        n[0] += 1
        if n[0] < 3:
            raise DFHackError("not running")
        return NS(handshake=lambda: {"bridge_version": "x"}, status=lambda: {"in_fort": n[0] >= 5})
    go = dict(clock=lambda: clock[0], sleep=lambda s: clock.__setitem__(0, clock[0] + s))
    b, info, st = ms.ready(bridge, 60, **go)
    assert b and st["in_fort"] and clock[0] == 20.0
    n[0] = 3
    b, why, st = ms.ready(lambda: NS(handshake=dict, status=lambda: {"in_fort": False}), 12, **go)
    assert b is None and "copy" in why
    assert ms.pc_facts(run=lambda *a, **k: NS(stdout="4|2097152\n")) == {"games": 4, "free_mb": 2048}
    assert ms.pc_facts(run=lambda *a, **k: NS(stdout="")) == {}


@test("a squad out to kill holds the fort at 100, a dead target does not; switched off: as before")
def _():
    sq = {"id": 1, "kill_ids": [5, 6], "kill_dead": [5]}
    s = {**CALM, "military": {"squads": [sq]}}
    assert gs.danger(s) == "a squad is out to kill"
    PLANNER_CONFIG["fps_fights_on"] = False
    assert gs.danger(s) == ""
    PLANNER_CONFIG["fps_fights_on"] = True
    assert gs.danger({**CALM, "military": {"squads": [{**sq, "kill_dead": [5, 6]}]}}) == ""
    assert gs.danger({**CALM, "fights": {"now": [{"id": 1}]}}) == "a fight"
    assert gs.danger(CALM) == ""


@test("the first days of something urgent run at 100; what stays for long does not")
def _():
    gs.LAST.update(at=10.0, why="", ours=True, cap=300.0, calm_at=0.0, calm_tick=0, calm_n=5, tick=99999)
    assert gs.wanted(300, 11.0)[0] == 300
    gs.note_urgent(NS(every=300, now=["hurt"], rose=[]))
    assert gs.wanted(300, 11.0) == (100, "urgent: hurt")
    gs.note_urgent(NS(every=600, now=["hurt"], rose=[]))
    assert gs.wanted(300, 11.0)[0] == 300
    gs.note_urgent(NS(every=0, now=[], rose=["foes"]))
    assert gs.wanted(300, 11.0)[0] == 100
    gs.note_urgent(None)
    assert gs.wanted(300, 11.0)[0] == 300


@test("(lupa) the watcher: a kill order lowers the cap, one with dead targets only does not; silence counts sooner at 300")
def _():
    import test_106_fps as old
    G, act, lua = old.lua_game()
    setup = """
      G.orders = {} G.target = {id = 5}
      G.alerts = nil
      local df = G.df
      df.squad_order_kill_listst = {is_instance = function(_, o) return o.kill end}
      df.unit = {find = function(id) return id == 5 and G.target or nil end}
      df.squad = {find = function(id) return {orders = G.orders} end}
      df.historical_entity = {find = function() return {squads = {1}} end}
      rawset(df.global, 'plotinfo', {civ_id = 1, group_id = 9, alerts = {civ_alert_idx = 0}})
    """
    lua("""
      local i = 1
      while true do
        local n, v = debug.getupvalue(G.F.actions.game_speed, i)
        if not n then break end
        if n == '_ENV' then G.df = v.df end
        i = i + 1
      end
    """)
    lua(setup)
    assert act(cap=300, low=100, fights=True)["ok"]
    lua("G.orders[1] = {kill = true, units = {5}}")
    G.beat()
    assert G.E.fps == 100 and G.F.sections.game_speed().lowered.why == "a squad is out to kill"
    lua("G.is[5] = {isDead = true}")
    assert act(cap=300, low=100, fights=True)["ok"]
    G.beat()
    assert G.E.fps == 300
    lua("G.now = 1025")                      # 25 s silent: 75 s' worth of game at 300
    G.beat()
    assert G.E.fps == 100
    lua("G.is[5] = {} G.now = 1000")
    assert act(cap=300, low=100)["ok"], "not asked for: the old watcher"
    lua("G.now = 1025")
    G.beat()
    assert G.E.fps == 300


if __name__ == "__main__":
    finish()
