"""The shared test runner for tests/test_*.py.

    from harness import test, finish        # at the top of a test file
    test = make_test(before=reset)          # or: a reset before every test

    @test("what it checks")
    def _():
        assert ...

    if __name__ == "__main__":
        finish()

@test runs the function at once and keeps the result; finish() prints one
line a test, the totals, and exits 1 if any failed. Each file stays runnable
alone (python tests/test_x.py) and through tests/run_all.py.

Run alone, a file gets its own temporary logs folder (DFAI_LOG_DIR), as
run_all gives each file, so no test writes into the real DF-AI/logs. Import
this module before the brain's modules: several read DFAI_LOG_DIR on import.
"""

from __future__ import annotations

import atexit
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESULTS: list[tuple[str, bool, str]] = []
SKIPS: list[tuple[str, str]] = []        # (name, why): tests that did not run (counted, never passes)
TIMES: list[tuple[float, str]] = []      # (seconds, name): DFAI_TEST_TIMES=1 prints the slowest

# DFAI_TEST_SHARD="i/n": run only every n-th test from the i-th (run_all splits
# the slowest files over several processes this way)
_SHARD = tuple(int(x) for x in os.environ.get("DFAI_TEST_SHARD", "0/1").split("/"))
_SEEN = [0]

# (r4 k5) the strategist's advice-only mode is on by default (review.shadow_on);
# the tests of the applying path run with it off, test_r4_k5.py turns it on
os.environ.setdefault("DFAI_STRATEGIST_SHADOW", "0")

if not os.environ.get("DFAI_LOG_DIR"):
    _TMP = tempfile.mkdtemp(prefix="dfai-test-logs-")
    os.environ["DFAI_LOG_DIR"] = _TMP
    atexit.register(shutil.rmtree, _TMP, True)

# (r5 p1) %APPDATA% is the player's own: DF's user save folder is under it
# (dfhack.save_roots), and on Windows a test whose save folder wasn't found
# put its "AI restore" copies there (test_r33_keeper "autosave 2"). Every
# test runs without it (as on Linux, where these tests pass); a test that
# needs a user folder sets APPDATA to a temporary one of its own.
os.environ.pop("APPDATA", None)


class Skip(Exception):
    """Raised by skip(): the test did not run (it neither passes nor fails)."""


def skip(why: str):
    """Stop this test here and count it as skipped, with the reason."""
    raise Skip(why)


def need_win32_process(shell="powershell") -> None:
    """Skip a live process test when Windows denies CIM process reads."""
    if os.name != "nt":
        return
    probe = """
try {
    $null = Get-CimInstance Win32_Process -Filter "ProcessId = $PID" -ErrorAction Stop
} catch {
    if ($_.CategoryInfo.Category -eq 'PermissionDenied') { exit 5 }
    throw
}
"""
    result = subprocess.run([shell, "-NoProfile", "-Command", probe], capture_output=True, timeout=30)
    if result.returncode == 5:
        skip("Windows denied access to Win32_Process")
    result.check_returncode()


def have_lua() -> bool:
    """lupa (the Lua engine the bridge tests run on) can be imported."""
    try:
        from lupa.lua53 import LuaRuntime  # noqa: F401
        return True
    except ImportError:
        return False


def need_lua() -> None:
    """At the top of a test that runs Lua: without lupa it is skipped and
    counted as skipped (run_all names it), never passed."""
    if not have_lua():
        skip("needs the lupa package (pip install lupa)")


def run(name, fn, before=None) -> None:
    """Run one test now and keep its result. A failed assert keeps its
    message; any other error keeps the traceback; skip() counts as skipped."""
    t0 = time.perf_counter()
    try:
        if before is not None:
            before()
        fn()
        RESULTS.append((name, True, ""))
    except Skip as e:
        SKIPS.append((name, str(e)))
    except AssertionError as e:
        msg = str(e) or traceback.format_exc(limit=-1).strip()
        RESULTS.append((name, False, msg))
    except Exception as e:  # noqa: BLE001
        RESULTS.append((name, False, f"{type(e).__name__}: {e}\n{traceback.format_exc()}"))
    TIMES.append((time.perf_counter() - t0, name))


def make_test(before=None):
    """A @test decorator that calls before() ahead of every test.

    Tests run only in the file being run: another test file imported for
    its helpers (import test_planner) does not run its tests again."""
    def test(name):
        def wrap(fn):
            if fn.__module__ == "__main__":
                _SEEN[0] += 1
                if (_SEEN[0] - 1) % _SHARD[1] == _SHARD[0]:
                    run(name, fn, before)
            return fn
        return wrap
    return test


test = make_test()


def code_has(src: str, snippet: str) -> bool:
    """A snippet of Lua (or Python) source in a file, whatever the spacing:
    a check that an action or a switch is wired in survives reformatting."""
    squash = lambda t: re.sub(r"\s+", " ", t).strip()          # noqa: E731
    return squash(snippet) in squash(src)


def finish(skipped: str | None = None) -> None:
    """Print the results and exit (1 if any failed). Skipped tests are
    listed and counted on the totals line ("3 passed, 0 failed, 2 skipped")."""
    # (0.118p) called by a file imported for its helpers: not its run to end (three files of 0.118 ran no test so, and were green)
    if not skipped and sys._getframe(1).f_globals.get("__name__") != "__main__":
        return
    if skipped and not RESULTS:
        print(f"SKIPPED: {skipped}")
    for name, why in SKIPS:
        print(f"[SKIP] {name}: {why}")
    for name, ok, msg in RESULTS:
        print(f"[{'PASS' if ok else 'FAIL'}] {name}" + ("" if ok or not msg else
                                                       "\n" + "\n".join("        " + x for x in msg.splitlines())))
    if os.environ.get("DFAI_TEST_TIMES"):
        print("\nslowest:")
        for sec, name in sorted(TIMES, reverse=True)[:int(os.environ["DFAI_TEST_TIMES"]) or 10]:
            print(f"  {sec:6.2f}s  {name}")
    failed = sum(1 for _, ok, _ in RESULTS if not ok)
    print(f"\n{len(RESULTS) - failed} passed, {failed} failed" + (f", {len(SKIPS)} skipped" if SKIPS else ""))
    sys.exit(1 if failed else 0)
