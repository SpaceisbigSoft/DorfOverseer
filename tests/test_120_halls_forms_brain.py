from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

# Check when hall widening is proposed and how replies affect the next attempt.
import copy  # noqa: E402
from types import SimpleNamespace  # noqa: E402

from planner import Memory  # noqa: E402
import planner_halls_forms as H  # noqa: E402
from features.f_halls_forms import FEATURE  # noqa: E402
from planner_core import Proposal  # noqa: E402
from planner_core_base import TICKS_PER_DAY, abs_tick  # noqa: E402


def _report(pop=60, what="hall") -> dict:
    return {
        "date": {"year": 103, "tick": 5000},
        "dwarves": {"total": pop},
        "stocks": {"drink": 1800, "prepared_meals": 1400, "food": 2900},
        "buildings": {"other": {"Bed": 40, "FarmPlot": 4}, "workshops": {"Still": 1, "Kitchen": 1}},
        "farms": {"plots": 4},
        "labor": {"miners": 4},
        "projects": {"open": []},
        "halls_forms": {"due": 4, "under_way": 0, "what": what},
    }


def _memory() -> Memory:
    m = Memory()
    m.ext["halls_forms"] = {}
    return m


def _ctx(memory, **cfg) -> SimpleNamespace:
    return SimpleNamespace(memory=memory, cfg=dict(H.CONFIG, **cfg))


def _after(s: dict, days: int) -> dict:
    later = copy.deepcopy(s)
    later["date"]["tick"] += days * TICKS_PER_DAY
    return later


def _proposals(s, ctx) -> list:
    out = []
    H.rule(s, ctx, out, [])
    return out


@test("the works rule proposes widening at fifty dwarves")
def _():
    s, ctx = _report(pop=50), _ctx(_memory())
    assert H.grown(s, {}, ctx.cfg) == (True, "50 dwarves walk these halls")
    assert FEATURE["rules"] == [("works", H.rule)]
    out = _proposals(s, ctx)
    assert [p.action for p in out] == [{"type": "widen_hall"}]
    assert out[0].reason == "the bare shoulders of a hall can be dug (50 dwarves walk these halls)"


@test("trade at fifty lets thirty dwarves widen a hall")
def _():
    s, ctx = _report(pop=30), _ctx(_memory())
    ctx.traits = {"trade": 50}
    assert H.grown(s, ctx.traits, ctx.cfg) == (True, "trade has grown, with 30 dwarves")
    out = _proposals(s, ctx)
    assert [p.action for p in out] == [{"type": "widen_hall"}]
    assert out[0].reason == "the bare shoulders of a hall can be dug (trade has grown, with 30 dwarves)"


@test("low population or trade below the threshold leaves the hall alone")
def _():
    ctx = _ctx(_memory())
    for pop, trade in ((49, 49), (29, 100), (30, True), (30, "50")):
        s = _report(pop=pop)
        ctx.traits = {"trade": trade}
        assert H.grown(s, ctx.traits, ctx.cfg) == (False, "")
        assert _proposals(s, ctx) == []


@test("only the explicit off switch clears the forms hint and stops widening")
def _():
    s, ctx = _report(), _ctx(_memory(), halls_forms_on=False)
    assert H.on(ctx.cfg) is False
    assert H.hint_keys(ctx.cfg) == {}
    assert _proposals(s, ctx) == []
    assert H.hint_keys({}) == {"forms": True}
    assert H.hint_keys({"halls_forms_on": 0}) == {"forms": True}
    assert H.hint_keys(None) == {"forms": True}


@test("long streets keep gaps except in hermit holds and well fortified war-holds")
def _():
    def fort(preset):
        return {"settings": {"preset": preset}}

    assert H.gaps_hint(fort("Merchant city"), {}, {}) == {"gaps": True}
    assert H.gaps_hint(fort("Merchant city"), {}, {"floor_gaps_on": False}) == {}
    assert H.gaps_hint(fort("Hermit hold"), {"fortification": 20}, {}) == {}
    assert H.gaps_hint(fort("War-hold"), {"fortification": 39}, {}) == {"gaps": True}
    assert H.gaps_hint(fort("War-hold"), {"fortification": 40}, {}) == {}


@test("widening needs shoulders due and no widening under way")
def _():
    s, ctx = _report(), _ctx(_memory())
    s["halls_forms"]["under_way"] = True
    assert _proposals(s, ctx) == []
    s["halls_forms"]["under_way"] = False
    for due in (0, -1, True, 1.5, "4", None):
        s["halls_forms"]["due"] = due
        assert _proposals(s, ctx) == []


@test("urgent open work or an urgent proposal takes precedence over widening")
def _():
    s, ctx = _report(), _ctx(_memory())
    s["projects"]["open"] = [{"phase": "dig", "kind": "level", "urgent": True}]
    assert _proposals(s, ctx) == []

    s["projects"]["open"] = []
    urgent = Proposal("level", {"type": "start_project", "urgent": True}, "an urgent level", 2)
    out = [urgent]
    H.rule(s, ctx, out, [])
    assert out == [urgent]


@test("digging bedrooms, dining rooms or hospitals takes precedence over widening")
def _():
    s, ctx = _report(), _ctx(_memory())
    for kind in ("bedrooms", "dining", "hospital"):
        s["projects"]["open"] = [{"phase": "dig", "kind": kind}]
        assert _proposals(s, ctx) == []
    s["projects"]["open"] = [{"phase": "furnish", "kind": "bedrooms"}]
    assert [p.action for p in _proposals(s, ctx)] == [{"type": "widen_hall"}]


@test("a success rests for twenty-eight days by default and honors the rest written by note")
def _():
    s, m = _report(), _memory()
    ctx, now = _ctx(m), abs_tick(s)
    book = m.ext["halls_forms"]
    action = {"type": "widen_hall"}
    book["nos"] = 3
    H.record(action, {"ok": True, "tiles": 8}, m, now)
    assert book["until"] == now + 28 * TICKS_PER_DAY
    assert book["nos"] == 0
    assert _proposals(_after(s, 27), ctx) == []
    assert [p.action for p in _proposals(_after(s, 28), ctx)] == [action]

    H.note(s, m, ctx.cfg)
    assert book["rest_days"] == 28
    H.note(s, m, dict(ctx.cfg, halls_forms_rest_days=35))
    assert book["rest_days"] == 35
    H.record(action, {"ok": True, "tiles": 8}, m, now)
    assert book["until"] == now + 35 * TICKS_PER_DAY


@test("refusals wait fourteen, twenty-eight, fifty-six, then at most one hundred and twelve days")
def _():
    s, m = _report(), _memory()
    book, now = m.ext["halls_forms"], abs_tick(s)
    action = {"type": "widen_hall"}
    for nos, days in enumerate((14, 28, 56, 112, 112), 1):
        reply = {"ok": False} if nos == 1 else {"rejected": True}
        H.record(action, reply, m, now)
        assert book["until"] == now + days * TICKS_PER_DAY
        assert book["nos"] == nos
        now = book["until"]
    assert H.journal(s, m) == []


@test("waiting, searching and timing out each wait one day without adding a refusal")
def _():
    s, m = _report(), _memory()
    ctx, now = _ctx(m), abs_tick(s)
    book = m.ext["halls_forms"]
    book["nos"] = 2
    action = {"type": "widen_hall"}
    for flag in ("waiting", "searching", "timed_out"):
        H.record(action, {"ok": False, "rejected": True, flag: True}, m, now)
        assert book["until"] == now + TICKS_PER_DAY
        assert book["nos"] == 2
        assert _proposals(s, ctx) == []
        assert [p.action for p in _proposals(_after(s, 1), ctx)] == [action]


@test("only a live widening records its elevation and rock left in a journal line handed out once")
def _():
    s, m = _report(), _memory()
    now = abs_tick(s)
    action = {"type": "widen_hall"}
    reply = {"ok": True, "elevation": 42, "tiles": 12, "left": 3}
    H.record({"type": "other_work"}, reply, m, now)
    H.record(dict(action, dry_run=True), reply, m, now)
    H.record(action, dict(reply, dry_run=True), m, now)
    assert m.ext["halls_forms"] == {}

    H.record(action, reply, m, now)
    assert H.journal(s, m) == [{"kind": "halls", "text": "a hall is widened on elevation 42: 12 tiles, 3 left as rock"}]
    assert H.journal(s, m) == []


@test("a court gets its own proposal and journal wording")
def _():
    s, m = _report(what="court"), _memory()
    out = _proposals(s, _ctx(m))
    assert [p.action for p in out] == [{"type": "widen_hall"}]
    assert out[0].reason == "a garden court can grow (60 dwarves walk these halls)"
    H.record(out[0].action, {"ok": True, "what": "court", "tiles": 9, "left": True}, m, abs_tick(s))
    assert H.journal(s, m) == [{"kind": "halls", "text": "a garden court is widened: 9 tiles"}]


@test("junk reports and book values are safe and deadlines more than a year out are dropped")
def _():
    s, m = _report(), _memory()
    ctx, now = _ctx(m), abs_tick(s)
    assert H.grown(None, [], None) == (False, "")
    assert H.grown({"dwarves": {"total": float("nan")}}, {"trade": []}, None) == (False, "")
    assert _proposals([], ctx) == []
    assert _proposals(s, _ctx(None)) == []
    assert _proposals(dict(s, halls_forms=[]), ctx) == []

    m.ext["halls_forms"] = []
    H.note(dict(s, date={"year": [], "tick": {}}), m, None)
    book = m.ext["halls_forms"]
    assert book["rest_days"] == 28
    for value in (True, 0, 337, 2.5, "28", []):
        H.note(s, m, {"halls_forms_rest_days": value})
        assert book["rest_days"] == 28

    book.update(until={}, nos=-5, say=[None, {"kind": "halls", "text": []}])
    s["projects"]["open"] = [None, {"phase": "dig", "kind": []}]
    assert [p.action for p in _proposals(s, ctx)] == [{"type": "widen_hall"}]
    assert H.journal(s, m) == []
    H.record({"type": "widen_hall"}, {"ok": False}, m, now)
    assert book["nos"] == 1
    assert book["until"] == now + 14 * TICKS_PER_DAY

    book["until"] = now + 336 * TICKS_PER_DAY
    H.note(s, m, ctx.cfg)
    assert book["until"] == now + 336 * TICKS_PER_DAY
    assert _proposals(s, ctx) == []
    book["until"] += 1
    assert [p.action for p in _proposals(s, ctx)] == [{"type": "widen_hall"}]
    H.note(s, m, ctx.cfg)
    assert "until" not in book


if __name__ == "__main__":
    sys.exit(finish())
