"""(0.117, 4.1 to 4.3) A messenger who went is booked as sent; what a noble forbids again and again isn't sold; no animal
part offered to elves; a people's no is that people's.

    python tests/test_117_world_trade.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

from planner import PLANNER_CONFIG as CFG, Memory  # noqa: E402
from planner_core import TICKS_PER_DAY as DAY, abs_tick  # noqa: E402
import planner_ban_memory as BM  # noqa: E402
import planner_bans as B  # noqa: E402
import planner_peoples as P  # noqa: E402
import planner_trade_terms as T  # noqa: E402
import test_111_world_peoples as W  # noqa: E402


# --- the messenger ------------------------------------------------------------------------

@test("Done assigning leads back to the map when the mission is alone on DF's list (22 of 22 in the seventh game): sent")
def _():
    need_lua()
    import test_r47_mission_send as R
    R.FAKE = R.FAKE.replace("s.view_mode = MODES.MISSIONS_LIST", "s.view_mode = MODES[G.after or 'MISSIONS_LIST']")
    env, G = R.world("G.after = 'NORMAL'")
    _r, last = R.send(env, G)
    assert last.result == "sent" and last.reason is None and last.left_ids is None, dict(last)
    env, G = R.world("G.after = 'NEWS'")
    _r, last = R.send(env, G)
    assert last.result == "stopped" and "NEWS" in last.why, dict(last)
    env, G = R.world("G.after = 'NORMAL'; G.no_order = true")
    _r, last = R.send(env, G, goal="raid", site_id=73, squad_ids=[3])
    assert last.result == "stopped" and "raid order" in last.why, "a raid without its order is still none"


# --- the peoples ----------------------------------------------------------------------------

def said_no(s, m, sid, why, days_ago=30):
    s["missions"].setdefault("send", {})["last_by_goal"] = {"open_trade": {
        "goal": "open_trade", "site_id": sid, "result": "stopped", "step": "topic", "reason": "unavailable", "why": why,
        "tick": abs_tick(s) - days_ago * DAY}}
    P.note_errands(s, m, CFG)


def met(s, civ):
    for r in s["missions"]["raid_sites"]["rows"]:
        if r.get("civ_id") == civ:
            r["relation"] = "Peace"


@test("'already trading' at one town of a people is said of them all: not asked at the next town; they are asked for more trade")
def _():
    s, m = W.fort(), W.mem()
    met(s, W.COTTON)
    m.missions_seen["raids"]["traders"] = {}
    first = P.errand(s, m, CFG, P.towns(s), lambda g: set(), False, {})
    assert first["goal"] == "open_trade", first
    civ = first["site"]["owner_civ"]
    said_no(s, m, first["site"]["id"], "OpenTrade is ALREADY_TRADING for this site, not OKAY")
    x = P.errand(s, m, CFG, P.towns(s), lambda g: {first["site"]["id"]} if g == "open_trade" else set(), False, {})
    assert not (x and x["goal"] == "open_trade" and x["site"]["owner_civ"] == civ), x
    only = [x for x in P.towns(s) if x["owner_civ"] == civ]
    x = P.errand(s, m, CFG, only, lambda g: set(), False, {})
    assert x["goal"] == "improve_trade" and x["site"]["owner_civ"] == civ, x


@test("a fort that doesn't trade (the hermits, Trade -100) asks nobody to; an offer of peace still goes")
def _():
    s, m = W.fort(), W.mem()
    met(s, W.COTTON)
    rows = P.towns(s)
    old, T._shut = T._shut, lambda *_a: True
    try:
        assert P.errand(s, m, CFG, rows, lambda g: set(), True, {}) is None
        foe = [dict(rows[0], relation="TotalWar")]
        assert P.errand(s, m, CFG, foe, lambda g: set(), True, {})["goal"] == "request_peace"
    finally:
        T._shut = old


# --- the nobles' wishes ------------------------------------------------------------------------

def wish(s, kind, item):
    s["mandates"] = [{"kind": kind, "item": item, "by": "Lokum", "days_left": 40, "remaining": 1}]


@test("F, 254: figurines forbidden before are not offered though no ban is in force; forgotten after a year; the switch off: as before")
def _():
    m, s = Memory(), W.fort()
    wish(s, "Export", "FIGURINE")
    BM.note(s, m, CFG)
    s = W.fort(100)
    s["mandates"] = []
    BM.note(s, m, CFG)
    assert BM.terms(CFG, m) == {"ban_kinds": ["FIGURINE"]} and T.terms_for(s, CFG, m)["ban_kinds"] == ["FIGURINE"]
    assert BM.terms(dict(CFG, mandates_ban_memory_on=False), m) == {}
    s = W.fort(337)
    s["mandates"] = []
    BM.note(s, m, CFG)
    assert BM.terms(CFG, m) == {}


@test("the terms are sent again when the kinds change; in force, nothing of the kind is made to be sold")
def _():
    m = Memory()
    s = W.fort()
    now = T.terms_for(s, CFG, m)
    assert T._same(now, T.terms_for(s, CFG, m))
    wish(s, "Make", "GOBLET")
    BM.note(s, m, CFG)
    want = T.terms_for(s, CFG, m)
    assert not T._same(now, want) and T._same(want, want) and not T._same(want, now)
    assert B.banned_items({"trade": {"terms": {"ban_kinds": ["GOBLET"]}}}) == {"GOBLET"} and B.banned_items({"trade": {"terms": False}}) == set()


@test("ai-bans: a kind of the terms is kept home, any material, beside the bans in force; without terms: as before")
def _():
    need_lua()
    import test_peace_bans as PB
    lua = PB.LUA
    env = lua.execute(PB.BANS_FAKE, PB.BANS_SRC)
    item = lua.eval("function(t, mat) return {getType = function() return t end, getSubtype = function() return -1 end, "
                    "getMaterial = function() return mat end, getMaterialIndex = function() return 9 end} end")
    kind = next(k for k in ("FIGURINE", "GOBLET", "AMULET") if env.df.item_type[k] is not None)
    t = env.df.item_type[kind]
    assert not env.checker()[0](item(t, 3))
    lua.eval("function(e, k) e.reqscript = function(n) if n == 'ai-feat-trade' then return {TERMS = {ban_kinds = {k, 'NO_SUCH'}}} end error(n) end end")(env, kind)
    assert env.checker()[0](item(t, 3)) and len(env.kept_kinds()) == 1 and len(env.read()) == 1


@test("elves are offered no stone craft with an animal's part on it; others are; the kinds of the terms are kept clean")
def _():
    need_lua()
    import test_111_storeroom_room as S
    _m, fe, lua = S.depot("{any_craft = true}")
    it = lua.eval("{mat = 0, getType = function() return 1 end, getMaterial = function() return 0 end, hasImprovements = function() return true end, "
                  "improvements = {{mat_type = 19, mat_index = 1}}}")
    elf, human = lua.eval("{wood = true, animal = true}"), lua.eval("{wood = false, animal = false}")
    assert fe.may_give(it, True, human, True) is True and fe.may_give(it, True, elf, True) is False
    r = fe.FEATURE.actions.trade_terms(lua.eval("{ban_kinds = {'FIGURINE', 5}}"))
    assert [r.terms.ban_kinds[1], r.terms.ban_kinds[2]] == ["FIGURINE", None]


if __name__ == "__main__":
    finish()
