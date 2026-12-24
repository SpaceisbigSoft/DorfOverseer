import json
import multiprocessing
import os
import sys
import traceback
from datetime import datetime
from pathlib import Path
from queue import Empty
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "brain"))

import ruler_purse as purse


START = int(datetime(2025, 1, 15, 12).timestamp())
MIDNIGHT = int(datetime(2025, 1, 16).timestamp())
HOUR = 3600
DAY = 86400
DEFAULT_ROOM = 225_000


def _paths(directory):
    primary = Path(directory) / purse.BOOK_NAME
    return (primary, primary.with_suffix(primary.suffix + ".bak"),
            primary.with_suffix(primary.suffix + ".bad"), primary.with_suffix(primary.suffix + ".lock"))


def _read_book(directory):
    return json.loads(_paths(directory)[0].read_text(encoding="utf-8"))


def _ask(directory, amount=10, now_s=START, fort="Copper", kind="council", cfg=None):
    return purse.ask(directory, fort, kind, amount, now_s, cfg)


def _ticket(answer):
    assert set(answer) == {"ok", "ticket", "why"}, answer
    assert answer["ok"] is True and isinstance(answer["ticket"], str) and answer["ticket"], answer
    assert answer["why"] == "", answer
    return answer["ticket"]


def _refused(answer):
    assert set(answer) == {"ok", "ticket", "why"}, answer
    assert answer["ok"] is False and answer["ticket"] is None, answer
    assert isinstance(answer["why"], str) and answer["why"], answer


def _snapshot(used=0, forts=None, kinds=None, calls=0, left=DEFAULT_ROOM, blocked_until_s=0):
    return {"used": used, "by_fort": forts or {}, "by_kind": kinds or {}, "calls": calls,
            "left": left, "blocked_until_s": blocked_until_s}


def _race_worker(directory, number, barrier, answers):
    barrier.wait(timeout=30)
    answers.put((number, _ask(directory, 20, fort=f"Fort {number}")))


def _die_in_flight(directory, sender):
    sender.send(_ask(directory, 31, fort="Lost", kind="founding"))
    sender.close()
    os._exit(23)


def _hold_lock(path, sender, stop):
    with purse._lock(Path(path)):
        sender.send(True)
        sender.close()
        stop.wait(60)


def _stop(process):
    if process.is_alive():
        process.terminate()
    process.join(10)
    if process.is_alive():
        process.kill()
        process.join(10)
    assert not process.is_alive()
    process.close()


def test_default_budget_reservation_and_release():
    with TemporaryDirectory() as directory:
        assert purse.today(directory, START) == _snapshot()
        _refused(_ask(directory, DEFAULT_ROOM + 1))
        ticket = _ticket(_ask(directory, DEFAULT_ROOM))
        assert purse.today(directory, START) == _snapshot(left=0)
        _refused(_ask(directory, fort="Iron", kind="founding"))
        purse.release(directory, "unknown ticket")
        _refused(_ask(directory))
        assert purse.release(directory, ticket) is None
        purse.release(directory, ticket)
        purse.done(directory, ticket, 500, START, "limit")
        assert purse.today(directory, START) == _snapshot()
        replacement = _ticket(_ask(directory, DEFAULT_ROOM))
        assert replacement != ticket
        purse.release(directory, ticket)
        _refused(_ask(directory))
        purse.release(directory, replacement)


def test_share_cap_other_callers_and_actual_above_reservation():
    with TemporaryDirectory() as directory:
        cfg = {"pc_token_cap": 100, "ruler_day_share": 0.58, "used_elsewhere": 1.25}
        _refused(_ask(directory, 57, cfg=cfg))
        assert purse.today(directory, START)["left"] == 56
        ticket = _ticket(_ask(directory, 56, cfg=cfg))
        purse.done(directory, ticket, 40, START, "ok")
        assert purse.today(directory, START)["left"] == 16

        ticket = _ticket(_ask(directory, 16, cfg=cfg))
        purse.done(directory, ticket, 18, START, "ok")
        assert purse.today(directory, START) == _snapshot(58, {"Copper": 58}, {"council": 58}, 2, 0)
        _refused(_ask(directory, 1, cfg=cfg))
        assert purse.today(directory, MIDNIGHT) == _snapshot(left=58)
        _refused(_ask(directory, 1, MIDNIGHT, cfg={"pc_token_cap": 0}))
        _refused(_ask(directory, 1, MIDNIGHT, cfg={"ruler_day_share": 0}))
        _refused(_ask(directory, 1, MIDNIGHT, cfg={"used_elsewhere": 300_000}))


def test_none_zero_measured_usage_and_done_twice():
    with TemporaryDirectory() as directory:
        first = _ticket(_ask(directory, 11))
        assert purse.done(directory, first, None, START + 1, "error") is None
        purse.done(directory, first, 99, START + 2, "overage")
        assert purse.today(directory, START + 2) == _snapshot(
            11, {"Copper": 11}, {"council": 11}, 1, DEFAULT_ROOM - 11,
        )

        second = _ticket(_ask(directory, 12, START + 3, fort="Iron", kind="founding"))
        purse.done(directory, second, 0, START + 4, "ok")
        third = _ticket(_ask(directory, 100, START + 5, fort="Copper", kind="founding"))
        purse.done(directory, third, 7, START + 6, "ok")
        assert purse.today(directory, START + 6) == _snapshot(
            30, {"Copper": 18, "Iron": 12}, {"council": 11, "founding": 19}, 3, DEFAULT_ROOM - 30,
        )


def test_six_processes_racing_for_one_flight():
    ctx = multiprocessing.get_context("spawn")
    with TemporaryDirectory() as directory:
        barrier = ctx.Barrier(6)
        answers = ctx.Queue()
        workers = []
        try:
            for number in range(6):
                worker = ctx.Process(target=_race_worker, args=(directory, number, barrier, answers))
                worker.start()
                workers.append(worker)
            try:
                results = [answers.get(timeout=30) for _ in workers]
            except Empty as error:
                raise AssertionError("a purse worker did not return an answer") from error
            for worker in workers:
                worker.join(10)
                assert worker.exitcode == 0
            assert {number for number, _ in results} == set(range(6))
            winners = [(number, answer) for number, answer in results if answer["ok"]]
            assert len(winners) == 1, results
            for _, answer in results:
                if not answer["ok"]:
                    _refused(answer)
                    assert answer["why"] == "call in flight"
            winner, answer = winners[0]
            assert purse.today(directory, START) == _snapshot(left=DEFAULT_ROOM - 20)
            purse.done(directory, _ticket(answer), 21, START + 1, "ok")
            assert purse.today(directory, START + 1) == _snapshot(
                21, {f"Fort {winner}": 21}, {"council": 21}, 1, DEFAULT_ROOM - 21,
            )
        finally:
            for worker in workers:
                _stop(worker)
            answers.close()
            answers.join_thread()


def test_process_dies_in_flight_and_default_expiry_charges_once():
    ctx = multiprocessing.get_context("spawn")
    with TemporaryDirectory() as directory:
        receiver, sender = ctx.Pipe(duplex=False)
        worker = ctx.Process(target=_die_in_flight, args=(directory, sender))
        worker.start()
        sender.close()
        try:
            assert receiver.poll(30)
            lost = _ticket(receiver.recv())
            worker.join(10)
            assert worker.exitcode == 23
            _refused(_ask(directory, now_s=START + 600, fort="Iron"))
            next_ticket = _ticket(_ask(directory, 9, START + 601, fort="Iron"))
            purse.done(directory, lost, 200, START + 602, "overage")
            assert purse.today(directory, START + 602) == _snapshot(
                31, {"Lost": 31}, {"founding": 31}, 1, DEFAULT_ROOM - 40,
            )
            purse.release(directory, next_ticket)
            assert purse.today(directory, START + 602)["left"] == DEFAULT_ROOM - 31
        finally:
            receiver.close()
            _stop(worker)


def test_custom_expiry_applies_to_late_done():
    with TemporaryDirectory() as directory:
        ticket = _ticket(_ask(directory, 17, cfg={"ruler_flight_s": 2.5}))
        assert purse.today(directory, START + 2.5) == _snapshot(left=DEFAULT_ROOM - 17)
        # Nobody has freed the flight yet: the late answer still tells the real count and the limit.
        purse.done(directory, ticket, 21, START + 2.75, "limit")
        seen = purse.today(directory, START + 3)
        assert seen["used"] == 21 and seen["blocked_until_s"] == START + 2.75 + 5 * HOUR, seen
        assert _ask(directory, now_s=START + 3)["ok"] is False
    with TemporaryDirectory() as directory:
        ticket = _ticket(_ask(directory, 17, cfg={"ruler_flight_s": 2.5}))
        assert purse.today(directory, START + 3)["used"] == 17
        purse.done(directory, ticket, 1, START + 4, "ok")
        assert purse.today(directory, START + 4)["used"] == 17


def test_stale_lock_file_keeps_live_owner_and_recovers_after_death():
    ctx = multiprocessing.get_context("spawn")
    with TemporaryDirectory() as directory:
        lock = _paths(directory)[3]
        lock.write_bytes(b"old lock from a dead process")
        os.utime(lock, (START - 7 * DAY, START - 7 * DAY))
        receiver, sender = ctx.Pipe(duplex=False)
        stop = ctx.Event()
        worker = ctx.Process(target=_hold_lock, args=(str(lock), sender, stop))
        worker.start()
        sender.close()
        try:
            assert receiver.poll(30) and receiver.recv() is True
            with patch.object(purse, "LOCK_WAIT_S", 0):
                answer = _ask(directory)
                _refused(answer)
                assert answer["why"] == "purse unavailable"
                assert purse.today(directory, START)["left"] == 0
        finally:
            receiver.close()
            _stop(worker)
        assert lock.read_bytes() == b"old lock from a dead process"       # (Windows: not readable while held)
        _ticket(_ask(directory))
        assert lock.is_file()


def test_midnight_between_ask_and_done():
    with TemporaryDirectory() as directory:
        before = MIDNIGHT - 1
        ticket = _ticket(_ask(directory, 22, before, kind="founding"))
        assert purse.today(directory, before)["left"] == DEFAULT_ROOM - 22
        assert purse.today(directory, MIDNIGHT) == _snapshot()
        answer = _ask(directory, 1, MIDNIGHT, fort="Iron")
        _refused(answer)
        assert answer["why"] == "call in flight"

        purse.done(directory, ticket, 26, MIDNIGHT + 1, "ok")
        assert purse.today(directory, MIDNIGHT + 1) == _snapshot()
        book = _read_book(directory)
        old = book["days"][datetime.fromtimestamp(before).date().isoformat()]
        assert old == {"used": 26, "by_fort": {"Copper": 26}, "by_kind": {"founding": 26},
                       "calls": 1, "spent": False}
        next_ticket = _ticket(_ask(directory, 5, MIDNIGHT + 1, fort="Iron"))
        purse.done(directory, next_ticket, 5, MIDNIGHT + 1, "ok")
        assert purse.today(directory, MIDNIGHT + 1) == _snapshot(
            5, {"Iron": 5}, {"council": 5}, 1, DEFAULT_ROOM - 5,
        )


def test_clock_back_cannot_reopen_a_day_or_reset_usage():
    cfg = {"pc_token_cap": 10, "ruler_day_share": 1}
    with TemporaryDirectory() as directory:
        first = _ticket(_ask(directory, 10, cfg=cfg))
        purse.done(directory, first, 10, START, "ok")
        _refused(_ask(directory, 1, START - 1, cfg=cfg))

        second = _ticket(_ask(directory, 4, MIDNIGHT + 1, cfg=cfg))
        purse.done(directory, second, 4, MIDNIGHT + 1, "ok")
        assert purse.today(directory, START)["used"] == 4
        assert purse.today(directory, START)["left"] == 0
        answer = _ask(directory, 1, START, cfg=cfg)
        _refused(answer)
        assert answer["why"] == "clock moved back"
        assert purse.today(directory, MIDNIGHT)["left"] == 6
        _ticket(_ask(directory, 6, MIDNIGHT + 2, cfg=cfg))


def test_limit_doubles_to_seven_days_and_good_call_resets_it():
    with TemporaryDirectory() as directory:
        now_s = START
        for delay in (5 * HOUR, 10 * HOUR, 20 * HOUR, 40 * HOUR, 80 * HOUR, 160 * HOUR, 7 * DAY, 7 * DAY):
            ticket = _ticket(_ask(directory, now_s=now_s))
            purse.done(directory, ticket, None, now_s, "limit")
            until = now_s + delay
            purse.done(directory, ticket, 20, now_s + 1, "limit")
            assert purse.today(directory, now_s + 1)["blocked_until_s"] == until
            answer = _ask(directory, now_s=until - 1, fort="Iron", kind="founding")
            _refused(answer)
            assert answer["why"] == "provider cooldown"
            now_s = until

        good = _ticket(_ask(directory, now_s=now_s))
        purse.done(directory, good, 8, now_s, "ok")
        again = _ticket(_ask(directory, now_s=now_s))
        purse.done(directory, again, None, now_s, "limit")
        assert purse.today(directory, now_s)["blocked_until_s"] == now_s + 5 * HOUR


def test_release_and_error_do_not_break_the_limit_streak():
    with TemporaryDirectory() as directory:
        first = _ticket(_ask(directory))
        purse.done(directory, first, None, START, "limit")
        retry_s = START + 5 * HOUR
        unsent = _ticket(_ask(directory, now_s=retry_s))
        purse.release(directory, unsent)
        failed = _ticket(_ask(directory, now_s=retry_s))
        purse.done(directory, failed, None, retry_s, "error")
        second = _ticket(_ask(directory, now_s=retry_s))
        purse.done(directory, second, 0, retry_s, "limit")
        assert purse.today(directory, retry_s)["blocked_until_s"] == retry_s + 10 * HOUR


def test_overage_blocks_every_fort_for_28_days():
    with TemporaryDirectory() as directory:
        ticket = _ticket(_ask(directory, 5))
        purse.done(directory, ticket, 40, START, "overage")
        until = START + 28 * DAY
        assert purse.today(directory, START) == _snapshot(
            40, {"Copper": 40}, {"council": 40}, 1, DEFAULT_ROOM - 40, until,
        )
        assert purse.today(directory, MIDNIGHT) == _snapshot(blocked_until_s=until)
        _refused(_ask(directory, now_s=until - 1, fort="Iron"))
        _ticket(_ask(directory, now_s=until, fort="Iron"))


def test_torn_primary_recovers_charges_and_flight_from_backup():
    with TemporaryDirectory() as directory:
        ticket = _ticket(_ask(directory, 13))
        purse.done(directory, ticket, 12, START, "ok")
        flight = _ticket(_ask(directory, 4, fort="Iron"))
        primary, backup, bad, _ = _paths(directory)
        assert primary.read_bytes() == backup.read_bytes()
        torn = b'{"v":1,"revision":'
        primary.write_bytes(torn)

        assert purse.today(directory, START) == _snapshot(
            12, {"Copper": 12}, {"council": 12}, 1, DEFAULT_ROOM - 16,
        )
        assert bad.read_bytes() == torn
        assert primary.read_bytes() == backup.read_bytes()
        _refused(_ask(directory, 1, fort="Tin"))

        primary.unlink()
        purse.done(directory, flight, 3, START + 1, "ok")
        backup.write_bytes(b"")
        assert purse.today(directory, START + 1) == _snapshot(
            15, {"Copper": 12, "Iron": 3}, {"council": 15}, 2, DEFAULT_ROOM - 15,
        )
        assert primary.read_bytes() == backup.read_bytes()
        assert bad.read_bytes() == torn


def test_empty_torn_and_invalid_books_without_a_backup_spend_the_day():
    damaged = (b"", b"\xff", b'{"day":', b"{}", b'{"v":1,"v":1}', b'{"v":NaN}')
    for raw in damaged:
        with TemporaryDirectory() as directory:
            primary, backup, bad, _ = _paths(directory)
            primary.write_bytes(raw)
            assert not backup.exists()
            _refused(_ask(directory, 1))
            assert bad.read_bytes() == raw
            assert primary.read_bytes() == backup.read_bytes()
            assert purse.today(directory, START) == _snapshot(DEFAULT_ROOM, left=0)
            _refused(_ask(directory, 1, START - 1))
            _ticket(_ask(directory, 1, MIDNIGHT))


def test_failed_primary_replace_leaves_a_newer_conservative_backup():
    with TemporaryDirectory() as directory:
        assert purse.today(directory, START) == _snapshot()
        primary, backup, _, _ = _paths(directory)
        original_replace = os.replace

        def fail_primary(source, destination):
            if Path(destination) == primary:
                raise OSError("simulated failed replace")
            original_replace(source, destination)

        with patch.object(purse.os, "replace", side_effect=fail_primary):
            answer = _ask(directory, 8)
        _refused(answer)
        assert answer["why"] == "purse unavailable"
        assert not list(Path(directory).glob("*.tmp"))
        assert json.loads(primary.read_bytes())["flight"] is None
        assert json.loads(backup.read_bytes())["flight"]["estimate"] == 8

        _refused(_ask(directory, 1, fort="Iron"))
        assert primary.read_bytes() == backup.read_bytes()
        assert purse.today(directory, START + 601) == _snapshot(
            8, {"Copper": 8}, {"council": 8}, 1, DEFAULT_ROOM - 8,
        )


def test_bad_arguments_and_settings_are_safe():
    with TemporaryDirectory() as directory:
        for bad in (None, True, float("nan"), float("inf"), -1, "1", [], {}):
            _refused(_ask(directory, bad))
        for bad in (None, True, float("nan"), float("inf"), -1, "1", [], 10**100):
            _refused(_ask(directory, now_s=bad))
            assert purse.today(directory, bad)["left"] == 0
        for bad in (None, True, [], {}, "", " "):
            _refused(_ask(directory, fort=bad))
            _refused(_ask(directory, kind=bad))
            purse.done(directory, bad, None, START, "overage")
            purse.release(directory, bad)

        cfg = {"pc_token_cap": True, "ruler_day_share": float("nan"),
               "used_elsewhere": {}, "ruler_flight_s": False}
        ticket = _ticket(_ask(directory, DEFAULT_ROOM, cfg=cfg))
        purse.done(directory, ticket, 1, float("nan"), "ok")
        assert purse.today(directory, START)["calls"] == 0
        purse.done(directory, ticket, True, START, [])
        assert purse.today(directory, START) == _snapshot(
            DEFAULT_ROOM, {"Copper": DEFAULT_ROOM}, {"council": DEFAULT_ROOM}, 1, 0,
        )
        other = _ticket(_ask(directory, 1.25, MIDNIGHT, cfg=[]))
        purse.done(directory, other, float("nan"), MIDNIGHT, None)
        assert purse.today(directory, MIDNIGHT)["used"] == 2

        for bad_dir in (None, True, [], "", _paths(directory)[0]):
            _refused(_ask(bad_dir))
            assert purse.today(bad_dir, START)["left"] == 0
            purse.done(bad_dir, "ticket", 7, START, "ok")
            purse.release(bad_dir, "ticket")


def main():
    """Every test_*; the last line is the one tests/run_all.py reads."""
    names = [n for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    failed = 0
    for name in names:
        try:
            globals()[name]()
        except Exception:
            print(f"[FAIL] {name}")
            traceback.print_exc()
            failed += 1
    print(f"\n{len(names) - failed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
