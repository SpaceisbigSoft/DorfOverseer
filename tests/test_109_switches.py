"""Every part of 0.109 has a switch that works, and none takes a cycle down when it fails.

  * the table: each switch, its default, where it is read; the untried works ship off;
  * off: nothing asked, nothing remembered, no call;
  * off half-way: what is armed is disarmed, what is being dug called off, what is shut let go;
    and a feature's own master switch reaches the game's side (`off` in brain/features);
  * faults: each new report section missing, an error, a string, a list: the plan goes on, and a
    failed section holds only the rules that read it;
  * tokens: none with the ruler off.

    python tests/test_109_switches.py
"""

from __future__ import annotations

import copy
import gzip
import json
import sys
import tempfile
import threading

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "brain"), str(ROOT / "tests")]
from harness import finish, test  # noqa: E402

import digest  # noqa: E402
import features  # noqa: E402
import planner  # noqa: E402
import read_guard  # noqa: E402
import ruler_ask  # noqa: E402
import ruler_loop  # noqa: E402
import ruler_works  # noqa: E402
from planner_core import PLANNER_CONFIG as CFG, Memory  # noqa: E402

features.load()
OFF_AS_SHIPPED = {"ruler_mode": "off", "mist_on": False, "magma_forge_on": False, "grandplan_on": False, "ambush_on": False}      # (bait_on: on since 28 Dec 2026)
# switch: (default, the file that reads it, what it is off at)
SWITCHES = {
    "ruler_mode": ("off", "ruler_loop.py"), "ruler_on": (True, "ruler_loop.py"), "ruler_works_on": (True, "ruler_works.py"),
    "ruler_dig_keep_on": (True, "ruler_place.py"), "ruler_place_on": (True, "ruler_place.py"), "ruler_slot_on": (True, "ruler_place.py"), "charter_on": (True, "ruler_charter.py"),
    "mist_on": (False, "planner_mist.py"), "magma_forge_on": (False, "planner_magma_forge.py"),
    "grandplan_on": (False, "features/__init__.py"), "bait_on": (True, "features/__init__.py"),
    "ambush_on": (False, "features/__init__.py"), "renewal_on": (True, "planner_renewal.py"),
    "depot_on": (True, "features/__init__.py"), "stairsite_on": (True, "features/__init__.py"),
    "stairsite_nature": (True, "nature.py"), "stairsite_rough": (True, "stairsite.py"),
    "gates_call_on": (True, "features/f_gates.py"), "gear_bare_in_on": (True, "planner_military_few.py"),
    "gear_guards_few": (5, "planner_military_few.py"), "weres_together_on": (True, "planner_military_weres.py"),
    "safety_berserk_kill": (True, "features/f_safety.py"), "dig_keep_miners": (2, "dig_keepers.py"),
}
RAW = json.loads(gzip.open(ROOT / "tests/fixtures/f106/states/a-y254-summer.json.gz").read())
NEW = {"ambush": {"state": "none"}, "bait": {"state": "none"}, "grand_plan": {"step": "compose"}, "inner_depot": {"step": "plan"},
       "renewal": {"n": 0, "past": [], "can": {"fields": {"key": "fields:1", "what": "3 bare fields"}}}}
ACTS = {"beast_ambush", "ambush_disarm", "bait_room", "grand_plan", "inner_depot", "renewal_begin", "renewal_switch", "name_hall", "name_squad"}


def raw(**over) -> dict:
    s = copy.deepcopy(RAW)
    s.update(copy.deepcopy(NEW))
    s["founding"]["site"] = {"seed": 5, "nature": [{"kind": "cliff", "x": 90, "y": 140, "dist": 20, "dir": "west", "drop": 6}]}
    for e in s["entrances"]["entrances"]:
        e["sealed"] = True
    s.update(copy.deepcopy(over))
    return s


def cycle(s, cfg, m=None):
    """A whole cycle of the brain: notes, journal, plan, choice, answers."""
    m = m or Memory()
    s = digest.normalize(s)
    notes = list(planner.note_cycle(s, m, cfg) or [])
    features.journal(s, m, cfg)
    props, said = ruler_loop.planned(planner.plan, s, m, cfg)
    go = planner.select(props, s, m, cfg)
    go = go[0] if isinstance(go, tuple) else go
    planner.record([(p, {"ok": True}) for p in go], s, m)
    return props, notes + said, m


def asked(props) -> list:
    return [p.action for p in props if p.action.get("type") in ACTS or p.action.get("type") == "water_work"
            and p.action.get("kind") in ("mist", "magma")]


# --- the table ------------------------------------------------------------------------------

@test("each switch: there, at its default, and read where the table says; the untried works ship off")
def _():
    for k, v in OFF_AS_SHIPPED.items():
        assert CFG[k] == v and type(CFG[k]) is type(v), (k, CFG[k])
    for k, (default, where) in SWITCHES.items():
        assert CFG[k] == default, (k, CFG[k])
        text = (ROOT / "brain" / where).read_text(encoding="utf-8")
        assert k in text or where == "features/__init__.py" and k[:-3] in features.FEATURES, (k, where)


@test("off: none of its steps, no memory of its own, no thread; the game's survey told once")
def _():
    off = {**CFG, **OFF_AS_SHIPPED, "bait_on": False, "renewal_on": False, "depot_on": False, "stairsite_on": False, "charter_on": False, "saga_squad_names_on": False}
    before = threading.active_count()
    props, notes, m = cycle(raw(), off)
    assert asked(props) == [{"type": "renewal_switch", "on": False}], asked(props)
    for name in ("ambush", "bait", "grandplan", "depot", "renewal", "stairsite", "ruler", "charter", "ruler_slot"):
        assert not m.ext.get(name), (name, m.ext.get(name))
    assert not (m.culture or {}).get("charter") and ruler_loop.LIVE["job"] is None and threading.active_count() == before
    s = raw()
    s["renewal"]["off"] = True
    assert not asked(cycle(s, off)[0])
    assert asked(cycle(s, CFG)[0])[0] == {"type": "renewal_switch", "on": True}, "and on again"


@test("each new action: in the bridge's table, dry-run able, a class, words for the panel, the self-test's arguments; each section a default and the guard")
def _():
    import re
    import hold_classes
    import overseer_words
    import selftest_dry
    names = set()
    for f in ("ambush", "bait", "depot", "grandplan", "renewal", "naming"):
        text = (ROOT / "lua" / f"ai-feat-{f}.lua").read_text(encoding="utf-8")
        text = text[text.rindex("FEATURE = {"):]
        dry = set(re.findall(r"'(\w+)'", re.search(r"dry_ok = \{(.*?)\}", text, re.S)[1]))
        acts = text[:text.index("dry_ok")]
        assert dry and all(re.search(rf"\b{n} = ", acts) for n in dry), f
        names |= dry
    assert names == ACTS, names ^ ACTS
    for n in names:
        assert n in hold_classes.ACTION_CLASS and n in selftest_dry.FEATURE_ARGS, n
        assert overseer_words.short({"type": n}) == overseer_words.SHORT_WORDS[n], n
    assert "mist" in overseer_words.short({"type": "water_work", "kind": "mist"})
    assert all(digest.SECTION_DEFAULTS[k] == {} for k in NEW)
    hub = (ROOT / "lua" / "ai-bridge-features.lua").read_text(encoding="utf-8")
    assert "SECTIONS[n], owner['sections.' .. n] = guard_section(name, fn), name" in hub       # (safe() of the features)


# --- off half-way ---------------------------------------------------------------------------

def water(kind, stage, **more):
    ident = "magma:MagmaForge" if kind == "magma" else kind
    return {"works": {ident: {"kind": kind, "stage": stage, **more}}, "refused": {}}


@test("half-way: a fall or a forge hall still being dug is called off; one with its gates begun is not torn open")
def _():
    def got(ww):
        return [a for a in asked(cycle(raw(waterworks=ww), CFG)[0]) if a["type"] == "water_work"]
    for stage in ("planned", "digging"):
        a, = got(water("mist", stage, dig_left=9))
        assert a["retire"] is True and a["kind"] == "mist"
        a, = got(water("magma", stage, dig_left=9, style="hall", shop="MagmaForge"))
        assert a["retire"] is True and a["shop"] == "MagmaForge"
    assert not got(water("mist", "building", build_left=3))
    a, = got(water("mist", "done", gate="open", gate2="open"))
    assert a["shut"] is True and not a.get("retire")
    for ww in (water("magma", "building", style="hall", shop="MagmaForge"), water("magma", "digging", shop="MagmaForge")):
        assert not any(a.get("retire") for a in got(ww)), "its gate is finished; the one-pit shop is no hall"
    ww = water("magma", "digging", dig_left=9, style="hall", shop="MagmaForge")
    assert not any(a.get("retire") for a in asked(cycle(raw(waterworks=ww), {**CFG, "magma_forge_on": True})[0]))


@test("half-way: the depot digs no more; its gate still held up is let down once it is joined, never before")
def _():
    off = {**CFG, "depot_on": False}
    def got(**d):
        return [a for a in asked(cycle(raw(inner_depot={"inside": True, **d}), off)[0]) if a["type"] == "inner_depot"]
    for step in ("dig", "depot", "bridge", "lever", "link", "raise", "passage", "door", "open", "scan", "move"):
        assert not got(step=step), step
    assert not got(step="lower") and not got(step="lower", joined=3, waiting=True)
    import planner_siege_lane
    real, planner_siege_lane.lane_quiet = planner_siege_lane.lane_quiet, lambda *_a: True
    try:
        assert got(step="lower", joined=3)
    finally:
        planner_siege_lane.lane_quiet = real


@test("a feature's master switch reaches the game: the gates' waiter and calls, the berserk hunt, the were watcher")
def _():
    s = raw()
    s["entrances"]["gates_watch"] = {**dict.fromkeys(("on", "pulse_on", "split_on", "let_in_on", "lost_close_on", "canopy_on", "call_on"), True)}
    s["insane_spared"] = {"mad_on": False, "berserk": {"on": True}}
    s["werewatch"] = {"on": True, "armed": True, "dig_first": True, "inside": []}

    def told(cfg):
        return {p.action["type"]: p.action for p in cycle(copy.deepcopy(s), cfg)[0]
                if p.action["type"] in ("gates_switch", "berserk_kill", "weres_watch")}
    assert not told(CFG)
    t = told({**CFG, "gates_on": False, "safety_on": False, "weres_on": False})
    assert not any(v for k, v in t["gates_switch"].items() if k != "type") and "call" in t["gates_switch"], t
    assert t["berserk_kill"]["on"] is False and t["weres_watch"]["on"] is False
    t = told({**CFG, "gates_call_on": False})
    assert t["gates_switch"]["call"] is False and t["gates_switch"]["on"] is True


@test("ruler_works_on off: a work kept from a lease is tended no more: the fall shut, the ambush disarmed; a dig called off")
def _():
    s = digest.normalize(raw(ambush={"state": "armed", "armed": True}, waterworks=water("mist", "done", gate="open", gate2="open")))
    def fort(state):
        m = Memory()
        m.ext["ruler_slot"] = {"works": {k: {"id": 1, "state": state, "at": planner.abs_tick(s)} for k in ("ambush", "mist")}}
        return m
    on = ruler_works.apply(s, fort("kept"), CFG)
    assert on["ambush_on"] and on["mist_on"], "a lease's works outlive the ruler"
    m, off = fort("kept"), {**CFG, "ruler_works_on": False}
    assert ruler_works.apply(s, m, off) is off and not ruler_works.entries(m)
    acts = asked(ruler_loop.planned(planner.plan, s, fort("kept"), off)[0])
    assert {"type": "ambush_disarm", "why": "switched off"} in acts and any(a.get("shut") for a in acts), acts
    dry = digest.normalize(raw(waterworks=water("mist", "digging", dig_left=5)))
    assert any(a.get("retire") for a in asked(ruler_loop.planned(planner.plan, dry, fort("closing"), off)[0]))


# --- the loader's `off` ---------------------------------------------------------------------

@test("a feature's off function: run only while it is off, can only add, a failure is a note")
def _():
    f = features.FEATURES["ambush"]
    was = f["off"]

    def bad(s, ctx, proposals, notes):
        assert proposals == [], "the fort's own proposals are not shown to it"
        raise ValueError("boom")
    f["off"] = bad
    try:
        props, notes, m = cycle(raw(), CFG)
        assert len(props) > 20 and [n for n in notes if "feature_ambush_off failed (ValueError: boom" in n] and "ambush" not in m.ext
        assert not [n for n in cycle(raw(), {**CFG, "ambush_on": True})[1] if "ambush_off" in n]
    finally:
        f["off"] = was


# --- faults ---------------------------------------------------------------------------------

ALL_ON = {**CFG, "mist_on": True, "magma_forge_on": True, "grandplan_on": True, "bait_on": True, "ambush_on": True, "ruler_mode": "scripted"}
# (junk inside a section: its own rule may give up, said; the others run)
FAULTS = (None, {"error": "attempt to index a nil value"}, "text", [], {"state": 5, "step": ["x"], "n": "?", "past": 3, "can": [1]})


@test("each new section nil, an error, a string, a list, junk: the plan goes on, whole but for that section's own rules")
def _():
    base, notes, _m = cycle(raw(), ALL_ON)
    assert not [n for n in notes if "failed" in n], notes
    had = {p.rule for p in base}
    own = {"ambush": "ambush", "bait": "bait", "grand_plan": "grand_plan", "inner_depot": "inner_depot", "renewal": "renewal", "siege_odds": ""}
    assert {"project", "build", "furniture"} & had
    for name, mine in own.items():
        for v in FAULTS:
            s = raw(**{name: v})
            if v is None:
                del s[name]
            props, notes, _m = cycle(s, ALL_ON)
            assert not [n for n in notes if "failed" in n], (name, v, notes)
            lost = {r for r in had - {p.rule for p in props} if not (mine and r.startswith(mine))}
            assert not lost - {"ruler", "landmark_sites"}, (name, v, lost)


@test("the new parts inside older sections, all broken at once: nothing fails")
def _():
    for v in FAULTS:
        s = raw()
        s["founding"]["site"], s["labor"]["miners_now"], s["entrances"]["gates_watch"] = v, v, v
        s["insane_spared"] = {"berserk": v}
        _p, notes, _m = cycle(s, ALL_ON)
        assert not [n for n in notes if "failed" in n], (v, notes)


@test("normalizing a rule's view of the report is no reading of it: a failed section holds only who asked for it")
def _():
    s = digest.normalize(raw(siege_odds={"error": "x"}))
    view = read_guard.TrackedState(s)
    view.get("dwarves")
    digest.normalize(view)
    assert view.read == {"dwarves"} and "siege_odds" in s["_errors"], view.read


# --- tokens ---------------------------------------------------------------------------------

class Never:
    def __getattr__(self, name):
        raise AssertionError(f"the model was asked ({name})")


@test("ruler off (the mode, ruler_on, a word unknown, scripted): no purse, no process, no thread, though all is ready for a call")
def _():
    import ruler_call
    import ruler_purse
    kept = ruler_ask.CALL, ruler_purse.ask, ruler_ask.start, ruler_ask.refresh, ruler_loop.CALLS
    ruler_ask.CALL, ruler_purse.ask = Never(), (lambda *_a, **_k: (_ for _ in ()).throw(AssertionError("purse")))
    started = []
    ruler_ask.start = lambda *a: started.append(a)
    ruler_ask.refresh = lambda *a: started.append(a)
    ruler_loop.CALLS = True                    # (as the acting overseer on autopilot)
    try:
        for change in ({"ruler_mode": "off"}, {"ruler_mode": "live", "ruler_on": False}, {"ruler_mode": "Live"}, {"ruler_mode": True}, {"ruler_mode": None}):
            ruler_loop.reset()
            m = Memory()
            m.ext["ruler"] = {"turns": {}}      # a fort that had a ruler
            cycle(raw(), {**CFG, **change}, m)
            assert not started, (change, started)
            assert not ruler_loop.LIVE["out"]
    finally:
        ruler_ask.CALL, ruler_purse.ask, ruler_ask.start, ruler_ask.refresh, ruler_loop.CALLS = kept
        ruler_loop.reset()
    assert ruler_ask.CALL is ruler_call


@test("the last lock: a call asked for by any other way is denied before the purse unless the ruler is live (or founding, frozen)")
def _():
    kept = ruler_ask.CALL
    ruler_ask.CALL = Never()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            for how in ({}, {"ruler_mode": "off"}, {"ruler_mode": "scripted"}, {"ruler_mode": "frozen"}, {"ruler_mode": "live", "ruler_on": False}):
                job = ruler_ask.start("council", "front", "message", "sonnet", 900, {**how, "ruler_dir": tmp})
                job.thread.join(10)
                assert job.result == {"denied": "the ruler is switched off"}, (how, job.result)
            assert not list(Path(tmp).iterdir()), "and nothing was reserved"
    finally:
        ruler_ask.CALL = kept


@test("switched off while a call is under way (ruler_on too): the call is stopped at the next cycle")
def _():
    class Job:
        stopped = False

        def stop(self):
            self.stopped = True
    for change in ({"ruler_mode": "off"}, {"ruler_mode": "live", "ruler_on": False}):
        ruler_loop.reset()
        job = ruler_loop.LIVE["job"] = Job()
        cycle(raw(), {**CFG, **change})
        assert job.stopped and ruler_loop.LIVE["job"] is None, change


@test("only ruler_ask starts the ruler's calls, and only ruler_loop asks it to")
def _():
    for f in (ROOT / "brain").rglob("*.py"):
        text = f.read_text(encoding="utf-8")
        if f.name not in ("ruler_ask.py", "ruler_call.py"):
            assert "ruler_call.start(" not in text, f.name
        if f.name != "ruler_loop.py":
            assert "ask.start(" not in text.replace("ruler_ask.start(...)", ""), f.name


if __name__ == "__main__":
    finish()
