"""(0.120) Safe stages joined to the builder on the made-up lands and the bridge's own Lua.

    python tests/test_120_stages_join.py
"""
from __future__ import annotations

import sys

from harness import finish, need_lua, test

need_lua()
import embark_world as EW  # noqa: E402

NEED = "everybody sleeps on the floor"
REFUSED = "ai-overseer/refused_sites"


def fort(land="flat", **how):
    E = EW.Embark(land)
    r = E.act("found_fort", wide=True, **how)
    r = r[0] if isinstance(r, tuple) else r
    assert r["ok"], r
    return E, r


def start(E, kind, **a):
    for _ in range(300):
        r = E.act("start_project", kind=kind, **a)
        r = r[0] if isinstance(r, tuple) else r
        if not any(r.get(k) for k in ("searching", "looking", "again")):
            return r
        E.W.tick(30)
    return r


def first(value):
    return value[0] if isinstance(value, tuple) else value


def read(E, fn, *args):
    return EW.plain(first(E.call(fn, *args)))


def ready():
    E, _ = fort()
    E.work()
    E.inside(4)
    return E


def bedrooms(E, **how):
    return start(E, "bedrooms", rooms=8, room_size=3, why=NEED, **how)


def ordered(E):
    r = bedrooms(E)
    assert r["ok"], r
    return r


def site(r):
    return r["z"], r["anchor"]["x"], r["anchor"]["y"]


def book(E):
    return read(E, E.mod("ai-stages-book").report, 10)


def marks(E):
    return {(t.x, t.y, t.z) for t in E.W.idx.values() if t.dig}


def set_dig(E, cell, dig):
    E.W.set(*cell, None, E.lua.table_from({"dig": dig}))


def refuse_once(E):
    return E.lua.execute("""
        local S = ...
        local verdict = S.verdict
        local refused = false
        S.verdict = function(...)
            if not refused then
                refused = true
                return false, "made up"
            end
            return verdict(...)
        end
        return function() return refused end
    """, E.mod("ai-stages"))


def wall_marks(E, marked, z):
    return sorted(cell for cell in marked if cell[2] == z and E.W.peek(*cell).shape == "WALL")


def far_wall(E, marked, z):
    left = min(x for x, _, _ in marked)
    right = max(x for x, _, _ in marked)
    top = min(y for _, y, _ in marked)
    bottom = max(y for _, y, _ in marked)
    x, y = (left + right) // 2, (top + bottom) // 2
    for cell in ((left - 20, y, z), (right + 20, y, z), (x, top - 20, z), (x, bottom + 20, z)):
        tile = E.W.peek(*cell)
        if tile is not None and tile.shape == "WALL" and not tile.dig:
            return cell
    raise AssertionError("no unmarked wall 20 tiles beyond the designations")


def reload_to_end(B):
    for _ in range(300):
        if not first(B.reload_step(50)):
            return
    raise AssertionError("reload did not finish")


def reload_with_missing_marks(reload_enabled):
    E = ready()
    if not reload_enabled:
        E.act("stages_mode", reload=False)
    r = ordered(E)
    B = E.mod("ai-builder")
    marked = marks(E)
    missing = wall_marks(E, marked, r["z"])[:5]
    assert len(missing) == 5, missing
    for cell in missing:
        set_dig(E, cell, 0)
    hand = far_wall(E, marked, r["z"])
    set_dig(E, hand, 1)
    B.reload_forget()
    reload_to_end(B)
    assert E.W.peek(*hand).dig == 1, hand
    return E, B, missing


@test("the first bedrooms level is checked and entered in the book")
def _():
    E = ready()
    r = ordered(E)
    report = book(E)
    assert report["count"] == 1, report
    row, = report["works"]
    assert (row["kind"], row["need"], row["id"], row["state"]) == ("bedrooms", NEED, r["project_id"], "ordered"), row
    assert report["season"]["placed"] == 1, report
    stage = read(E, E.mod("ai-builder").stages_row)
    assert not stage.get("error") and not stage.get("err"), stage
    assert not [name for name in E.errors if "stage" in str(name).lower()], E.errors


@test("switching checks off keeps the first site and leaves the book empty")
def _():
    E = ready()
    E.act("stages_mode", check=False)
    unchecked = ordered(E)
    report = book(E)
    assert report["count"] == 0 and not report.get("works"), report
    E = ready()
    E.act("stages_mode", check=True)
    checked = ordered(E)
    assert site(unchecked) == site(checked), (unchecked, checked)


@test("a refused site leaves no marks and the next order goes elsewhere")
def _():
    # The untouched flat fort gives the site the first attempt would have used.
    original = site(ordered(ready()))
    E = ready()
    refuse_once(E)
    before = marks(E)
    r = bedrooms(E)
    assert r["ok"] is False and "not safe to dig there" in r.get("error", ""), r
    assert marks(E) == before, r
    r = ordered(E)
    assert site(r) != original, (original, r)
    report = book(E)
    row, = report["works"]
    assert row["id"] == r["project_id"] and sum(row["refused"].values()) == 1, row
    assert report["season"]["refused"] == 1, report


@test("a dry-run refusal leaves no saved refused site")
def _():
    E = ready()
    refused = refuse_once(E)
    r = bedrooms(E, dry_run=True)
    assert refused(), r
    saved = E.W.persist[REFUSED]
    assert saved is None or not EW.plain(saved), saved


@test("reload restores five missing marks and keeps a distant mark made by hand")
def _():
    E, B, missing = reload_with_missing_marks(True)
    assert all(E.W.peek(*cell).dig for cell in missing), missing
    row = read(E, B.reload_row)
    assert row["missing"] == 5, row


@test("switching reload off leaves the five walls unmarked")
def _():
    E, _, missing = reload_with_missing_marks(False)
    assert all(not E.W.peek(*cell).dig for cell in missing), missing


@test("reload runs again only after it is forgotten")
def _():
    E = ready()
    r = ordered(E)
    B = E.mod("ai-builder")
    cell = wall_marks(E, marks(E), r["z"])[0]
    set_dig(E, cell, 0)
    B.reload_forget()
    reload_to_end(B)
    assert E.W.peek(*cell).dig, cell

    set_dig(E, cell, 0)
    reload_to_end(B)
    assert not E.W.peek(*cell).dig, cell

    B.reload_forget()
    reload_to_end(B)
    assert E.W.peek(*cell).dig, cell


@test("handover waits for water on a dug bedroom floor to clear")
def _():
    E = ready()
    r = ordered(E)
    B = E.mod("ai-builder")
    marked = wall_marks(E, marks(E), r["z"])
    E.work()
    floors = [cell for cell in marked if E.W.peek(*cell).shape == "FLOOR"]
    assert floors, r
    cell = floors[0]
    projects = first(B.load_projects()).list
    p = next(p for p in projects.values() if p.id == r["project_id"])

    E.W.set(*cell, None, E.lua.table_from({"water": 7}))
    waiting = read(E, B.stage_handover, p)
    assert waiting["stage"] == "WATER" and waiting["waiting"] is True, waiting

    E.W.set(*cell, None, E.lua.table_from({"water": 0}))
    assert read(E, B.stage_handover, p) is None, cell


@test("a real aquifer beside a cut: refused by the checker itself, the place marked; off, nothing is said")
def _():
    E, _ = fort()
    B, S = E.mod("ai-builder"), E.mod("ai-stages")
    x, y, z = 30, 30, 50
    assert E.W.peek(x, y, z).shape == "WALL"
    cells = [{"x": x, "y": y, "z": z, "op": "dig"}]
    how = {"area": {"x1": x - 1, "y1": y - 1, "x2": x + 1, "y2": y + 1, "z": z}}
    r = E.call(B.stage_refusal, "bedrooms", cells, how)
    assert r["stage"] == "WAY", r                                  # (a hole in whole rock: nobody gets to it)
    E.W.set(x + 1, y, z, None, E.lua.table_from({"aq": True}))
    r = E.call(B.stage_refusal, "bedrooms", cells, how)
    assert r["ok"] is False and r["stage"] == "WATER" and "aquifer" in r["error"], r
    assert len(EW.plain(E.W.persist[REFUSED])) == 2
    E.act("stages_mode", check=False)
    assert E.call(B.stage_refusal, "bedrooms", cells, how) is None


if __name__ == "__main__":
    sys.exit(finish())
