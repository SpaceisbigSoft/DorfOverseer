"""(0.117) Before the ruler's first live night: the cap can't be widened or slipped, permission withdrawn stops a call, no
order that was not on the page or no longer fits, his work rests in danger, and a menu that can be begun.

    python tests/test_117_ruler_ready.py
"""

from __future__ import annotations

import copy
import json
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, test  # noqa: E402
import backends
import dfhack
import planner
import ruler_ask as ask
import ruler_call
import ruler_card
import ruler_catalog as C
import ruler_facts
import ruler_honest
import ruler_hurry
import ruler_lease as lease
import ruler_loop as L
import ruler_offers
import ruler_place
import ruler_purse as purse
import ruler_push
import ruler_ready
import ruler_turn as turn
import tokens
from planner_core import Memory, Proposal, abs_tick
from test_112_ruler_menu import CFG, report
from digest import normalize

LIVE = {**L.CONFIG, "ruler_mode": "live"}
DAY = 1200


def theirs(**cfg):
    return patch.object(dfhack, "read_config", lambda path=None: cfg)


@test("the cap is 150,000 in any 20 hours whatever config.json holds: no cap, a wide one, none written, a short window, NaN")
def _():
    with tempfile.TemporaryDirectory() as tmp, patch.object(tokens, "DAY_FILE", Path(tmp) / "t.json"):
        for cap in ({}, {"pc_token_cap": 0}, {"pc_token_cap": 900_000}):
            with theirs(**cap):
                for odd in ({}, {"ruler_window_h": 5}, {"ruler_window_h": float("nan")}, {"ruler_margin": 0}, {"ruler_margin": float("nan")},
                            {"ruler_panel_cap": 500_000}):
                    got = ask.purse_cfg({**LIVE, **odd})
                    assert got["pc_token_cap"] == 150_000 and got["ruler_window_h"] == 20 and got["ruler_margin"] >= 1, (cap, odd, got)
        with theirs(pc_token_cap=40_000):
            assert ask.purse_cfg(LIVE)["pc_token_cap"] == 40_000


@test("a call after five cheap ones is still let in on three times its estimate, and one that is lost is charged so")
def _():
    cfg = {"pc_token_cap": 150_000, "ruler_day_share": 0.9, "ruler_window_h": 20, "ruler_margin": 3}
    with tempfile.TemporaryDirectory() as tmp:
        now = 1_800_000_000
        for i in range(5):
            got = purse.ask(tmp, "F", "council", 4000, now + i, cfg)
            purse.done(tmp, got["ticket"], 3000, now + i, "ok")
        assert purse.ask(tmp, "F", "council", 4000, now + 9, cfg)["ok"]
        assert purse.today(tmp, now + 9 + 700)["used"] == 15_000 + 12_000          # (the brain crashed: nobody said done)


@test("one purse for the PC: a fort's own ruler_dir is not taken for a real call, and the evening's check says so")
def _():
    with tempfile.TemporaryDirectory() as tmp, patch.object(tokens, "DAY_FILE", Path(tmp) / "pc" / "t.json"):
        own = {**LIVE, "ruler_dir": str(Path(tmp) / "own")}
        assert ask.folder(own) == Path(tmp) / "pc"
        with patch.object(ask, "COMMAND", ["made-up"]):
            assert ask.folder(own) == Path(tmp) / "own"
    assert any("ruler_dir" in x for x in ruler_ready.loose({"ruler_dir": "x"})) and not ruler_ready.loose({})


@test("money given back only for what surely cost nothing: a sign-in refused after the page went is charged; a 401 is not")
def _():
    def of(**marks):
        class Bad:
            def __init__(self, _cfg):
                pass

            def ask(self, *_a):
                e = RuntimeError("connection reset, request req_7401 lost")
                for k, v in marks.items():
                    setattr(e, k, v)
                raise e
        with patch.object(backends, "SubscriptionBackend", Bad), patch.dict(os.environ):
            got = ruler_call._subscription({"model": "opus", "front": "f", "message": "m", "look": False})["error"]
            assert int(os.environ["CLAUDE_CODE_MAX_OUTPUT_TOKENS"]) <= 8000
            return got
    assert of() == ruler_call.SIGN_LOST and ruler_call.SIGN_LOST not in ask.UNSENT
    assert of(unsent=True) == of(status=401) == "not signed in"
    assert ruler_card.trouble_words(ruler_call.SIGN_LOST) and "failed (" not in ruler_card.trouble_words(ruler_call.SIGN_LOST)


@test("halted, or put to frozen, while the call waits for the purse: nothing is sent and the reservation goes back")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        stop, sent = Path(tmp) / "STOP", []
        call = SimpleNamespace(start=lambda *a, **k: sent.append(a) or "t", poll=lambda _t: {"text": "x", "used": 5, "error": None, "limit": False},
                               kill=lambda _t: None, orphans=lambda _d: None)
        cfg = {**LIVE, "ruler_dir": tmp}
        for how, said in (("halt", {}), ("frozen", {"ruler_mode": "frozen"}), ("", {})):
            stop.unlink(missing_ok=True)
            now, real = {}, purse.ask

            def slow(*a):
                got = real(*a)
                if how == "halt":
                    stop.write_text("")
                now.update(said)
                return got
            with patch.object(tokens, "DAY_FILE", Path(tmp) / "t.json"), patch.object(ask, "CALL", call), patch.object(purse, "ask", slow), \
                    patch.object(dfhack, "read_config", lambda path=None: dict(now)), \
                    patch.dict(sys.modules, {"overseer_cycle": SimpleNamespace(_ov=SimpleNamespace(STOP_FILE=stop))}):
                r = ask._call(ask.Job("council"), "f", "m", "sonnet", 3000, cfg)
            if how:
                assert r == {"denied": "the ruler is switched off"} and not sent, (how, r)
                assert purse._read(Path(tmp) / purse.BOOK_NAME)[0]["flight"] is None, how
            else:
                assert r["text"] == "x" and len(sent) == 1, r


@test("only an order that stood on the page can be given")
def _():
    orders = [{"id": f"name_hall:{i}", "title": "Name the hall", "params": "name"} for i in range(80)]
    text = turn.council_message({"ambition": ["x"]}, {}, {"date": "today"}, [], orders, {}, DAY)
    shown = L._shown(text)
    assert "name_hall:0" in shown and "name_hall:79" not in shown, shown


@test("fort F, 257: no room of their own for a baby, nor for a vampire walled in; and a tomb given late only while one is to spare")
def _():
    s = {"_errors": {}, "nobles": [{"unit_id": 5, "name": "Baron"}], "needs": {"stressed": [
        {"id": 1, "name": "Stâkud, Dwarven Baby", "child": True, "bedroom": False}, {"id": 2, "name": "Urist", "bedroom": False},
        {"id": 3, "name": "Pale Doren", "bedroom": False}]}, "dead": {"unburied": 0},
        "killers": {"cells": [{"kind": "vault", "unit_id": 3, "shut": True}]},
        "noble_rooms": {"free": {"bedroom": 9, "tomb": 4}, "nobles": [{"unit_id": 5, "needs": ["tomb"]}]}}
    assert [r["id"] for r in C._rooms(s, Memory(), CFG)] == ["room:5", "room:2"]
    assert C.decree_open(s, "room:5", "tomb", CFG) and C.decree_open(s, "name_hall:3", "X", CFG)
    late = copy.deepcopy(s)
    late["dead"]["unburied"] = 2
    assert not C.decree_open(late, "room:5", "tomb", CFG) and C.decree_open(late, "room:2", "bedroom", CFG)


@test("in danger nobody furnishes his level; it is still taken off, finished, and dug at the ordinary priority; in calm all goes")
def _():
    s = normalize(report("b-y253-winter"))
    s["projects"]["open"] = [{"id": 7, "kind": "tavern", "phase": "furnish", "ruler": True}, {"id": 8, "kind": "tombs", "phase": "furnish"}]

    def go(danger):
        ps = [Proposal("build", {"type": t, "project_id": i}, "r", 5) for i in (7, 8) for t in ("furnish_project", "finish_project", "prioritize_dig")]
        with patch.object(ruler_place, "danger", lambda *_a: danger):
            held = []
            fort, mine = ruler_place.split(ps, s, Memory(), CFG, held)
        assert len(fort) == 3, fort
        return {p.action["type"] for p in mine}
    assert go("a siege") == {"finish_project", "prioritize_dig"}
    assert go("") == {"finish_project", "prioritize_dig", "furnish_project"}


@test("bolts seen once at their number on the day food runs low are kept in part, not \"held\"; held a day: kept. A hall stands")
def _():
    for kind, days, want in (("bolts", 0, "part"), ("bolts", 2, "met"), ("temple", 0, "met")):
        b = lease.book({})
        row = {"id": f"x:{kind}", "kind": kind, "measure": "n", "now_value": 10, "target": 20, "deadline_days": 100, "stop_if": ["food_low"], "levers": ["l"]}
        lease.open_lease(b, row, {"name": "N"}, 0, "live", CFG)["did"] = 1
        if days:
            lease.step(b, {"n": 20}, {}, 10 * DAY - days * DAY, {})
            assert not b["ledger"] or b["ledger"][-1]["result"] == "met"
        if b["leases"]:
            lease.step(b, {"n": 20}, {"food_low": True}, 10 * DAY, {})
        assert b["ledger"][-1]["result"] == want, (kind, days, b["ledger"])


@test("the fort's own library stands while his is still dug: his promise waits for his own")
def _():
    s, m = normalize(report("b-y253-winter")), Memory()
    now, b = abs_tick(s), lease.book({})
    s["projects"]["open"] = [{"id": 7, "kind": "library", "phase": "dig", "ruler": True, "dig": {"dug": 3, "total": 90}}]
    s["projects"]["ruler_halls"] = []
    row = {"id": "hall:library", "kind": "library", "measure": "libraries", "now_value": 0, "target": 1, "deadline_days": 160}
    e = lease.open_lease(b, row, {"name": "N"}, now, "live", CFG)
    ruler_place.side(m)["starts"] = {str(e["id"]): {"at": now, "project": 7}}
    assert ruler_facts.flags(s, m, CFG, b, now).get("unfinished") == [e["id"]]


@test("suits are no choice without fuel: the Deep mine of 26 Dec had them on its menu and every order held")
def _():
    s = normalize(report("b-y253-winter"))
    step = [Proposal("ruler", {"type": "work_order", "recipe": "metal_mail_shirt", "amount": 2, "material": "INORGANIC:IRON"}, "r", 9)]
    s["buildings"]["workshops"]["MetalsmithsForge"], s["order_desk"] = 1, {}
    s["buildings"]["workshops"]["MagmaForge"] = 0
    s["military"]["gear"]["bars"] = {"IRON": 30}
    s["moods"] = {}
    for fuel, n in ((0, 0), (20, 1)):
        s["supplies"]["fuel"] = fuel
        assert len(ruler_push._let_go(s, CFG, list(step))) == n, fuel
    assert len(ruler_push._let_go(s, {**CFG, "ruler_menu_true_on": False}, list(step))) == 1


@test("missions: a place DF offers only to explore is on the rule's own list, so the row may begin")
def _():
    import planner_errands
    m = SimpleNamespace(ext={}, missions_seen={"missions_back": 3})
    s = {"missions": {"targets": [{"goal": "raid"}]}, "_errors": {}}
    with patch("planner_core.player_rules", lambda _s: {"send_missions": True}), patch("planner_missions_base.allowed_goals", lambda _s: ("explore", "raid")), \
            patch.object(planner_errands, "passed_over", lambda *_a: False):
        assert ruler_offers.missions(s, m, CFG, 80) is None      # (0.118: no row at all)
        with patch.object(planner_errands, "explore_targets", lambda *_a: [{"goal": "explore", "site_id": 4}]):
            r = ruler_offers.missions(s, m, CFG, 80)
            assert r["params"] == {"first": ["far places"]}, r


@test("a hurried hall yields to cells that can't be read; Lua's empty table is no cell and no crash")
def _():
    p = {"id": 7}
    with patch.object(ruler_place, "danger", lambda *_a: ""), patch("dig_keepers.fort_digs", lambda _s: ""):
        for cells, waits in (([], False), ({"digging": 0}, False), ({"digging": 2}, True), ({"error": "x"}, True), (None, True)):
            assert bool(ruler_hurry.yields({"werewatch": cells, "projects": {"open": []}}, None, p)) is waits, cells
    assert ruler_honest._failed_section({"dead": []}, "dead")


if __name__ == "__main__":
    finish()
