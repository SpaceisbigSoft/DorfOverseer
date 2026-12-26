"""(0.114 upgrade) The owner's forts A, B, C and F of 0.109.3 take today's brain in one step: their real memory and last
reports (tests/fixtures/f114_upgrade; paths taken out). Nothing fails, and the heavy new rules begin one after another."""
import copy
import gzip
import json
import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ["DFAI_LOG_DIR"] = tempfile.mkdtemp(prefix="dfai-test-")
os.environ["DFAI_STRATEGIST_SHADOW"] = "0"
sys.path[:0] = [str(ROOT / "brain"), str(ROOT / "tools")]

import features  # noqa: E402
import memstore  # noqa: E402
import planner_ease as E  # noqa: E402
import switches_off  # noqa: E402
import upgrade_replay as R  # noqa: E402
from planner_core import PLANNER_CONFIG, Memory  # noqa: E402

FIX = ROOT / "tests" / "fixtures" / "f114_upgrade"
features.load()
DAY = 1200


def read(name):
    return json.loads(gzip.decompress((FIX / name).read_bytes()).decode("utf-8"))


def state(day, alarm=False, pop=99, **fort):
    t = 257 * 403200 + day * DAY
    return {"date": {"year": t // 403200, "tick": t % 403200}, "civ_alert": alarm, "dwarves": {"total": pop}, "fort": fort}


def old_memory():
    m = Memory()
    m.timeline = {"years": [{"year": 250}], "seasons": [], "days": []}
    return m


def off(cfg):
    return {k for x in E.STEPS for k in x[2] if cfg.get(k) is False}


def test_old_memory_reads_whole():
    for f in "abcf":
        d = read(f"{f}-memory.json.gz")
        m, _, frozen = memstore._from_texts(d["kinds"])
        assert not frozen and m.timeline["years"] and m.atlas["registry"], f
        assert m.upgrade_ease == {} and E.old_fort({}, m), f
        assert not m._unknown, (f, m._unknown.keys())


def test_old_config_asks_for_nothing_new():
    cfg = json.loads((FIX / "config-0.109.3.json").read_text(encoding="utf-8"))
    assert switches_off.apply(cfg) == []
    assert PLANNER_CONFIG["ruler_mode"] == "off"
    assert not [n for n in switches_off.TRIAL if PLANNER_CONFIG.get(n) is True]


def test_the_steps_are_real_switches_and_no_survival():
    names = [k for x in E.STEPS for k in x[2]]
    assert len(names) == len(set(names))
    assert [x[1] for x in E.STEPS] == sorted(x[1] for x in E.STEPS)
    assert all(PLANNER_CONFIG.get(k) is True for k in names), [k for k in names if PLANNER_CONFIG.get(k) is not True]
    assert not [k for k in names if re.match("health|muster|water|gates|seal|defence_(breach|mend|audit|sneaks)|alarm|safety", k)]


def test_one_after_another():
    m, seen = old_memory(), []
    for day in range(60):
        cfg, _ = E.ease(state(day), m, PLANNER_CONFIG)
        again, said = E.ease(state(day), m, PLANNER_CONFIG)
        assert off(again) == off(cfg) and not said, "asked twice in a cycle"
        seen.append(len(off(cfg)))
    assert seen[0] == len([k for x in E.STEPS for k in x[2]]) and seen[-1] == 0
    assert all(b <= a and a - b <= 2 for a, b in zip(seen, seen[1:]))
    began = sorted(m.upgrade_ease["began"].values())
    assert all(b - a >= E.GAP * DAY for a, b in zip(began, began[1:]))
    assert PLANNER_CONFIG["dig_crew_on"] is True, "the settings themselves are never changed"


def test_an_alarm_waits_but_not_for_ever():
    m = old_memory()
    for day in range(40):
        E.ease(state(day, alarm=True), m, PLANNER_CONFIG)
    assert not m.upgrade_ease["began"]
    for day in range(40, 150):
        cfg, _ = E.ease(state(day, alarm=True), m, PLANNER_CONFIG)
    assert not off(cfg)


def test_young_forts_and_copies_have_all_at_once():
    m = Memory()
    cfg, said = E.ease(state(0, pop=7), m, PLANNER_CONFIG)
    assert cfg is PLANNER_CONFIG and not said
    m.timeline = {"years": [{"year": 250}]}                      # ...and stays so when it grows old
    assert not off(E.ease(state(500), m, PLANNER_CONFIG)[0])
    copy_ = state(0, run_id="scn-1")
    assert not off(E.ease(copy_, old_memory(), PLANNER_CONFIG)[0])
    assert off(E.ease(copy_, old_memory(), {**PLANNER_CONFIG, "upgrade_ease_copies_on": True})[0])
    assert not off(E.ease(state(0), old_memory(), {**PLANNER_CONFIG, "upgrade_ease_on": False})[0])


def test_an_old_fort_without_memory_is_old():
    assert off(E.ease(state(0), Memory(), PLANNER_CONFIG)[0])


def test_kept_in_the_save_and_a_later_step_eased_alone():
    m = old_memory()
    for day in range(5):
        E.ease(state(day), m, PLANNER_CONFIG)
    m2 = Memory.from_dict(json.loads(json.dumps(m.to_dict())))
    assert m2.upgrade_ease == m.upgrade_ease and m2.upgrade_ease["began"]
    m2.upgrade_ease = {"began": {x[0]: 0 for x in E.STEPS[1:]}}          # all but one known: a later release brought it
    cfg, _ = E.ease(state(300), m2, PLANNER_CONFIG)
    assert off(cfg) == set(E.STEPS[0][2])
    assert not off(E.ease(state(303), m2, PLANNER_CONFIG)[0])


def test_the_players_off_stays_off():
    m, mine = old_memory(), {**PLANNER_CONFIG, "dig_crew_on": False}
    for day in range(60):
        cfg, _ = E.ease(state(day), m, mine)
    assert cfg["dig_crew_on"] is False


FIRST = {"captain_relief": 4, "dig_crew": 6, "stores_fields": 8, "bench_crew": 12, "free_days": 20, "hall_crew": 23, "hall_work": 23,
         "mansion_begin": 28, "cavern_logging": 35, "landmark_resume": 42, "zoo_show": 45}


def replay(report, memory, days):
    return R.play(read(report), read(memory), days)


def held(out):
    bad = [r for r in out["rows"] if r["day"] < FIRST.get(r["action"]["type"], 0)]
    assert not bad, bad[:3]
    failed = [t for _, t in out["said"] if re.search(r"failed \((\w*Error|config)|Step \w+ failed", t)]
    assert not failed, failed[:3]
    trims = [(r["day"], r["action"]) for r in out["rows"] if r["action"]["type"] == "squad_trim"]
    assert not [d for d, a in trims if a.get("disband") is not None and d < 2]
    return trims


def test_fort_b_with_the_new_bridges_report():
    out = replay("b-report-0.110.json.gz", "b-memory.json.gz", 28)
    trims = held(out)
    kinds = {r["action"]["type"] for r in out["rows"] if r["day"] == 0}
    assert {"well_safety", "arrivals_set", "fight_watch", "seal_keep", "defence_switch"} <= kinds, "what guards works at once"
    assert {"dig_crew", "stores_fields", "hall_crew"} <= {r["action"]["type"] for r in out["rows"]}
    whole = [d for d, a in trims if a.get("disband") == 201]
    assert whole == [2], "ten workers come home before the crews ask for hands"


def test_the_other_forts_first_two_weeks():
    for f in "acf":
        out = replay(f"{f}-report.json.gz", f"{f}-memory.json.gz", 14)
        trims = held(out)
        for d in range(8):
            week = sum(a.get("count") or 0 for t, a in trims if d <= t < d + 7 and a.get("disband") is None)
            assert week <= PLANNER_CONFIG["gear_afford_week"], (f, d, trims)
        drafts = [r for r in out["rows"] if r["action"]["type"] in ("make_squad", "squad_fill")]
        assert not drafts, (f, drafts[:2])


if __name__ == "__main__":
    done, bad = 0, 0
    for n, t in sorted(globals().items()):
        if n.startswith("test_") and callable(t):
            try:
                t()
                done += 1
                print("ok", n)
            except Exception as e:  # noqa: BLE001
                bad += 1
                print(f"[FAIL] {n}: {type(e).__name__} {str(e)[:600]}")
    print(f"{done} passed, {bad} failed")
    sys.exit(1 if bad else 0)
