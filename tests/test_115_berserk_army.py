"""(0.115 berserk) Fort F's "berserk dwarf who still lives" (last report of the night of 24 Dec) is Deler Bimdolush, a
werellama walled in for the full moon: no mad dwarf. The one who did go berserk there (Tulon, 23 Felsite 252) was killed the
same day. Shut in, Deler holds nothing still any more; and one enemy about for weeks no longer keeps the army whole."""
import copy
import gzip
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ["DFAI_LOG_DIR"] = tempfile.mkdtemp(prefix="dfai-test-")
os.environ["DFAI_STRATEGIST_SHADOW"] = "0"
sys.path[:0] = [str(ROOT / "brain"), str(ROOT / "tools")]

import features  # noqa: E402
import fresh_start  # noqa: E402
import planner_squad_trim as T  # noqa: E402
import planner_war_hold as W  # noqa: E402
import thinking  # noqa: E402
import upgrade_replay as R  # noqa: E402
from planner_core import PLANNER_CONFIG as CFG, Memory, Proposal, abs_tick  # noqa: E402
from planner_military_weres import loose_berserk  # noqa: E402

FIX = ROOT / "tests" / "fixtures" / "f114_upgrade"
features.load()
DAY, DELER = 1200, 17324


def read(name):
    return json.loads(gzip.decompress((FIX / name).read_bytes()).decode("utf-8"))


F, F_MEM = read("f-report.json.gz"), read("f-memory.json.gz")


def fort(day=0, sealed=True, **row):
    s = copy.deepcopy(F)
    s["date"]["tick"] = day * DAY
    if not sealed:
        s["threats"]["were"]["list"][0]["sealed"] = False
    if row:
        s["others_on_map"]["threats"] = _rows(s) + [row]
    return s


def _rows(s):
    return list(s["others_on_map"].get("threats") or [])


GOBLIN = {"id": 900001, "name": "Snodub, Goblin Bowman", "invader": True, "can_reach_dwarves": False,
          "distance_to_nearest_dwarf": 60}


def weeks(m, rows, first=0, last=30):
    """The enemies about each day; the last report."""
    for d in range(first, last + 1):
        s = fort(d)
        s["others_on_map"]["threats"] = _rows(s) + copy.deepcopy(rows)
        T.note_stood(s, m, CFG)
    return s


def hold(s, m):
    return T.hold_why(s, m, CFG, {"real": 5}, False, False)


def test_who_he_is():
    rows = F["hazards"]["berserk"]
    assert [(r["id"], r["changed"]) for r in rows] == [(DELER, True)]
    w = F["threats"]["were"]["list"][0]
    assert w["id"] == DELER and w["sealed"] and w["locked"] and w["cell_kind"] == "vault"
    assert F["tantrums"]["berserk"] == 0 and not loose_berserk(F)


def test_walled_in_he_holds_nothing():
    assert W.army_danger(fort(), Memory(), CFG) == ""
    said = str(fresh_start.calm_verdict(fort(), Memory())) + str(thinking.danger(fort()))
    assert "berserk" not in said and "werebeast" not in said, said


def test_loose_he_holds_and_is_named_right():
    s = fort(sealed=False)
    assert "werebeast" in W.army_danger(s, Memory(), CFG)
    assert "werebeast" in T.hold_why(s, Memory(), CFG, {}, False, True)
    s["hazards"]["berserk"] = [{"id": 17001, "name": "Urist"}]
    assert W.army_danger(s, Memory(), CFG) == "a dwarf is berserk"
    assert "is berserk" in T.hold_why(s, Memory(), CFG, {}, False, True)


def test_f_replayed_sends_soldiers_home():
    out = R.play(copy.deepcopy(F), copy.deepcopy(F_MEM), 9)
    trims = [r for r in out["rows"] if r["rule"] == "squad_trim"]
    assert sum(r["action"]["count"] for r in trims) >= 10, trims
    assert not [x for _, x in out["said"] if "is berserk" in str(x)]
    assert not [a for _, a in out["sent"] if a.get("type") == "squad_orders" and DELER in (a.get("kill") or a.get("targets") or [])]


def test_a_real_one_in_f_is_hunted():
    s = copy.deepcopy(F)
    mad = next(u for u in s["dwarves"]["units"] if u.get("id") != DELER) if isinstance(s["dwarves"].get("units"), list) else {"id": 17001}
    s["hazards"]["berserk"].append({"id": mad["id"], "name": "Urist"})
    out = R.play(s, copy.deepcopy(F_MEM), 1)
    sent = [a for _, a in out["sent"] if "squad" in str(a.get("type")) and str(mad["id"]) in json.dumps(a)]
    assert sent and not [r for r in out["rows"] if r["rule"] == "squad_trim"], (sent, out["said"][:5])
    assert not [a for a in sent if str(DELER) in json.dumps(a)]


def test_one_nobody_can_reach_holds_for_weeks_not_for_ever():
    m = Memory()
    assert "threat" in hold(weeks(m, [GOBLIN], 0, 27), m)
    s = weeks(m, [GOBLIN], 28, 28)
    assert T.stood_long(s, m, CFG) and hold(s, m) is None
    assert "threat" in T.hold_why(s, m, dict(CFG, trim_stood_on=False), {"real": 5}, False, False)
    # out of sight a day: the same one still; gone a week: a new wait
    assert T.stood_long(weeks(m, [GOBLIN], 30, 30), m, CFG)
    assert not T.stood_long(weeks(m, [GOBLIN], 40, 40), m, CFG)


def test_a_newcomer_and_a_siege_hold_at_once():
    m = Memory()
    weeks(m, [GOBLIN])
    s = weeks(m, [GOBLIN, dict(GOBLIN, id=900002)], 31, 31)
    assert "threat" in hold(s, m)
    m = Memory()
    s = weeks(m, [dict(GOBLIN, id=900001 + i) for i in range(4)], 0, 40)
    assert "threat" in hold(s, m), "four invaders are a siege"


def test_a_fight_still_holds():
    m = Memory()
    s = weeks(m, [GOBLIN])
    m.fight = {"tick": abs_tick(s)}
    assert "fight" in hold(s, m)


def test_the_filter_lets_the_trim_go_and_no_swap():
    m, near = Memory(), dict(GOBLIN, can_reach_dwarves=True)
    ps = [Proposal("squad_trim", {"type": "squad_trim", "count": 2}, "x", 5),
          Proposal("soldier_swap", {"type": "squad_swap", "unit_id": 1}, "x", 5)]
    s = weeks(m, [near], 0, 5)
    s["others_on_map"]["threats_that_can_reach_dwarves"] = 1
    assert W.army_danger(s, m, CFG)
    assert W.war_hold_filter(s, m, CFG, list(ps), []) == []
    s = weeks(m, [near], 6, 30)
    s["others_on_map"]["threats_that_can_reach_dwarves"] = 1
    assert [p.rule for p in W.war_hold_filter(s, m, CFG, list(ps), [])] == ["squad_trim"]


def test_kept_in_the_save_and_an_older_save():
    m = Memory()
    s = weeks(m, [GOBLIN])
    m2 = Memory.from_dict(json.loads(json.dumps(m.to_dict())))
    assert T.stood_long(s, m2, CFG)
    T.note_stood(fort(3), m2, CFG)                     # an older save loaded: nothing from its future
    assert not m2.ext["gear"].get("stood")
    weeks(m2, [dict(GOBLIN, id=i) for i in range(60)], 4, 4)
    assert list(m2.ext["gear"]["stood"]) == ["host"]


if __name__ == "__main__":
    done = bad = 0
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            try:
                f()
                done += 1
                print("ok  ", n)
            except Exception as e:  # noqa: BLE001
                bad += 1
                print("FAIL", n, type(e).__name__, str(e)[:500])
    print(f"{done} passed, {bad} failed")
    sys.exit(1 if bad else 0)
