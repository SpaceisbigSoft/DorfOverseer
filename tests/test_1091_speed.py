"""(0.109.1) Speed over a long run: the early planned restart (brain/fresh_early.py),
the copy of the save at a restart (brain/restart_backup.py), a meeting's
screens answered seconds apart, the logs' caps, the memory's trim.

    python tests/test_1091_speed.py
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
from harness import make_test, finish  # noqa: E402
sys.path.insert(0, str(ROOT / "brain"))

TMP = Path(tempfile.mkdtemp())
LOGS = TMP / "logs"
LOGS.mkdir()
os.environ["DFAI_LOG_DIR"] = str(LOGS)
os.environ.pop("DFAI_PIN", None)

import dfhack  # noqa: E402
dfhack.CONFIG_PATH = TMP / "config.json"
dfhack.CONFIG_PATH.write_text('{"dfhack_port": 5000}', encoding="utf-8")
import backup  # noqa: E402
import fresh_early  # noqa: E402
import fresh_start as fs  # noqa: E402
import keeper  # noqa: E402
import memory_trim  # noqa: E402
import overseer  # noqa: E402
import overseer_loop  # noqa: E402
import perf  # noqa: E402
import pin  # noqa: E402
import planner_meetings  # noqa: E402
import restart_backup  # noqa: E402
from planner import Memory  # noqa: E402

H, M = 3600.0, 60.0
pin.PIN_FILE = LOGS / "keeper-pin.json"
pin.LAST_FORT = LOGS / "last-fort.json"
fs.PC_DIR = TMP / "pc"
backup.BACKUP_DIR = TMP / "backups"
backup.STATE = backup.BACKUP_DIR / "last.json"


def _reset():
    fs._LIVE.clear()
    fs._FPS.clear()
    fs._WRITTEN.update(at=float("-inf"), text="")
    fs.calm_file().unlink(missing_ok=True)
    for f in fs.PC_DIR.glob("*"):
        f.unlink()


test = make_test(before=_reset)


# --- the early restart ----------------------------------------------------------

class RV:
    def __init__(self, at):
        self.world_since = at
        self.loading = self.wrong_load = self.title_since = self.down_since = None
        self.planned = False


def minute(f, t, fps, why=(), threat=False):
    """A minute of one fort's play: the overseer's word, the keeper's chore, the keeper's check."""
    fs._FPS.clear()
    fs._WRITTEN.update(at=float("-inf"), text="")
    fs.note_status({"in_fort": True, "paused": False, "saving": False, "fps": fps}, now=t)
    fs._LIVE.update(cycle_at=t, why=list(why), threat=threat)
    fs._write(t, force=True)
    f.publish_state(t)
    return f.check(t)


def play(f, start, minutes, fps, **kw):
    """-> the minute the restart was asked for, or None."""
    for i in range(minutes):
        if minute(f, start + i * M, fps(i) if callable(fps) else fps, **kw):
            return i
    return None


def fort(port=5005, me="F", out=None, cfg=None, at=0.0):
    return fs.FreshStart((out if out is not None else []).append, RV(at), cfg=cfg or {}, port=port, me=me)


@test("early: slowed to 70 of its own 100 for half an hour, two hours after the load, calm: restarted before its time")
def _():
    f = fort()
    got = play(f, 0, 240, lambda i: 100 if i < 95 else 70)
    assert got is not None and 120 <= got <= 126, got
    # the time itself: 3 h and this port's hour later
    assert fort().due_at() == 4 * H
    # the switch off, or loaded for less than two hours: it waits for its time
    assert play(fort(cfg={"fresh_start_early_on": False}), 0, 239, lambda i: 100 if i < 65 else 60) is None
    assert play(fort(), 0, 119, lambda i: 100 if i < 65 else 60) is None


@test("early: a game slow from its first hour on, a short dip, or one over by now: no early restart")
def _():
    assert play(fort(), 0, 239, 60) is None                                              # slow by nature
    assert play(fort(), 0, 239, lambda i: 60 if 130 <= i < 142 else 100) is None         # 12 minutes
    assert play(fort(), 0, 239, lambda i: 60 if 80 <= i < 112 else 100) is None          # over at the two hours
    assert play(fort(), 0, 239, lambda i: 300 if i < 60 else 120) is None                # fast enough still


@test("early: never in an alarm or a fight, however long, nor said each time; the usual wait is not begun by it")
def _():
    out = []
    f = fort(out=out)
    assert play(f, 0, 235, lambda i: 100 if i < 65 else 60, why=["the civilian alarm is up"]) is None
    assert f.due_since is None and not out, out


@test("early: the other forts slow with it: the PC's slump, no restart; one of them at its usual speed: this game's own")
def _():
    out = []
    f = fort(out=out)
    drop = lambda i: 100 if i < 95 else 60
    for i in range(200):
        fs.publish("A", None, None, i * M, pace=[1.0, 1.0] if i < 95 else [0.6, 0.7])
        fs.publish("B", None, None, i * M)                         # an older keeper: doesn't say
        assert minute(f, i * M, drop(i)) is None, i
    assert len([x for x in out if "likely the PC" in x]) == 2, out  # once an hour
    fs.publish("C", None, None, 200 * M, pace=[0.97, 0.92])
    assert minute(f, 200 * M, 60)
    # a word gone old is no witness
    g = fort(me="G")
    fs.publish("F", None, None, 200 * M)
    fs.publish("C", None, None, 100 * M, pace=[1, 1])
    assert play(g, 0, 199, lambda i: 100) is None
    g.pace.window.clear()
    assert fresh_early.pc_wide([None]) and fresh_early.pc_wide([[0.99, 0.6]]) and not fresh_early.pc_wide([])


# the FPS of the four forts every 10 minutes, 24 Dec (logs/soak.jsonl), from each game's load
NIGHT = {
    "F": (5005, 2 * 60 + 27, [100, 99, 100, 100, 100, 100, 99, 100, 100, 96, 95, 97, 92, 87, 89, 63, 67, 80, 77, 69, 73, 72, 37]),
    "A": (5000, 2 * 60 + 27, [100, 100, 99, 100, 100, 100, 100, 100, 100, 100, 94, 92, 90, 88, 80, 77, 83, 79, 66]),
    "B": (5001, 2 * 60 + 27, [99, 99, 99, 100, 99, 99, 100, 99, 99, 92, 96, 92, 96, 87, 80, 77, 78, 77, 79, 74]),
    "C": (5002, 2 * 60 + 27, [100, 100, 99, 99, 100, 99, 100, 99, 99, 99, 98, 98, 99, 98, 98, 97, 95, 97, 96, 99, 91]),
}
SLUMP = {                                    # 11:04 to 11:34, all four; F loaded at 11:01, its last game's usual FPS 99
    "A": (5000, 8 * 60 + 44, [98, 98, 99, 95, 96, 79, 73, 92, 95, 93, 91, 93, 95, 68, 60, 61, 60]),
    "B": (5001, 9 * 60 + 15, [95, 96, 94, 94, 96, 98, 96, 92, 96, 95, 66, 60, 59, 60]),
    "C": (5002, 9 * 60 + 45, [98, 98, 73, 48, 95, 99, 65, 48, 57, 63, 63, 63]),
    "F": (5005, 11 * 60 + 1, [71, 58, 58, 58]),
}


def replay(games, until, carry=None):
    said, forts, out = {}, {}, {}
    for me, (port, at, _s) in games.items():
        out[me] = []
        forts[me] = fort(port, me, out[me], at=at * M)
        forts[me].pace.carry((carry or {}).get(me))
    for t in range(min(g[1] for g in games.values()), until):
        for me, (_p, at, series) in games.items():
            i = (t - at) // 10
            if t >= at and i < len(series) and me not in said:
                if minute(forts[me], t * M, series[i]):
                    said[me] = f"{t // 60:02d}:{t % 60:02d}"
                    fs.publish(me, None, None, t * M)               # done at once: the turns are tested elsewhere
    return said, out


@test("the night of 24 Dec replayed: F goes at 05:0x-05:3x (it went at 07:54), C, at full speed, not; the 11:04 slump: none")
def _():
    said, _out = replay(NIGHT, 5 * 60 + 40)
    print("    early:", said)
    assert "05:00" <= said.get("F", "") <= "05:35", said
    assert "C" not in said or said["C"] >= "05:27", said
    said, _out = replay(SLUMP, 11 * 60 + 40, {"F": 99})
    assert said == {}, said


@test("the restart hands this game's usual FPS on; a game loaded in a slump is not taken for a fort at full speed")
def _():
    p = fresh_early.Pace({})
    p.carry(99)
    for i in range(20):
        p.note(i * M, 0.0, {"fps": 58, "fps_at": i * M})
    assert p.share(20 * M) == [0.59, 0.59], p.share(20 * M)
    src = (ROOT / "brain" / "keeper.py").read_text(encoding="utf-8")
    assert '"fps_usual": fs.pace.base()' in src and 'fs.pace.carry((mark or {}).get("fps_usual"))' in src


@test("calm.json: the FPS is the last minute's median, only while time runs; it doesn't make the file written each poll")
def _():
    t = 1000.0
    for i, fps in enumerate((90, 10, 92, 91)):
        fs.note_status({"in_fort": True, "fps": fps}, now=t + i)
    assert fs._LIVE["fps"] == 91 and fs._LIVE["fps_at"] == t + 3
    assert json.loads(fs.calm_file().read_text())["fps"] == 90, "written once"
    fs.note_status({"in_fort": True, "fps": 5, "meeting": True}, now=t + 5)
    assert fs._LIVE["fps_at"] == t + 3


# --- the copy at a restart --------------------------------------------------------

def save_folder(name="autosave 1", fill=b"s"):
    d = TMP / "save" / name
    d.mkdir(parents=True, exist_ok=True)
    (d / "world.sav").write_bytes(fill * 5000)
    (d / "unit-1.dat").write_bytes(b"u" * 100)
    return d


def pinned():
    pin.PIN_FILE.write_text(json.dumps({"world": "W", "site": "7", "save_dir": "autosave 1", "run": "r1"}))
    import shutil
    shutil.rmtree(backup.BACKUP_DIR, ignore_errors=True)


@test("restart copy: the whole save, marked, found by the reviver's restore; the last five stay, the day's copies untouched")
def _():
    pinned()
    src, day = save_folder(), time.time() - 30 * 86400
    # the day's copy, made before
    daily = backup.BACKUP_DIR / "autosave 1" / "2026-01-02 0248"
    daily.mkdir(parents=True)
    (daily / "world.sav").write_bytes(b"d" * 10)
    backup._write_fort_mark(daily, {"world": "W", "site_id": 7, "fort_run": "r1"}, "autosave 1", 5.0)
    for i in range(7):
        line = restart_backup.take(src, now=day + i * 3 * H, cfg={})
        assert line.startswith("a copy of the save (autosave 1"), line
    ours = backup.copies_of("W", "7", None, run="r1")
    kept = [c for c in ours if restart_backup.is_restart(c)]
    assert len(kept) == 5 and daily in ours, ours
    assert (kept[0] / "world.sav").read_bytes() == (src / "world.sav").read_bytes()
    assert not backup.STATE.exists(), "the day's own clock is not touched (the run check comes with it)"
    # the day's retention neither counts nor removes them
    n = backup.prune(backup.BACKUP_DIR / "autosave 1", {"world": "W", "site_id": 7, "fort_run": "r1"}, "autosave 1", time.time())
    assert n == 1 and len([c for c in backup.copies_of("W", "7", None, run="r1") if restart_backup.is_restart(c)]) == 5


@test("restart copy: the reviver's restore finds it, also when the pin's run id is missing or the last run's")
def _():
    import revive
    df = TMP / "DF"
    (df / "save").mkdir(parents=True, exist_ok=True)
    src, real = save_folder(), revive.save_root
    revive.save_root = lambda *a, **k: df / "save"
    try:
        for i, (pin_run, last) in enumerate(((None, "r2"), ("r1", "r2"), ("r2", "r2"), ("r2", None), (None, None))):
            pinned()
            p = {"world": "W", "site": "7", "save_dir": "autosave 1", "df_path": str(df)}
            pin.PIN_FILE.write_text(json.dumps(dict(p, run=pin_run) if pin_run else p))
            pin.LAST_FORT.write_text(json.dumps({"world": "W", "fort": "autosave 1#7", "save_dir": "autosave 1",
                                                 "df_path": str(df), **({"run": last} if last else {})}))
            line = restart_backup.take(src, now=time.time() - (i + 1) * 86400, cfg={})
            assert line and "the last 1 restarts' kept" in line, (pin_run, last, line)
            name = revive.restore_from_backup()
            assert name and (df / "save" / name / "world.sav").read_bytes() == (src / "world.sav").read_bytes(), \
                (pin_run, last, name)
    finally:
        revive.save_root = real
        pin.LAST_FORT.unlink(missing_ok=True)


@test("restart copy: a damaged save, a full disk, one written to meanwhile: no copy, said; off or unpinned: nothing")
def _():
    pinned()
    src = save_folder()
    free, copytree = restart_backup._free, restart_backup.shutil.copytree
    try:
        restart_backup._free = lambda p: 5_000_000_000
        assert "under 5 GB free" in restart_backup.take(src, cfg={})
        restart_backup._free = free if free(TMP) > 6_000_000_000 else (lambda p: 10 ** 12)

        def torn(a, b, **k):
            copytree(a, b, **k)
            (Path(a) / "world.sav").write_bytes(b"n" * 6000)
            os.utime(Path(a) / "world.sav", (time.time() + 9, time.time() + 9))
        restart_backup.shutil.copytree = torn
        assert "changed while it was copied" in restart_backup.take(src, cfg={})
    finally:
        restart_backup._free, restart_backup.shutil.copytree = free, copytree
    assert not list(backup.BACKUP_DIR.glob("*/*")), list(backup.BACKUP_DIR.glob("*/*"))
    (src / "world.sav").write_bytes(b"")
    assert "no copy of the save 'autosave 1'" in restart_backup.take(src, cfg={})
    save_folder()
    assert restart_backup.take(src, cfg={"restart_backup_on": False}) is None
    pin.PIN_FILE.unlink()
    assert restart_backup.take(src, cfg={}) is None


@test("restart copy: the keeper makes it once the game is closed, before the reopening's clock starts")
def _():
    steps = []
    f = fort(5000, "A", at=time.time() - 4 * H)
    f.rv._dfhack = lambda: SimpleNamespace(run=lambda *a: "ok")
    keeper.EXTRAS.update(fresh=f, reviver=f.rv)
    keeper.FRESH_HOOKS.update(wait_saved=lambda asked: "autosave 1", close=lambda r, log: steps.append("closed") or True)
    keeper.FRESH_HOOKS["backup"] = lambda folder: steps.append(folder) or "a copy"
    try:
        assert keeper.do_fresh_start({"hours": 4.0, "how": "calm"})
    finally:
        keeper.FRESH_HOOKS.update(wait_saved=None, close=None, backup=None)
        keeper.EXTRAS.pop("fresh"), keeper.EXTRAS.pop("reviver")
    assert steps == ["closed", "autosave 1"], steps


# --- the meeting --------------------------------------------------------------------

class Stop(BaseException):
    pass


def meeting_run(answers, seconds=400, **cfg):
    """The loop at a meeting screen, time standing still. -> [(second, action type)]"""
    clock, acts, answers = {"t": 1000.0}, [], list(answers)

    class Game:
        def handshake(self):
            return {"bridge_version": "x", "dfhack_version": "y"}

        def status(self):
            return {"in_fort": True, "paused": False, "meeting": bool(answers) or None, "decisions": {}, "fps": 100,
                    "date": {"year": 250, "tick": 5000, "day": 5}}

        def act(self, a):
            acts.append((round(clock["t"] - 1000), a["type"]))
            if a["type"] == "answer_meeting":
                r = answers[0]
                if r.get("ok") or r.get("once"):
                    answers.pop(0)
                if r.get("raise"):
                    raise overseer_loop.BridgeError("Yes was pressed (key) and nothing changed")
                return r
            return {"ok": True}

    def sleep(s):
        clock["t"] += s
        if clock["t"] > 1000 + seconds:
            raise Stop()

    old = {k: getattr(overseer, k) for k in ("Bridge", "say", "one_cycle", "heartbeat", "journal", "write_soak")}
    real_time, conf = overseer_loop.time, dict(planner_meetings.PLANNER_CONFIG)
    planner_meetings.PLANNER_CONFIG.update(cfg)
    overseer.Bridge = Game
    for k in ("say", "one_cycle", "heartbeat", "journal", "write_soak"):
        setattr(overseer, k, lambda *a, **k: None)
    overseer_loop.time = SimpleNamespace(monotonic=lambda: clock["t"], time=lambda: clock["t"], sleep=sleep)
    try:
        overseer_loop._run(SimpleNamespace(autopilot=True, ai=False, once=False, unattended=True, save_seasons=False))
    except Stop:
        pass
    finally:
        overseer_loop.time = real_time
        planner_meetings.PLANNER_CONFIG.clear()
        planner_meetings.PLANNER_CONFIG.update(conf)
        for k, v in old.items():
            setattr(overseer, k, v)
    return [x for x in acts if "meeting" in x[1]]


YES = {"ok": True, "pressed": "Yes"}


@test("meeting: five screens answered in under half a minute (it was 140 s); the switch off: the old pace")
def _():
    got = meeting_run([YES] * 5)
    assert len(got) == 5 and 3 <= got[0][0] <= 5 and got[-1][0] <= 25, got
    assert all(b[0] - a[0] >= 3 for a, b in zip(got, got[1:])), got
    old = meeting_run([YES] * 5, meeting_fast_on=False)
    assert old[0][0] == 20 and old[-1][0] >= 140, old


DEAD = {"raise": True}


@test("meeting: a press that changes nothing gets one more try 30 s on; it goes through: the meeting goes on")
def _():
    for dead in (dict(DEAD, once=True), {"ok": False, "pressed": "Yes", "error": "nothing changed", "once": True}):
        got = meeting_run([dead] + [YES] * 5, seconds=200)
        assert [k for _t, k in got] == ["answer_meeting"] * 6, got
        assert 30 <= got[1][0] - got[0][0] <= 32 and got[-1][0] <= 60, got


@test("meeting: dead twice in one meeting: no more presses, left at two minutes; the switch off: dead at the first")
def _():
    for answers in ([DEAD], [YES, DEAD], [dict(DEAD, once=True), YES, DEAD]):
        got = meeting_run(answers, seconds=200)
        n = {1: 2, 2: 3, 3: 3}[len(answers)]
        assert [k for _t, k in got] == ["answer_meeting"] * n + ["close_meeting"], (answers, got)
        assert 120 <= got[-1][0] <= 124, got
    got = meeting_run([DEAD], seconds=200, meeting_fast_on=False)
    assert [k for _t, k in got] == ["answer_meeting", "close_meeting"], got


@test("meeting: a topic left to the player is not asked every 3 s")
def _():
    got = meeting_run([{"ok": False, "left_to_player": True, "error": "4 topics are open"}], seconds=118)
    assert len(got) == 4 and all(b[0] - a[0] >= 30 for a, b in zip(got, got[1:])), got


@test("meeting: short of everything, food and drink are still asked of the liaison; never more than the bridge's 20")
def _():
    import planner_industry
    import planner_world as W
    keys = [k for k in W.WISH_CATEGORIES if k not in ("FOOD", "DRINK")] + ["FOOD", "DRINK"]
    old, more = planner_industry.trade_wants, dict(W.WISH_CATEGORIES)
    try:
        planner_industry.trade_wants = lambda *a, **k: [{"key": x} for x in keys]
        got = W.meeting_wishes({}, {})
        assert got[:3] == ["Meat", "Cheese", "Drinks"] and len(got) == len(set(got)) and {"Leather", "Wood", "Glass"} <= set(got), got
        W.WISH_CATEGORIES.update({f"X{i}": (f"Cat{chr(65 + i)}",) for i in range(20)})
        keys[:0] = [f"X{i}" for i in range(20)]
        got = W.meeting_wishes({}, {})
        assert len(got) == 20 and got[:3] == ["Meat", "Cheese", "Drinks"], got
    finally:
        planner_industry.trade_wants = old
        W.WISH_CATEGORIES.clear()
        W.WISH_CATEGORIES.update(more)


# --- the logs and the memory ------------------------------------------------------

@test("logs: perf.jsonl's one file and bridge.log's copies each hold a day (230 rows of 500 bytes an hour; 2 MB in 20 min)")
def _():
    assert perf.PERF_MAX_BYTES >= 24 * 230 * 500 * 1.3
    src = (ROOT / "brain" / "bridge.py").read_text(encoding="utf-8")
    assert "backupCount=70" in src and "maxBytes=2_000_000" in src


@test("memory: settled entries of the loop books dropped; what a rule still reads stays")
def _():
    D, now = 1200, 100_000_000
    m = Memory()
    k = lambda rule, **a: rule + ":" + json.dumps(a, sort_keys=True)
    old = now - 40 * D
    m.action_log = {k("arms", type="work_order", recipe="bone_bolts"): [old] * 5,
                    k("alarm_watch", type="alarm_watch", ids=[1]): [old],
                    k("arms", type="work_order", recipe="bolts"): [old, now - 27 * D],
                    k("rooms", type="start_project"): [old, old],               # a project a month is a loop: a year counts
                    k("bags", type="work_order"): [old],
                    k("alerts", type="dismiss_alerts"): [old],
                    k("fortify_post", type="fortify_post"): [old] * 40,
                    "odd key": [old]}
    m.order_loop = {"approved": now, "misses": {"new|": {"tick": now - 100 * D, "n": 1}, "old|": {"tick": now - 113 * D, "n": 1}}}
    assert memory_trim.trim(m, now, {"memory_trim_on": False}) == 0 and len(m.action_log) == 8
    assert memory_trim.trim(m, now, {}) == 4
    assert {x.split(":")[0] for x in m.action_log} == {"arms", "rooms", "bags", "alerts", "fortify_post"}, m.action_log
    assert list(m.order_loop["misses"]) == ["new|"] and m.order_loop["approved"] == now
    m.action_log, m.order_loop = None, []                                # an odd save
    assert memory_trim.trim(m, now, {}) == 0


@test("memory: note_cycle trims it each cycle")
def _():
    from planner import note_cycle
    m = Memory()
    s = {"date": {"year": 250, "tick": 300000}}
    from planner import abs_tick
    m.action_log = {'x:{"type": "work_order"}': [abs_tick(s) - 40 * 1200]}
    notes = note_cycle(s, m)
    assert m.action_log == {} and not [n for n in notes if "trim" in n], (m.action_log, notes)


if __name__ == "__main__":
    finish()
