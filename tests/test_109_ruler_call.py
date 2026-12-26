"""Exercise the queue and real process lifetimes without installing the SDK."""

from __future__ import annotations

import ctypes
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path
from unittest.mock import patch

BRAIN = Path(__file__).resolve().parents[1] / "brain"
sys.path.insert(0, str(BRAIN))

import ruler_call
import ruler_clock


_FAKE = """
import json
import os
import sys
import time
from pathlib import Path

mode, ready_arg, release_arg, request_arg = sys.argv[1:]
ready = Path(ready_arg)
release = Path(release_arg)
request = Path(request_arg)
data = json.loads(request.read_text(encoding="utf-8"))
answer = request.with_name("answer.json")
temp = request.with_name("answer.tmp")

def mark():
    writing = ready.with_suffix(".tmp")
    writing.write_text(str(os.getpid()), encoding="ascii")
    os.replace(writing, ready)

if mode == "hang":
    mark()
    time.sleep(300)
elif mode == "crash":
    os._exit(17)
elif mode == "half":
    answer.write_bytes(b'{"text":"unfinished')
else:
    keys = sorted(key.upper() for key in os.environ
                  if key.upper() in {"ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "AUTH_TOKEN"})
    console = False
    if os.name == "nt":
        import ctypes
        console = bool(ctypes.windll.kernel32.GetConsoleWindow())
    text = json.dumps({"request": data, "keys": keys, "console": console})
    used = True if mode == "bad-usage" else 17
    wire = json.dumps({"text": text, "used": used, "error": None, "limit": False}).encode("ascii")
    if mode == "split":
        with temp.open("wb") as stream:
            stream.write(wire[:len(wire) // 2])
            stream.flush()
            mark()
            until = time.monotonic() + 30
            while not release.exists() and time.monotonic() < until:
                time.sleep(0.01)
            stream.write(wire[len(wire) // 2:])
        os.replace(temp, answer)
    else:
        answer.write_bytes(wire)
        if mode == "crash-after-answer":
            os._exit(19)
"""

_BACKENDS = """
import json
import os
from types import SimpleNamespace

class BackendUnavailable(RuntimeError):
    pass

class RateLimited(RuntimeError):
    def __init__(self, overage=False):
        super().__init__("sk-ant-private-test")
        self.overage = overage

def is_rate_limit(exc):
    return isinstance(exc, RateLimited)

class ApiBackend:
    def __init__(self, cfg):
        raise AssertionError("paid backend was constructed")

class SubscriptionBackend:
    def __init__(self, cfg):
        assert set(cfg) == {"strategist_model"}
        self.model = cfg["strategist_model"]
        assert not any(key.upper() in {"ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "AUTH_TOKEN"}
                       for key in os.environ)

    def ask(self, front, message):
        if message == "limit":
            raise RateLimited()
        if message == "overage":
            raise RateLimited(overage=True)
        if message == "unavailable":
            raise BackendUnavailable("sk-ant-private-test")
        if message == "failed":
            raise RuntimeError("sk-ant-private-test")
        return SimpleNamespace(text=json.dumps([front, message, self.model]), budget_tokens=38)
"""

_CRASHING_PARENT = """
import sys
import time
from pathlib import Path

brain, queue, fake, ready, release, ticket_file = sys.argv[1:]
sys.path.insert(0, brain)
import ruler_call

ticket = ruler_call.start(
    "council", "front", "message", "sonnet", {"ruler_call_dir": queue},
    command=[sys.executable, fake, "hang", ready, release],
)
Path(ticket_file).write_text(ticket, encoding="ascii")
time.sleep(300)
"""


def _fast(fn, *args, **kwargs):
    with ruler_clock.Held() as held:           # a busy machine's own delays aside
        result = fn(*args, **kwargs)
    assert held.s < ruler_clock.LIMIT_S, f"{fn.__name__} took {held.s:.3f} seconds"
    return result


def _until(probe, seconds=12):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        result = probe()
        if result:
            return result
        time.sleep(0.01)
    raise AssertionError("condition did not arrive")


def _result(ticket):
    return _until(lambda: _fast(ruler_call.poll, ticket))


def _queue(root):
    return root / "queue"


def _folder(root, ticket):
    return _queue(root) / f"ruler-{ticket}"


def _fake(root):
    path = root / "fake_backend.py"
    path.write_text(_FAKE, encoding="utf-8")
    return path


def _command(root, fake, mode):
    return [sys.executable, str(fake), mode, str(root / f"{mode}.pid"), str(root / f"{mode}.release")]


def _start(root, fake, mode, **cfg):
    return _fast(
        ruler_call.start, "council", "The ruler's front", "Bring drinks 🍺", "sonnet",
        {"ruler_call_dir": _queue(root), **cfg}, command=_command(root, fake, mode),
    )


def _pid(root, mode):
    marker = root / f"{mode}.pid"
    _until(marker.is_file)
    return int(marker.read_text(encoding="ascii"))


def _alive(pid):
    if os.name != "nt":
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return False
        return True

    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
    kernel.WaitForSingleObject.restype = wintypes.DWORD
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    kernel.CloseHandle.restype = wintypes.BOOL
    handle = kernel.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE
    if not handle:
        assert ctypes.get_last_error() == 87  # ERROR_INVALID_PARAMETER for a dead PID
        return False
    try:
        status = kernel.WaitForSingleObject(handle, 0)
        assert status in (0, 258)
        return status == 258
    finally:
        kernel.CloseHandle(handle)


def _error(reason, limit=False):
    return {"text": "", "used": 0, "error": reason, "limit": limit}


def test_hanging_backend_two_tickets_and_kill():
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        fake = _fake(root)
        hanging = _start(root, fake, "hang")
        try:
            pid = _pid(root, "hang")
            assert _alive(pid)
            assert _fast(ruler_call.poll, hanging) is None

            other = _start(root, fake, "ok")
            assert other != hanging
            result = _result(other)
            assert result["used"] == 17 and result["error"] is None and result["limit"] is False
            assert json.loads(result["text"]) == {
                "request": {
                    "kind": "council", "front": "The ruler's front",
                    "message": "Bring drinks 🍺", "model": "sonnet",
                },
                "keys": [],
                "console": False,
            }
            assert _fast(ruler_call.poll, hanging) is None
        finally:
            _fast(ruler_call.kill, hanging)
        assert _result(hanging) == _error("killed")
        assert not _alive(pid)
        assert not _folder(root, hanging).exists()
        assert not _folder(root, other).exists()
        _fast(ruler_call.kill, hanging)


def test_timeout_kills_and_reaps_without_a_poll_driver():
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        ticket = _start(root, _fake(root), "hang", ruler_call_s=4)
        try:
            pid = _pid(root, "hang")
            assert _fast(ruler_call.poll, ticket) is None
            _until(lambda: not _alive(pid), seconds=8)
            assert _result(ticket) == _error("timeout")
            assert not _folder(root, ticket).exists()
        finally:
            ruler_call.kill(ticket)


def test_crash_and_half_answer():
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        fake = _fake(root)
        for mode, reason in (
            ("crash", "worker exited"), ("crash-after-answer", "worker exited"), ("half", "invalid reply"),
        ):
            ticket = _start(root, fake, mode)
            assert _result(ticket) == _error(reason)
            assert not _folder(root, ticket).exists()


def test_staged_answer_can_finish_after_a_poll():
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        ticket = _start(root, _fake(root), "split")
        try:
            pid = _pid(root, "split")
            assert _alive(pid)
            assert (_folder(root, ticket) / "answer.tmp").exists()
            assert not (_folder(root, ticket) / "answer.json").exists()
            assert _fast(ruler_call.poll, ticket) is None
            (root / "split.release").touch()
            result = _result(ticket)
            assert result["error"] is None and result["used"] == 17
            assert not _alive(pid)
        finally:
            ruler_call.kill(ticket)


def test_child_environment_and_api_refusal():
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        fake = _fake(root)
        secrets = {
            "anthropic_api_key": "sk-ant-test-key",
            "ANTHROPIC_AUTH_TOKEN": "private-test-token",
            "AUTH_TOKEN": "private-short-token",
        }
        with patch.dict(os.environ, secrets):
            refused = _start(root, fake, "hang", strategist_backend="api")
            assert _result(refused) == _error("api backend refused")
            assert not _queue(root).exists()
            assert not (root / "hang.pid").exists()
            result = _result(_start(root, fake, "ok", strategist_backend="auto"))
            assert result["error"] is None
            assert json.loads(result["text"])["keys"] == []
            assert all(os.environ[key] == value for key, value in secrets.items())


def test_default_child_uses_subscription_and_reports_usage_and_limits():
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        script = root / "ruler_call.py"
        shutil.copyfile(ruler_call.__file__, script)
        (root / "backends.py").write_text(_BACKENDS, encoding="utf-8")
        cfg = {"ruler_call_dir": _queue(root), "strategist_model": "opus", "ruler_net_look_on": False}

        with patch.object(ruler_call, "_SCRIPT", script):
            ticket = _fast(ruler_call.start, "founding", "Fixed front", "Fort résumé", "sonnet", cfg)
            result = _result(ticket)
            assert result == {
                "text": json.dumps(["Fixed front", "Fort résumé", "sonnet"]),
                "used": 38, "error": None, "limit": False,
            }
            fallback = ruler_call.start("council", "front", "message", float("nan"), cfg)
            assert json.loads(_result(fallback)["text"]) == ["front", "message", "opus"]
            for message, expected in (
                ("limit", _error("rate limit", True)),
                ("overage", _error("overage", True)),
                ("unavailable", _error("backend unavailable")),
                ("failed", _error("backend failed")),
            ):
                ticket = ruler_call.start("council", "front", message, "sonnet", cfg)
                assert _result(ticket) == expected
                assert not _folder(root, ticket).exists()


def test_restart_cleans_orphans_without_disturbing_a_live_call():
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        fake = _fake(root)
        ticket_file = root / "parent-ticket"
        argv = [
            sys.executable, "-c", _CRASHING_PARENT, str(BRAIN), str(_queue(root)),
            *_command(root, fake, "hang")[1:2], str(root / "hang.pid"), str(root / "hang.release"),
            str(ticket_file),
        ]
        with subprocess.Popen(argv, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as parent:
            try:
                dead_parent_worker = _pid(root, "hang")
                old_ticket = ticket_file.read_text(encoding="ascii")
                assert _alive(dead_parent_worker)
                assert _folder(root, old_ticket).is_dir()
            finally:
                parent.kill()
                parent.wait(timeout=12)

        stale = _folder(root, "f" * 32)
        stale.mkdir()
        (stale / "answer.tmp").write_bytes(b"half")
        unrelated = _queue(root) / "notes"
        unrelated.mkdir()
        live = _start(root, fake, "split")
        try:
            live_pid = _pid(root, "split")
            _fast(ruler_call.orphans, _queue(root))
            _until(lambda: not stale.exists() and not _folder(root, old_ticket).exists())
            _until(lambda: not _alive(dead_parent_worker))
            assert _fast(ruler_call.poll, old_ticket) == _error("unknown ticket")
            assert unrelated.is_dir()
            assert _folder(root, live).is_dir() and _alive(live_pid)
            assert _fast(ruler_call.poll, live) is None
            (root / "split.release").touch()
            assert _result(live)["error"] is None
        finally:
            ruler_call.kill(live)


def test_junk_is_dropped():
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        fake = _fake(root)
        for junk in (None, True, float("nan"), [], {}, "no-ticket"):
            assert _fast(ruler_call.poll, junk)["error"] == "unknown ticket"    # None would wait for ever
            assert _fast(ruler_call.kill, junk) is None
        for junk in (None, True, float("nan"), [], {}, ""):
            assert _fast(ruler_call.orphans, junk) is None
        for junk in (True, float("nan"), -1, 10 ** 1000, "fast"):
            ticket = _start(root, fake, "bad-usage", ruler_call_s=junk)
            result = _result(ticket)
            assert result["error"] is None and result["used"] == 0
        ticket = ruler_call.start("council", "front", "message", [], None, command=["\0"])
        assert _result(ticket) == _error("could not run call")
        ticket = ruler_call.start([], None, 0, None, float("nan"))
        assert _result(ticket) == _error("invalid request")
        ticket = ruler_call.start("founding", b"front", "message", None, {})
        assert _result(ticket) == _error("invalid request")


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
