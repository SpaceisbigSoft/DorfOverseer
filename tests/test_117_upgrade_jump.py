"""(0.117 upgrade) The jump from 0.109.3 over seven releases: what the old version had given up is tried once more, the old
memory comes back whole from the new one, and the way back lets go what 0.111 to 0.116 hold in a fort.

    python tests/test_117_upgrade_jump.py
"""

from __future__ import annotations

import ast
import gzip
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ["DFAI_LOG_DIR"] = tempfile.mkdtemp(prefix="dfai-test-")
os.environ["DFAI_STRATEGIST_SHADOW"] = "0"
sys.path[:0] = [str(ROOT / "brain"), str(ROOT / "tools"), str(ROOT / "tests")]
from harness import finish, need_lua, test  # noqa: E402

import features  # noqa: E402
import memstore  # noqa: E402
import planner_ease as E  # noqa: E402
import upgrade_replay as R  # noqa: E402
from planner_core import PLANNER_CONFIG  # noqa: E402

FIX = ROOT / "tests" / "fixtures" / "f114_upgrade"
DAY, YEAR = 1200, 403200
features.load()


def read(name):
    return json.loads(gzip.decompress((FIX / name).read_bytes()).decode("utf-8"))


def fort(f):
    """Its real memory of 24 Dec, and the day after it."""
    d = read(f"{f}-memory.json.gz")
    m, bank, _ = memstore._from_texts(d["kinds"])
    now = (R.last_day(d) + 1) * DAY
    return m, bank, d, {"date": {"year": now // YEAR, "tick": now % YEAR}, "bridge_version": "0.117.0", "dwarves": {"total": 99}}, now


def rests(m, now):
    return {k: r["u"] - now for k, r in m.repeat_book["attempts"].items() if isinstance(r.get("u"), int) and r["u"] > now}


@test("the real forts: what 0.109 gave up for up to a year is due within days, one a day, and once only")
def _():
    for f in "abcf":
        m, _, _, s, now = fort(f)
        was = rests(m, now)
        assert max(was.values()) > 100 * DAY, (f, was)
        tries = {k: (m.repeat_book["attempts"][k].get("n"), m.repeat_book["attempts"][k].get("s")) for k in was}
        said = E.ask_again(s, m, PLANNER_CONFIG)
        assert len(said) == 1 and said[0].startswith(str(len(was))), said
        left = sorted(m.repeat_book["attempts"][k]["u"] - now for k in was)
        assert left[0] == 0 and left[-1] <= (len(was) - 1) * DAY and len(set(left)) == len(left), (f, left)
        assert all(m.repeat_book["attempts"][k]["u"] - now <= was[k] for k in was), "none waits longer than before"
        assert tries == {k: (m.repeat_book["attempts"][k].get("n"), m.repeat_book["attempts"][k].get("s")) for k in was}
        k = next(iter(was))
        m.repeat_book["attempts"][k]["u"] = now + 300 * DAY                  # refused by the new one too
        assert not E.ask_again(s, m, PLANNER_CONFIG) and rests(m, now)[k] == 300 * DAY
        assert not E.ask_again({**s, "bridge_version": "0.117.1"}, m, PLANNER_CONFIG), "a mend of the same release asks nothing"


@test("switched off, or with a report that names no version, every rest stays as it was")
def _():
    m, _, _, s, now = fort("b")
    was = rests(m, now)
    assert not E.ask_again(s, m, {**PLANNER_CONFIG, "upgrade_ask_again_on": False})
    assert not E.ask_again({**s, "bridge_version": None}, m, PLANNER_CONFIG)
    assert rests(m, now) == was


@test("fort A through the whole cycle: the leash, 27 times refused by 0.109.0, stands on the first day; it is said")
def _():
    out = R.play(read("a-report.json.gz"), read("a-memory.json.gz"), 3)
    days = [r["day"] for r in out["rows"] if r["action"]["type"] == "arrivals_leash"]
    assert days and days[0] == 0, days
    assert [d for d, t in out["said"] if "tried once more" in t] == [0]


@test("no field of the old memory is lost or changed by being read and written")
def _():
    for f in "abcf":
        m, bank, d, _, _ = fort(f)
        out = memstore.texts_of(m, bank, d["fort"])
        for kind, text in d["kinds"].items():
            a, b = json.loads(text)["data"], json.loads(out[kind])["data"]
            assert not [k for k in a if a[k] != b.get(k)], (f, kind, [k for k in a if a[k] != b.get(k)])


@test("a big fort whose timeline is lost in part is eased; a young one and an embark are not")
def _():
    from planner_core import Memory
    s = {"date": {"year": 257, "tick": 0}, "dwarves": {"total": 99}}
    m = Memory()
    m.timeline = {"days": [[1]], "seasons": [], "years": []}
    assert E.old_fort(s, m) and not E.old_fort({**s, "dwarves": {"total": 30}}, m) and not E.old_fort({**s, "dwarves": {"total": 7}}, Memory())
    cfg, _ = E.ease(s, m, PLANNER_CONFIG)
    assert cfg["dig_crew_on"] is False and PLANNER_CONFIG["dig_crew_on"] is True


@test("the replay: Militarism falls in the first cycle as in a game, an empty ledger of Lua's is kept, the memory goes out, more and sooner are told")
def _():
    s = read("a-report.json.gz")
    s["ledger"] = []
    out = R.play(s, read("a-memory.json.gz"), 1)
    trims = [r["why"] for r in out["rows"] if r["action"]["type"] == "squad_trim"]
    assert trims and all("+124" in w for w in trims), trims
    assert set(out["memory"]["kinds"]) == set(memstore.KINDS)
    f = R.Fort(s, None, None)
    f.act({"type": "ledger_set", "values": {"a": 1}})
    assert f.first["ledger"] == {"a": 1}
    row = lambda day, n: {"day": day, "action": {"type": "work_order", "recipe": "beds", "amount": n}}  # noqa: E731
    assert R.heavier([row(0, 20), row(1, 20)], [row(20, 1)])[0][1:] == ({"n": 2, "first": 0, "amount": 20}, {"n": 1, "first": 20, "amount": 1})
    assert R.heavier([row(3, 5)], [row(3, 5)]) == []


@test("release_prep: the way back's heading and target are never turned into the new version")
def _():
    import release_prep as P
    page = "# The night run on 0.110.0 (x, 1 Jan 2027)\nplay 0.110.0\n## Back to 0.109.3\nlet go what 0.110.0 holds\n## Further"
    got = P.night_page(page, "0.110.0", "0.117.0", "2 Jan 2027")
    assert "## Back to 0.109.3\nlet go what 0.117.0 holds" in got
    page = "# The night run on 0.117.0 (x, 1 Jan 2027)\nplay 0.117.0\n## Back to 0.117.0\n$Back = '0.117.0'\n## Further\n0.117.0"
    got = P.night_page(page, "0.117.0", "0.118.0", "2 Jan 2027")
    assert "play 0.118.0\n## Back to 0.117.0\n$Back = '0.117.0'\n## Further\n0.118.0" in got, got


def world_of(name, const):
    for n in ast.parse((ROOT / "tests" / name).read_text(encoding="utf-8")).body:
        if isinstance(n, ast.Assign) and n.targets[0].id == const:
            return ast.literal_eval(n.value)
    raise AssertionError(const)


def lua():
    need_lua()
    from lupa.lua53 import LuaRuntime
    return LuaRuntime(unpack_returned_tuples=True)


def source(name):
    return (ROOT / "lua" / f"{name}.lua").read_text(encoding="utf-8")


BACK = r"""
    local mods = {}
    local e = setmetatable({}, {__index = _G})
    e.dfhack, e.df = {}, {}
    local U = {site_get = function(k, d) return SITE[k] or d end}
    e.reqscript = function(n) if n == 'ai-util' then return U end return MODS[n] end
    assert(load(BACK_SRC, 'back', 't', e))()
    local r = e.way_back(ARGS)
    local out = {}
    for _, s in ipairs(r.steps) do if s.n > 0 then out[#out + 1] = s.what .. '=' .. s.state .. (s.said and '!' or '') end end
    return table.concat(out, '; ')
"""


def back(rt, args="{}"):
    rt.globals().BACK_SRC = source("ai-feat-way_back")
    rt.execute(f"ARGS = {args}")
    return rt.execute(BACK)


@test("way back: soldiers on free days have their work again")
def _():
    rt = lua()
    rt.globals().SRC = source("ai-feat-freetime")
    rt.execute(world_of("test_113_freetime_days.py", "WORLD"))
    rt.execute("MAN(1, 7, {[1] = -90000}) ENV.free_days({most = 1, days = 7}) MODS = {['ai-feat-freetime'] = ENV}")
    assert rt.eval("LABS(1)") == "0010"
    assert back(rt, "{dry_run = true}") == "soldiers on free days=would" and rt.eval("LABS(1)") == "0010"
    assert back(rt) == "soldiers on free days=done" and rt.eval("LABS(1)") == "0111"
    assert back(rt) == ""


@test("way back: the children's chores are as DF had them")
def _():
    rt = lua()
    rt.globals().SRC = source("ai-children")
    rt.execute(world_of("test_115_children_chores.py", "LUA").replace("local store = {}", "SITE = {} local store = SITE"))
    rt.execute("before = does() .. free() kid(7, 0) env.chores({spare = {'HAUL_BODY'}, free = 'very'}) MODS = {['ai-children'] = env}")
    assert rt.eval("does() .. free() ~= before")
    assert back(rt) == "children let off chores=done" and rt.eval("does() .. free() == before")


@test("way back: orders of single soldiers, a part that trains, a barracks lent: each asked of its own file, a dry run of none")
def _():
    rt = lua()
    rt.execute(r"""
      ASKED = {}
      SITE = {['ai-overseer/muster-call'] = {['1'] = {sid = 3}}, ['ai-overseer/muster-march'] = {['2'] = {sid = 3}},
              ['ai-overseer/squad-share'] = {['3'] = 6}, ['ai-overseer/bench-free'] = {['3'] = {['9'] = 3}}}
      local function un(k, w) return function(x) ASKED[#ASKED + 1] = w .. tostring(x); SITE[k] = {} return {ok = true} end end
      MODS = {['ai-muster-call'] = {set = un('ai-overseer/muster-call', 'call ')}, ['ai-muster-march'] = {stop = un('ai-overseer/muster-march', 'march ')},
              ['ai-soldiers'] = {share_over = function(dry) if dry then return {ok = true} end return un('ai-overseer/squad-share', 'share ')(dry) end},
              ['ai-feat-bench_crew'] = {rooms_back = un('ai-overseer/bench-free', 'rooms ')}}
    """)
    assert back(rt, "{dry_run = true}").count("=would") == 3 and rt.eval("#ASKED") == 0
    assert back(rt).count("=done") == 3
    assert rt.eval("table.concat(ASKED, ', ')") == "call false, march true, share false, rooms true"


@test("a lent barracks comes back though its squad is still on Ready; before, only once it was not")
def _():
    rt = lua()
    rt.globals().SRC = source("ai-feat-bench_crew")
    got = rt.execute(r"""
      SITE = {['ai-overseer/bench-free'] = {['3'] = {['9'] = 3}}}
      local e = setmetatable({}, {__index = _G})
      e.dfhack, e.df = {onStateChange = {}}, setmetatable({}, {__index = function() return {} end})
      e.reqscript = function() return {site_get = function(k, d) return SITE[k] or d end, site_put = function(k, v) SITE[k] = v return true end} end
      assert(load(SRC, 'bench', 't', e))()
      local given = {}
      e.GAME.halted = function() return false end
      e.GAME.squad = function() return {} end
      e.GAME.routine = function() return 'Ready' end
      e.GAME.rooms = function() return {{id = 9}} end
      e.GAME.use = function(sq, z, uses) given[#given + 1] = sq .. ':' .. z .. ':' .. uses end
      e.rooms_back()
      local n = #given
      e.rooms_back(true)
      return n .. ' ' .. table.concat(given, ',') .. ' ' .. tostring(next(SITE['ai-overseer/bench-free']))
    """)
    assert got == "0 3:9:3 nil", got


if __name__ == "__main__":
    finish()
