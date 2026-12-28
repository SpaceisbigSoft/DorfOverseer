"""(0.119 night timer) A landmark's place looked for over the frames: a 31x21 hall held the game for 3.8 s in one call (armies' fort, 28 Dec
02:19:54). The sliced search gives the sites the search in one go gives, on drawn maps; no stretch of it is long; ground dug or taken
meanwhile is left out; and an answer "still looking" uses up none of the landmark's tries.

    python tests/test_119_ntimer_sites.py
"""

from __future__ import annotations

import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "brain"), str(ROOT / "tests")]
from harness import finish, need_lua, test  # noqa: E402

need = need_lua
try:
    import test_d0_sites as D  # noqa: E402
    import test_109_slices as SL  # noqa: E402
except SystemExit:
    print("SKIPPED: these tests need the lupa package (pip install lupa)")
    sys.exit(0)
from harness import RESULTS  # noqa: E402

RESULTS.clear()                 # (theirs are run by their own files)
B, W, LUA, lt = D.B, D.W, D.LUA, D.lt
ENVS = [(31, 21, 1), (23, 23, 1), (15, 11, 1), (21, 15, 2), (7, 7, 3)]


def ask(S, w, h, levels, toward=None):
    """The search over the calls and frames till it answers: (answer, calls)."""
    LUA.globals().SLICED = S
    LUA.execute("OLD_REQ = OLD_REQ or reqscript; reqscript = function(n) if n == 'ai-slices' then return SLICED or error('none') end return OLD_REQ(n) end")
    env = lt({"w": w, "h": h, "levels": levels, "ground": "rock"})
    for n in range(1, 4000):
        r = B.landmark_sites(env, "great_hall", 4, lt(toward) if toward else None)
        if not r.searching:
            LUA.globals().SLICED = None
            return r, n
        assert r.ok is False and r.rejected and r.error
        if S:
            S.frame()
    raise AssertionError("it never ended")


def plain(v):
    if type(v).__name__ != "_LuaTable":
        return v
    return {k: plain(x) for k, x in v.items()}


def drawn(seed):
    """The fake fort with veins of water-bearing rock and old rooms in the rock round its stair."""
    D._reset()
    rnd = random.Random(seed)
    for _ in range(rnd.randint(0, 45)):
        x, y, z = rnd.randint(15, 105), rnd.randint(15, 105), rnd.randint(52, 80)
        for i in range(rnd.randint(1, 9)):
            for j in range(rnd.randint(1, 5)):
                if W.peek(x + i, y + j, z).shape == "WALL":
                    W.set(x + i, y + j, z, LUA.table_from({"aquifer": True}))


def both(seed, w, h, levels, toward=None, step=0.02):
    drawn(seed)
    B.SEARCH_SECONDS = 10 ** 9
    whole, _n = ask(None, w, h, levels, toward)
    kept = plain(W.persist["ai-overseer/bp-sites"]) if whole.ok else None
    drawn(seed)
    S = SL.slices(LUA, step)
    got, n = ask(S, w, h, levels, toward)
    return plain(whole), kept, plain(got), (plain(W.persist["ai-overseer/bp-sites"]) if got.ok else None), n


@test("the same sites, words, records and refusals as in one go, on 30 drawn maps; most searches paused")
def _():
    need()
    paused = fits = 0
    for seed in range(30):
        w, h, levels = ENVS[seed % len(ENVS)]
        a, ka, b, kb, n = both(seed, w, h, levels, {"x": 10, "y": 90} if seed % 3 == 0 else None)
        assert a == b and ka == kb, (seed, a, b)
        paused, fits = paused + (n > 1), fits + (a["ok"] is True)
    assert paused >= 20 and fits >= 10, (paused, fits)


@test("no stretch between two pauses reads more than one level's checks: a small part of the whole search")
def _():
    need()
    drawn(3)
    S = SL.slices(LUA, 0.2)                    # (its clock: every pause it may take, it takes)
    LUA.execute("""local B, S = ...
      READS, MOST, ALL = 0, 0, 0
      TI = B.tile_info
      B.tile_info = function(...) READS = READS + 1; ALL = ALL + 1; return TI(...) end
      local hunt = S.hunt
      S.hunt = function(name, spec)
        local e, l = spec.enter, spec.leave
        spec.enter = function() READS = 0; e() end
        spec.leave = function() if READS > MOST then MOST = READS end; l() end
        return hunt(name, spec)
      end""", B, S)
    try:
        r, n = ask(S, 31, 21, 1)
    finally:
        LUA.execute("local B = ...; B.tile_info = TI", B)
    g = LUA.globals()
    assert n > 10 and g.MOST <= 33 * 60 and g.MOST * 5 < g.ALL, (n, g.MOST, g.ALL)


@test("a site dug into or taken by a project while the rest was looked for is left out; the others are offered")
def _():
    need()
    for how in ("dug", "taken"):
        D._reset()
        B.SEARCH_SECONDS = 10 ** 9
        whole, _n = ask(None, 7, 7, 1)
        sites = [plain(B.offered_site(f"S{i}")) for i in range(1, len(list(whole.sites.values())) + 1)]
        first = sites[0]
        assert len(sites) >= 2
        D._reset()
        S = SL.slices(LUA, 0.2)
        LUA.globals().SLICED = S
        env = lt({"w": 7, "h": 7, "levels": 1, "ground": "rock"})
        assert B.landmark_sites(env, "great_hall", 4).searching
        while S.frame():
            pass                                # (found by the frames, not asked for yet)
        x, y, z = first["anchor"]["x"], first["anchor"]["y"], first["z"]
        if how == "dug":
            W.set(x, y, z, LUA.table_from({"shape": "FLOOR"}))
        else:
            W.persist["ai-overseer/projects"] = lt({"next_id": 2, "list": [
                {"id": 1, "kind": "storage", "phase": "dig", "z": z, "area": {"x1": x - 2, "y1": y - 2, "x2": x + 2, "y2": y + 2, "z": z}}]})
        r, _n = ask(S, 7, 7, 1)
        got = [plain(B.offered_site(f"S{i}")) for i in range(1, len(list(r.sites.values())) + 1)]
        assert r.ok and len(got) == len(sites) - 1 and all(g["anchor"] != first["anchor"] or g["z"] != z for g in got), (how, got)
    D._reset()


@test("switched off, or without the slices: one call, the old deadline")
def _():
    need()
    drawn(1)
    S = SL.slices(LUA, 0.2)
    B.SITES_HUNT_ON = False
    try:
        _r, n = ask(S, 31, 21, 1)
        assert n == 1
    finally:
        B.SITES_HUNT_ON = True
    B.SEARCH_SECONDS = -1
    r, n = ask(None, 31, 21, 1)
    assert n == 1 and not r.ok and r.error.startswith("search cut short"), r.error
    D._reset()


@test("brain: 'still looking' uses up no try of the landmark; a plain no does; it is asked again the next day")
def _():
    import planner_core_refusals as R
    import planner_design as PD
    from planner import Memory, Proposal
    m = Memory()
    e = {"id": 1, "kind": "great_hall", "name": "The Hall", "status": "due", "env": [31, 21, 1, "rock"], "tries": 0}
    PD.landmarks_of(m, create=True).setdefault("list", []).append(e)
    was = PD.active_landmark
    PD.active_landmark = lambda _m: e
    try:
        p = Proposal("landmark_sites", {"type": "blueprint_sites", "purpose": "great_hall"}, "w", 6)
        r = {"ok": False, "rejected": True, "searching": True, "error": "a place for the landmark is still being looked for"}
        assert PD.note_design(p, r, {}, m, 1200) == [] and e["tries"] == 0 and e["status"] == "due", e
        assert R.brief_timeout(m, p, r)
        PD.note_design(p, {"ok": False, "error": "no place in the rock"}, {}, m, 1200)
        assert e["tries"] == 1, e
    finally:
        PD.active_landmark = was


if __name__ == "__main__":
    sys.exit(finish())
