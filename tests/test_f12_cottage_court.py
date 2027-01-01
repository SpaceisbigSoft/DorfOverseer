"""Hermit cottage courts through the housing planner and project bridge."""

import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "brain"))
from harness import finish, need_lua, test  # noqa: E402

need_lua()
import embark_world as EW  # noqa: E402
from test_120_quiet_join import fort, plain, start  # noqa: E402
from test_119_nyearfour_ownworks import C, Memory, Proposal, fort as planning_fort  # noqa: E402
import planner_cottage_court as court  # noqa: E402


@test("a cottage order has separate cottages, annex beds and a dining nook")
def _():
    E, _ = fort()
    layouts = E.mod("ai-layouts")
    params = E.lua.table_from({"rooms": 6, "room_size": 2, "cottage_court": True})
    layout = EW.plain(layouts.make("bedrooms", params))
    assert layout["summary"]["cottage_court"] is True, layout["summary"]
    assert layout["summary"]["annex_beds"] == 2
    assert layout["furniture"]["Table"] == layout["furniture"]["Chair"] == 2
    assert len(layout["place"]) == 1
    for x in range(1, 12):
        assert all(layout["tiles"][x][y] for y in (-1, 0, 1))
    for x in range(12, 17):
        assert all(layout["tiles"][x][y] for y in (0, 1))


def offer(E, **options):
    return start(E, "bedrooms", rooms=6, room_size=2, cottage_court=True, floor=False, **options)


def court_probe(*, late=False):
    E, _ = fort()
    E.work()
    E.inside(4)
    E.lua.execute(r"""
        local cottage, builder, late = ...
        local site = cottage.site
        local now, sliced, looked
        cottage.os = {clock = function() return now end}
        cottage.site = function(B, layouts, L, params, data, stairs, reserved, ceiling, began, ...)
            now = began
            if late then now, stairs = began + 1, {stairs[1]} end
            return site(B, layouts, L, params, data, stairs, reserved, ceiling, began, ...)
        end
        builder.check_site = function(L)
            looked[#looked+1] = L.orient
            if sliced then now = now + 1 end
            return false, 'test site rejection'
        end
        function cottage.test_check(one)
            sliced, looked = one, {}
            return looked
        end
    """, E.mod("ai-cottage-court"), E.mod("ai-builder"), late)
    cottage = E.mod("ai-cottage-court")

    def ask(*, dry=False, sliced=True, last=False):
        checked = cottage.test_check(sliced)
        answer = plain(E.act("start_project", kind="bedrooms", rooms=6, room_size=2, cottage_court=True,
                             floor=False, dry_run=dry))
        if sliced and not dry and not last:
            assert answer.get("searching") is True and not answer.get("rejected"), answer
        else:
            assert answer.get("rejected") is True and not answer.get("searching"), answer
            if dry and sliced:
                assert answer["error"] == "the cottage court search exceeded its available time", answer
            if last:
                assert answer["error"] == "no dry, quiet ground clear of claims for the whole cottage court", answer
        return list(checked.values())

    return ask


@test("cottage previews begin independently and leave a sliced live search at its next candidate")
def _():
    ask = court_probe()
    assert ask(dry=True) == [0]
    assert ask() == [0], "a preview must not skip the first live candidate"
    assert ask(dry=True, sliced=False)[0] == 0
    assert ask() == [1], "an exhausted preview must not reset a live search"
    assert ask(dry=True) == [0]
    assert ask() == [2], "a sliced preview must not advance a live search"


@test("an expired preparation slice still advances and exhausts all four turns")
def _():
    ask = court_probe(late=True)
    assert ask(dry=True) == [0]
    assert ask() == [0]
    assert ask() == [1]
    assert ask() == [2]
    assert ask(last=True) == [3]
    assert ask() == [0]


@test("a wet or claimed flank leaves the court untouched")
def _():
    for fault in ("wet", "claim"):
        E, _ = fort()
        E.work()
        E.inside(4)
        B = E.mod("ai-builder")
        # Limit the shortlist to the known main stair and all its four turns.
        stairs = B.find_stairs(1)
        st = stairs[1]
        z = st.z_bottom - 1
        for dx, dy in ((16, 1), (-16, 1), (1, 16), (-1, 16)):
            x, y = st.x + dx, st.y + dy
            if fault == "wet":
                E.W.set(x, y, z, "WALL", E.table({"material": "STONE", "aq": True}))
            else:
                B.mark_refused_site(E.table({"x1": x, "x2": x, "y1": y, "y2": y, "z": z}))
        before = len(B.load_projects().list)
        result = offer(E)
        assert not result["ok"] and len(B.load_projects().list) == before, result


@test("the saved court waits for all annex cuts and hands over a dining room and all six bedrooms")
def _():
    E, _ = fort()
    E.work()
    E.inside(4)
    result = offer(E)
    assert result["ok"], result
    B = E.mod("ai-builder")
    p = list(B.load_projects().list.values())[-1]
    assert p.cottage_court is True
    E.work()
    tile = p.cells.zone[6]
    x, y, z = p.anchor.x + tile.x, p.anchor.y + tile.y, p.z
    E.W.set(x, y, z, "WALL")
    assert not B.furnish_project(p.id, True, True).ok
    assert not E.act("level_cut", project_id=p.id)["ok"]
    report = plain(E.mod("ai-bridge").SECTIONS.cottage_court())
    assert report["court"]["phase"] == "dig", report
    E.W.set(x, y, z, "FLOOR")
    ready = B.furnish_project(p.id, True)
    assert ready.ok, EW.plain(ready)
    assert ready.placed.zone == 7 and ready.placed.place == 1, EW.plain(ready)
    assert not offer(E)["ok"]


@test("low-Spacing Hermit demand uses the court within capacity and preserves ordinary overflow and switch-off")
def _():
    s = planning_fort("Hermit hold")
    s["cottage_court"] = {"court": False}
    s["homes"].update(rooms_wanted=6, free_bedrooms=0)
    ordinary = Proposal("homes_dig", {"type": "start_project", "kind": "bedrooms", "rooms": 8}, "rooms", 4)

    def plan(enabled=True):
        queue = [ordinary]
        ctx = SimpleNamespace(cfg={**C, "cottage_court_on": enabled}, memory=Memory(), traits=s["settings"]["traits"])
        court.rule(s, ctx, queue, [])
        return queue[0]

    assert plan().action.get("cottage_court") is True
    assert plan(False) is ordinary
    s["homes"]["rooms_wanted"] = 7
    assert plan() is ordinary
    s["homes"].update(rooms_wanted=8, free_waiting=2)
    assert plan().action.get("cottage_court") is True
    s["cottage_court"]["court"] = {"id": 17, "phase": "done"}
    assert plan() is ordinary
    s["cottage_court"]["court"] = False
    s["settings"]["traits"]["spacing"] = 1
    assert plan() is ordinary


if __name__ == "__main__":
    finish()
