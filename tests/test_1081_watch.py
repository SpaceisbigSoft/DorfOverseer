"""0.108.1, 'watch and explore' looked at again: the six-fort page at a glance (and on a phone), the saga
without repeats, the speed cap held to what the AI can follow, the camera's looks and secrets.

    python tests/test_1081_watch.py
"""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import finish, need_lua, test  # noqa: E402
sys.path.insert(0, str(ROOT / "brain"))
import dashboard_data as D  # noqa: E402
import game_speed as gs  # noqa: E402
import saga  # noqa: E402
import saga_words as SW  # noqa: E402
import thinking as T  # noqa: E402
import watch_page as W  # noqa: E402

FIX = ROOT / "tests" / "fixtures" / "f106" / "sixpage"
END = max(json.loads(x)["time"] for x in (FIX / "journal.jsonl").read_text(encoding="utf-8").splitlines())
NOW = D._time(END) + 10
DAY = 1200


def fort(tmp, name="DF-AI-C", calm=True) -> Path:
    p = Path(tmp) / name
    shutil.copytree(FIX, p / "logs" / "forts" / "region4-1430")
    if calm:
        (p / "logs" / "calm.json").write_text(json.dumps({"status_at": NOW - 5, "cycle_at": NOW - 5, "in_fort": True, "why": []}))
    return p


# --- the page ----------------------------------------------------------------------------------

@test("at a glance, before 'More': state, date, danger, people, happiness, drink, food, soldiers, the dead with a cause, doing, trouble")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        page = W.Watch([fort(tmp)]).page(NOW)
    top = page[page.index("<article"):page.index("<details")]
    for w in ("Running", "255", "No danger", "People", "Happiness", "Drink", "Food", "Soldiers", "The dead", "died of thirst",
              "Doing now", "Last trouble", "ago"):
        assert w in top, w
    assert '<nav class="strip"' in page and 'name="viewport"' in page
    assert "http://" not in page and "https://" not in page and "src=" not in page
    assert "thinking.json" not in page and "FPS" not in top


@test("a fort that stopped is said first, in words; one never started is not; a stopped one is no 'Doing now'")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        p = fort(tmp, calm=False)
        (p / "logs" / "calm.json").write_text(json.dumps({"cycle_at": NOW - 5}))
        w = W.Watch([p, Path(tmp) / "DF-AI-D"])
        page = w.page(NOW + 7200)
    gone = page[page.index('<ul class="gone">'):page.index("</ul>")]
    assert "C</a> has stopped" in gone and ">D<" not in gone, gone
    assert "Last thing it did" in page and "Doing now" not in page
    assert "2 h ago" in page or "120 min ago" in page


@test("demons born at the bottom of the world (night of 23 Dec: 98 at a fort of 16) are no news, no story and no trouble")
def _():
    ev = {"kind": "arrival", "great": True, "hostile": True, "name": "Slush Banshee", "kinds": ["Demon"], "year": 250, "tick": 5000}
    assert D.story_of(ev) is None
    assert D.story_of({**ev, "kinds": ["ForgottenBeast"], "name": 'Gopet "The Spurting", Forgotten Beast'})["kind"] == "beast"


@test("a PC that went down leaves zeros: the lines before and after them are read, speed and story alike")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        p = fort(tmp)
        f = p / "logs" / "forts" / "region4-1430"
        before = D.FortReader("C", p).read(NOW)
        with (f / "perf.jsonl").open("ab") as h:
            h.write(b"\0" * 3000)
        last = {"time": END, "kind": "event", "event": {"kind": "death", "own_civ": True, "name": 'Ast Bom "Axe", Miner',
                                                       "cause": "DROWN", "year": 255, "tick": 29000}}
        with (f / "journal.jsonl").open("ab") as h:
            h.write(b'{"time": "2026-12-05T21:0' + b"\0" * 500 + json.dumps(last).encode() + b"\n")
        after = D.FortReader("C", p).read(NOW)
        assert after["speed"] == before["speed"] and before["speed"]["fps"], after["speed"]
        assert after["died"] == before["died"] + 1 and "drowned" in after["deaths"][0]["text"]
        assert after["trouble"]["text"] == after["deaths"][0]["text"]
        rows = list(saga.new_lines(f / "journal.jsonl", {}))
        assert rows[-1]["event"]["cause"] == "DROWN", rows[-1]


@test("a great beast come days ago and not known dead is 'Watchful', not 'nothing threatens'; killed or long gone: no danger")
def _():
    r = D.FortReader("A", Path("nowhere"))
    beast = {"kind": "beast", "text": "the forgotten beast Glandfishes has come", "points": 40, "tick": 100 * DAY}
    r.events = [beast]
    assert r._beast_about(102 * DAY) == "the forgotten beast Glandfishes"
    assert r._beast_about(140 * DAY) is None and r._beast_about(None) is None
    r.events = [beast, {"kind": "slain", "name": "the forgotten beast Glandfishes", "text": "x", "tick": 101 * DAY, "points": 45}]
    assert r._beast_about(102 * DAY) is None


@test("plain words: no squad, zone or level numbers, no dials, no codes")
def _():
    for a, b in (("send squad 182, squad 204, squad 198 and 1 more to raid Amusedtalk", "send the squads to raid Amusedtalk"),
                 ("give squad 12 its barracks", "give a squad its barracks"),
                 ("no free floor in zone 274", "no free floor"),
                 ("well level #77 is fully built", "well level is fully built"),
                 ("57% long for a fight; leaned by Militarism +150", "57% long for a fight; the fort leans to militarism"),
                 ("put 1 more dwarves on PLANT", "put 1 more dwarf on planting"),
                 ("no threat for 53 cycles and 3+ days", "no threat for 3 days"),
                 ("0 civilians very unhappy or worse, 29 civilians badly wanting friends", "29 civilians badly wanting friends")):
        assert T.plain(a) == b, T.plain(a)
    t = D.story_of({"kind": "report", "topic": "mood", "type": "x", "text": "Kivish Ustuth, Miner withdraws from society...", "year": 254, "tick": 1})
    assert t["text"] == "Kivish Ustuth the miner withdraws from society", t["text"]


@test("the home network only when asked for, and only by a home address: another site's name or an outside address gets nothing")
def _():
    assert W.near("192.168.1.20") and W.near("10.0.0.3") and W.near("127.0.0.1")
    assert not W.near("8.8.8.8") and not W.near("evil.example") and not W.near("")
    for lan, host, good in ((False, "192.168.1.20", False), (True, "192.168.1.20", True), (True, "evil.example", False)):
        srv = W.serve({"html": "<p>page</p>"}, 0, lan)
        try:
            q = urllib.request.Request(f"http://127.0.0.1:{srv.server_address[1]}/", headers={"Host": host})
            try:
                ok = urllib.request.build_opener(urllib.request.ProxyHandler({})).open(q, timeout=5).status == 200
            except urllib.error.HTTPError as e:
                ok = e.code != 404
            assert ok is good, (lan, host, ok)
            assert srv.server_address[0] == ("0.0.0.0" if lan else "127.0.0.1")
        finally:
            srv.shutdown()
            srv.server_close()


# --- the saga ----------------------------------------------------------------------------------

def _story(y, season, pop, **kw):
    return {"id": f"story:{y}:{season}", "kind": "story", "y": y, "season": season, "t": 0, "pop": pop, "people": [], **kw}


@test("the saga: the count is told when it changed, with by how much; the 'quiet' line only when there is nothing else")
def _():
    def row(kind, what, season="summer"):
        return {"id": what, "kind": kind, "y": 253, "season": season, "t": 253 * 403200 + 110000, "date": "8 Hematite 253",
                "what": what, "people": [], "score": 20, "thread": ""}
    rows = [_story(253, "spring", 43), row("office", "Nomal became captain of the guard")]
    same = SW.season_story(rows, 253, "summer", "x", 43)
    assert same == "Nomal became captain of the guard.", same
    fewer = SW.season_story(rows, 253, "summer", "x", 32)
    assert "32" in fewer and "eleven fewer than the season before" in fewer, fewer
    quiet = SW.season_story([row("caravan", "a human caravan came")], 253, "summer", "x", None)
    assert any(q in quiet for q in SW.QUIET), quiet


@test("the saga: a year of artifacts names each maker with the work, and says nothing twice; no quiet line twice in two years")
def _():
    s = saga.Saga(rows=[])
    for i, (m, w) in enumerate((("Sibrek Kol, Broker", "Lamkod, a hematite amulet"), ("Inod Ast, Gem Setter", "Umom, a jasper"))):
        s.take({"kind": "event", "event": {"kind": "report", "topic": "artifact_made", "type": "x", "year": 252,
                                           "tick": 30000 + i * 110000, "text": f"{m} has created {w}!"}})
    text = SW.year_story(s.rows, 252, "x", 60)
    assert text.count("Lamkod") == 1 and text.count("Umom") == 1 and "who made" in text, text
    assert len(set(SW.QUIET)) == len(SW.QUIET) >= 8


# --- the speed cap ------------------------------------------------------------------------------

CFG = {"fps_on": True, "fps_calm_s": 60}


def think(cap, days, n, t, ours=True, now=None):
    for _ in range(n):
        t += int(days * DAY)
        gs.note_report({"date": {"year": 250, "tick": t}, "dwarves": {"total": 40}, "civ_alert": False,
                        "others_on_map": {"threats": [], "threats_that_can_reach_dwarves": 0},
                        "threats": {"were": {"list": [], "moon_phase": 3}}, "world": {},
                        "game_speed": {"cap": float(cap), "ours": ours, "owner": False}}, None, CFG, t / 100.0)
    return t


@test("the AI can't keep up at a cap of 1000 (4 game days a thought): the cap comes down to what it follows, then up in steps")
def _():
    class Bridge:
        acts: list = []

        def act(self, a):
            self.acts.append(a)
            return {"ok": True, "cap": a["cap"], "ours": True, "owner": False}
    gs.reset()
    t = think(1000, 4.0, 5, 0)
    assert gs.LAST["pace_cap"] is None                                # one report is no gap yet: five are needed
    t = think(1000, 4.0, 1, t)
    assert gs.LAST["pace_cap"] == 370, gs.LAST["pace_cap"]
    b, said = Bridge(), []
    g = gs.Governor(say=said.append, cap=1000)
    g.step(b, {"in_fort": True}, t / 100.0)
    assert b.acts[-1]["cap"] == 370 and "keep up" in said[-1], (b.acts, said)
    t = think(370, 1.2, 6, t)
    assert gs.LAST["pace_cap"] == 462, gs.LAST["pace_cap"]
    gs.reset()


@test("the pace: a cap the AI follows, DF's own cap, a jump over an older save or a standing game lower nothing")
def _():
    for cap, days, ours in ((300, 1.6, True), (100, 9.0, False)):
        gs.reset()
        think(cap, days, 12, 0, ours)
        assert gs.LAST["pace_cap"] is None, (cap, days)
    gs.reset()
    t = think(300, 4.0, 3, 0)
    think(300, 0, 5, t)
    assert gs.LAST["pace_cap"] is None and len(gs.LAST["gaps"]) == 2
    think(300, 1.0, 2, 0)                                              # the older save: measured afresh
    assert len(gs.LAST["gaps"]) == 1, gs.LAST["gaps"]
    gs.reset()


# --- the camera -----------------------------------------------------------------------------------

@test("Lua, the camera: one look a second whatever the speed; an ambush or a beast nobody has seen is not shown")
def _():
    need_lua()
    from test_camera import fresh
    lua, env, w = fresh()
    env.ensure()
    lua.execute("""local env, W = ...
        env.dfhack.timeout = function(n, unit, f) W.beat = f; return 1 end
        env.dfhack.timeout_active = function() return false end
        W.looks = 0
        local step = env.step
        env.step = function() W.looks = W.looks + 1; return step() end""", env, w)
    env.ensure()
    for _i in range(10):
        w.beat()
    assert w.looks == 1, w.looks
    w["T"] += 1
    w.beat()
    assert w.looks == 2, w.looks
    lua.execute("""local env, W = ...
        env.dfhack.units.isHidden = function(u) return u.hid == true end
        local a, b = W.unit(501, 5, 5, 5, {}), W.unit(502, 5, 5, 5, {})
        a.invader, a.hid, b.invader = true, true, true
        W.units[501], W.units[502] = a, b
        env.CAM.queue = {}
        W.handlers.active['ai-camera'](501); W.n1 = #env.CAM.queue
        W.handlers.active['ai-camera'](502); W.n2 = #env.CAM.queue""", env, w)
    assert w.n1 == 0 and w.n2 == 1, (w.n1, w.n2)


if __name__ == "__main__":
    finish()
