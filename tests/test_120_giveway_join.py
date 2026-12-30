"""(0.120) The builder gives way when a level has no place, on the made-up lands and the bridge's own Lua.

    python tests/test_120_giveway_join.py
"""
from __future__ import annotations

import sys

from harness import finish, need_lua, test

need_lua()
import embark_world as EW  # noqa: E402


def rows(E):
    S = E.mod("ai-shafts")
    return EW.plain(S.load()[0] if isinstance(S.load(), tuple) else S.load())["list"]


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


def ready_fort(**how):
    E, _ = fort(keep_shaft=True, **how)
    E.work()
    E.inside(4)
    W = E.mod("ai-giveway")
    W.forget()
    W.SECONDS = 30
    return E


def projects(E):
    saved = E.mod("ai-builder").load_projects()
    return EW.plain(saved[0] if isinstance(saved, tuple) else saved)["list"]


def disable_floor_search(E):
    B = E.mod("ai-builder")
    B.floor_site = E.lua.eval("function(params, ...) return nil, 'none' end")
    return B


def block_large_layouts(E):
    B = disable_floor_search(E)
    B.choose_site = E.lua.eval("""
        function(real)
            return function(L, ...)
                if #L.build > 40 then return nil, 'layout too large' end
                return real(L, ...)
            end
        end
    """)(B.choose_site)


def block_reserved_boxes(E, field):
    B = disable_floor_search(E)
    B.choose_site = E.lua.eval("""
        function(real, field)
            return function(L, stairs, reserved, ...)
                for _, box in ipairs(reserved) do
                    if box[field] then return nil, 'reserved ground' end
                end
                return real(L, stairs, reserved, ...)
            end
        end
    """)(B.choose_site, field)


@test("bedrooms give way on size and save the smaller room count")
def _():
    E = ready_fort(wide_stair=True)
    block_large_layouts(E)
    r = start(E, "bedrooms", rooms=24, room_size=3)
    assert r["ok"] and r["kind"] == "bedrooms", r
    assert "size" in (r.get("gave_way") or ""), r
    saved = [p for p in projects(E) if p["id"] == r["project_id"]]
    assert len(saved) == 1, (r, saved)
    rooms = saved[0]["params"]["rooms"]
    assert rooms < 24, (r, saved[0])
    summary = r.get("summary")
    if summary is not None:
        assert rooms == summary.get("rooms"), (r, saved[0])
    assert next(s for s in rows(E) if s["role"] == "main").get("plan"), rows(E)        # (nothing but the size gave way)
    assert any(s["state"] == "kept" for s in rows(E)), rows(E)


@test("bedrooms are refused and no project is saved when giving way is disabled")
def _():
    E = ready_fort()
    block_large_layouts(E)
    r = start(E, "bedrooms", rooms=24, room_size=3, giveway=False)
    assert not r["ok"] and r.get("error"), r
    saved = projects(E)
    assert not saved, (r, saved)


@test("bedrooms give up the second stair only when they take its ground")
def _():
    E = ready_fort()
    kept_id = next(s["id"] for s in rows(E) if s["state"] == "kept")
    block_reserved_boxes(E, "shaft_kept")
    r = start(E, "bedrooms", rooms=8, room_size=3)
    assert r["ok"], r
    state = next((s["state"] for s in rows(E) if s["id"] == kept_id), None)
    expected = "given" if "second stair" in (r.get("gave_way") or "") else "kept"
    assert state == expected, (r, state)


@test("a library cannot give up the kept second stair")
def _():
    E = ready_fort()
    kept_id = next(s["id"] for s in rows(E) if s["state"] == "kept")
    block_reserved_boxes(E, "shaft_kept")
    r = start(E, "library", bookcases=6)
    assert not r["ok"] and r.get("error"), r
    state = next((s["state"] for s in rows(E) if s["id"] == kept_id), None)
    assert state == "kept", (r, state)


@test("bedrooms keep the main stair's plan unless the answer names its side steps")
def _():
    E = ready_fort(wide_stair=True)
    main = next(s for s in rows(E) if s["role"] == "main")
    assert main.get("plan"), main
    block_reserved_boxes(E, "plan_of")
    r = start(E, "bedrooms", rooms=8, room_size=3)
    assert r["ok"], r
    after = next((s for s in rows(E) if s["id"] == main["id"]), None)
    assert after is not None, (r, after)
    if "side steps" in (r.get("gave_way") or ""):
        assert "plan" not in after, (r, after)
    else:
        assert after.get("plan") == main["plan"], (r, after)


@test("a shaft plan can give way once and the change survives saving")
def _():
    E = ready_fort(wide_stair=True)
    main = next(s for s in rows(E) if s["role"] == "main")
    S = E.mod("ai-shafts")
    rec = S.load()
    rec = rec[0] if isinstance(rec, tuple) else rec
    r = S.plan_gives_way(rec, main["id"], "why")
    assert r is True, r
    S.save(rec)
    saved = rows(E)
    assert any(s["id"] == main["id"] and "plan" not in s for s in saved), (r, saved)
    r = S.plan_gives_way(rec, main["id"], "why")
    assert r is False, r
    r = S.plan_gives_way(rec, -1, "why")
    assert r is False, r


@test("a district below the main stair's reach searches from the shaft's bottom levels")
def _():
    E = ready_fort()
    r = start(E, "bedrooms", rooms=8, room_size=3)
    assert r["ok"], r
    E.work()
    E.inside(4)
    main = next(s for s in rows(E) if s["role"] == "main")
    offset = E.mod("ai-builder").elevation_offset()
    elev_lo = main["z_bottom"] - 14 + offset
    for _ in range(300):
        r = E.act("dig_stairwell", dir="east", elev_lo=elev_lo, elev_hi=elev_lo + 2)
        r = r[0] if isinstance(r, tuple) else r
        if not r.get("searching"):
            break
        E.W.tick(30)
    assert not r.get("searching"), r
    assert "reaches no level" not in (r.get("error") or ""), r
    if r["ok"]:
        assert r["elev_bottom"] == main["z_bottom"] - 8 + offset, r


if __name__ == "__main__":
    sys.exit(finish())
