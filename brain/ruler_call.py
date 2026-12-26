"""Keep subscription calls and their filesystem work off the fort's update loop."""

from __future__ import annotations

import ctypes
import errno
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import uuid
from collections import OrderedDict
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass, field
from pathlib import Path

if os.name == "nt":
    import msvcrt
    from ctypes import wintypes
else:
    import fcntl


_SCRIPT = Path(__file__).resolve()
_QUEUE = _SCRIPT.parents[1] / "logs" / "ruler-queue"
_DEFAULT_TIMEOUT = 180
_MAX_WIRE = 1024 * 1024
_TICKET = re.compile(r"[0-9a-f]{32}")
# What could turn a call into a paid one: a key, or another door than the claude.ai sign-in (a cloud's own billing, a
# gateway). A name that begins so never reaches the child; the sign-in itself (CLAUDE_CODE_OAUTH_TOKEN) stays.
_PAID_NAMES = ("ANTHROPIC_", "CLAUDE_CODE_USE_", "CLAUDE_CODE_API_", "CLAUDE_GATEWAY_", "AWS_BEARER_TOKEN_")
HOST = "api.anthropic.com"                         # where Claude Code asks (its docs, network access requirements)
NO_NET = "no internet connection"
SIGN_LOST = "the sign-in was refused"               # (0.117) as "not signed in", but the page may have been sent: it is charged
# (0.117) What one call may cost, bounded by Claude Code itself (its docs, environment variables): an answer is some 700
# tokens, the SDK has no limit of its own; and a request that breaks off is sent again ten times by default.
LIMITS = {"CLAUDE_CODE_MAX_OUTPUT_TOKENS": "8000", "CLAUDE_CODE_MAX_RETRIES": "2"}
PAID_KEY = "signed in with a paid API key"          # backends.PaidSignIn, in the queue's words
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_LOCK = threading.Lock()
_RESULTS: OrderedDict[str, dict] = OrderedDict()


@dataclass
class _Call:
    deadline: float
    stop: threading.Event = field(default_factory=threading.Event)
    cancelled: bool = False


_LIVE: dict[str, _Call] = {}


def _error(reason: str, limit: bool = False) -> dict:
    return {"text": "", "used": 0, "error": reason, "limit": limit}


def _complete(ticket: str, call: _Call, result: dict) -> None:
    with _LOCK:
        if call.cancelled:
            result = _error("killed")
        elif time.monotonic() >= call.deadline:
            result = _error("timeout")
        _LIVE.pop(ticket, None)
        _RESULTS[ticket] = result
        # The game can discard a ticket when it cancels a turn.
        if len(_RESULTS) > 128:
            _RESULTS.popitem(last=False)


def timeout_s(cfg) -> float:
    """How long a call may take: the queue, the purse's reservation and the waiting thread all go by it."""
    value = cfg.get("ruler_call_s")
    return value if type(value) in (int, float) and 0 < value <= threading.TIMEOUT_MAX else _DEFAULT_TIMEOUT


def queue_dir(cfg):
    queue = cfg.get("ruler_call_dir")
    return queue if isinstance(queue, (str, Path)) and queue != "" else _QUEUE


def start(kind, front, message, model, cfg, *, command=None) -> str:
    """Return a ticket before starting the watchdog or touching the queue."""
    began = time.monotonic()
    cfg = cfg if type(cfg) is dict else {}
    timeout, queue = timeout_s(cfg), queue_dir(cfg)
    if type(model) is not str or not model:
        model = cfg.get("strategist_model")
    if type(model) is not str or not model:
        model = "haiku"

    ticket = uuid.uuid4().hex
    call = _Call(began + timeout)
    if cfg.get("strategist_backend") == "api":
        _complete(ticket, call, _error("api backend refused"))
        return ticket
    if type(kind) is not str or kind not in ("council", "founding"):
        _complete(ticket, call, _error("invalid request"))
        return ticket
    if type(front) is not str or type(message) is not str:
        _complete(ticket, call, _error("invalid request"))
        return ticket

    request = {"kind": kind, "front": front, "message": message, "model": model}
    if cfg.get("ruler_net_look_on") is False:
        request["look"] = False
    with _LOCK:
        _LIVE[ticket] = call
    try:
        threading.Thread(target=_run, args=(ticket, call, request, queue, command), daemon=True).start()
    except RuntimeError:
        _complete(ticket, call, _error("could not start call"))
    return ticket


def poll(ticket) -> dict | None:
    """Take a terminal result once, without consulting a process or the queue."""
    if type(ticket) is not str or _TICKET.fullmatch(ticket) is None:
        return _error("unknown ticket")
    with _LOCK:
        if ticket in _LIVE:
            return None
        result = _RESULTS.pop(ticket, None)
    return result if result is not None else _error("unknown ticket")


def kill(ticket) -> None:
    """Ask the watchdog to stop, leaving termination and reaping off the game thread."""
    if type(ticket) is not str or _TICKET.fullmatch(ticket) is None:
        return
    with _LOCK:
        call = _LIVE.get(ticket)
        if call is not None:
            if time.monotonic() < call.deadline:
                call.cancelled = True
            call.stop.set()


def orphans(dir) -> None:
    """Schedule a sweep of abandoned calls while other forts can keep calling."""
    if not isinstance(dir, (str, Path)) or dir == "":
        return
    try:
        threading.Thread(target=_sweep, args=(dir,), daemon=True).start()
    except RuntimeError:
        return


def paid_name(key: str) -> bool:
    return key.upper() == "AUTH_TOKEN" or key.upper().startswith(_PAID_NAMES)


def _env() -> dict:
    return {key: value for key, value in os.environ.copy().items() if not paid_name(key)}


def _pack(value: dict) -> bytes:
    data = json.dumps(value, separators=(",", ":")).encode("ascii")
    if len(data) > _MAX_WIRE:
        raise ValueError("queue message too large")
    return data


def _unpack(data: bytes) -> dict:
    if len(data) > _MAX_WIRE:
        raise ValueError("queue message too large")
    value = json.loads(data.decode("utf-8"))
    if type(value) is not dict:
        raise ValueError("expected a queue object")
    return value


def _reply(value: dict) -> dict:
    text, used, error, limit = (value.get(key) for key in ("text", "used", "error", "limit"))
    if type(text) is not str or (error is not None and type(error) is not str) or type(limit) is not bool:
        raise ValueError("invalid reply")
    if "error" not in value:
        raise ValueError("missing error field")
    # Zero makes the purse charge its reservation if the usage is missing or unusable.
    if type(used) is not int or used < 0:
        used = 0
    # (0.117) whether the page went out, where the child knows: the words of `error` alone don't tell
    return {"text": text, "used": used, "error": error, "limit": limit,
            **({"unsent": value["unsent"]} if type(value.get("unsent")) is bool else {})}


def _send(stream, payload: bytes, call: _Call) -> None:
    """Keeping the write end open gives the watchdog a parent-death signal."""
    try:
        with stream:
            if not call.stop.is_set() and time.monotonic() < call.deadline:
                stream.write(payload + b"\n")
                stream.flush()
                call.stop.wait(max(0, call.deadline - time.monotonic()))
    except OSError:
        pass


def _run(ticket: str, call: _Call, request: dict, queue: Path | str, command) -> None:
    result = _error("could not run call")
    try:
        if command is not None:
            if type(command) not in (tuple, list) or not command:
                raise ValueError("invalid command")
            if any(type(arg) is not str or "\0" in arg for arg in command) or not command[0]:
                raise ValueError("invalid command")
            command = list(command)
        payload = _pack({"queue": str(queue), "command": command, "request": request})
        if call.stop.is_set() or time.monotonic() >= call.deadline:
            return

        argv = [sys.executable, str(_SCRIPT), "--watch", ticket]
        try:
            watchdog = subprocess.Popen(
                argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                env=_env(), close_fds=True, creationflags=_NO_WINDOW,
            )
        except OSError:
            result = _error("could not start call")       # nothing was sent: the purse gives it back
            return
        with watchdog:
            sender = threading.Thread(target=_send, args=(watchdog.stdin, payload, call), daemon=True)
            sender.start()
            try:
                raw = watchdog.stdout.read(_MAX_WIRE + 1)
                if len(raw) > _MAX_WIRE:
                    watchdog.stdout.close()
                code = watchdog.wait()
            finally:
                call.stop.set()
                sender.join()
        if code == 0:
            result = _reply(_unpack(raw))
        else:
            result = _error("watchdog exited")
    except (OSError, ValueError, RuntimeError, TypeError):
        pass
    finally:
        _complete(ticket, call, result)


@contextmanager
def _lock(path: Path, wait: bool = True, stop: threading.Event | None = None):
    """Use an OS lock so a dead watchdog cannot leave an apparently live ticket."""
    with path.open("a+b") as stream:
        stream.seek(0)
        while True:
            try:
                if os.name == "nt":
                    msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError as exc:
                if exc.errno not in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
                    raise
                if not wait or (stop is not None and stop.is_set()):
                    yield False
                    return
                time.sleep(0.01)
        try:
            yield True
        finally:
            if os.name == "nt":
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(stream.fileno(), fcntl.LOCK_UN)


def _sweep(directory: str | Path) -> None:
    try:
        root = Path(directory)
        if not root.is_dir():
            return
        with _lock(root / ".ruler.lock"):
            for folder in root.iterdir():
                if not folder.name.startswith("ruler-") or not _TICKET.fullmatch(folder.name[6:]):
                    continue
                try:
                    if folder.is_symlink() or not folder.is_dir():
                        continue
                    # Close the lease before removing its directory on Windows.
                    with _lock(folder / ".live", wait=False) as abandoned:
                        pass
                    if abandoned:
                        shutil.rmtree(folder)
                except OSError:
                    continue
    except (OSError, ValueError):
        pass


def _windows_job() -> None:
    """Put the watchdog and every subsequently launched child in a kill-on-close job."""
    class BasicLimits(ctypes.Structure):
        _fields_ = [
            ("process_time", ctypes.c_longlong), ("job_time", ctypes.c_longlong),
            ("flags", wintypes.DWORD), ("min_working_set", ctypes.c_size_t),
            ("max_working_set", ctypes.c_size_t), ("active_processes", wintypes.DWORD),
            ("affinity", ctypes.c_size_t), ("priority", wintypes.DWORD),
            ("scheduling", wintypes.DWORD),
        ]

    class ExtendedLimits(ctypes.Structure):
        _fields_ = [
            ("basic", BasicLimits), ("io_counters", ctypes.c_ulonglong * 6),
            ("process_memory", ctypes.c_size_t), ("job_memory", ctypes.c_size_t),
            ("peak_process_memory", ctypes.c_size_t), ("peak_job_memory", ctypes.c_size_t),
        ]

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateJobObjectW.argtypes = (ctypes.c_void_p, wintypes.LPCWSTR)
    kernel.CreateJobObjectW.restype = wintypes.HANDLE
    kernel.SetInformationJobObject.argtypes = (wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD)
    kernel.SetInformationJobObject.restype = wintypes.BOOL
    kernel.GetCurrentProcess.argtypes = ()
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    kernel.AssignProcessToJobObject.argtypes = (wintypes.HANDLE, wintypes.HANDLE)
    kernel.AssignProcessToJobObject.restype = wintypes.BOOL
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    kernel.CloseHandle.restype = wintypes.BOOL

    job = kernel.CreateJobObjectW(None, None)
    if not job:
        raise ctypes.WinError(ctypes.get_last_error())
    limits = ExtendedLimits()
    limits.basic.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    extended_information = 9
    if not kernel.SetInformationJobObject(job, extended_information, ctypes.byref(limits), ctypes.sizeof(limits)):
        error = ctypes.WinError(ctypes.get_last_error())
        kernel.CloseHandle(job)
        raise error
    if not kernel.AssignProcessToJobObject(job, kernel.GetCurrentProcess()):
        error = ctypes.WinError(ctypes.get_last_error())
        kernel.CloseHandle(job)
        raise error
    # The handle is non-inheritable and stays open until this process exits.


def _parent_pipe(stop: threading.Event) -> None:
    try:
        os.read(sys.stdin.fileno(), 1)
    except OSError:
        pass
    finally:
        stop.set()


def _exited(process: subprocess.Popen) -> bool:
    if os.name == "nt":
        return process.poll() is not None
    # Holding the unreaped leader pins the process-group ID until we signal it.
    info = os.waitid(os.P_PID, process.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
    return info is not None and info.si_pid != 0


def _workload(argv: list[str], request: Path, stop: threading.Event) -> dict:
    if stop.is_set():
        return _error("killed")
    process = subprocess.Popen(
        [*argv, str(request)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL, env=_env(), close_fds=True,
        creationflags=_NO_WINDOW, start_new_session=os.name != "nt",
    )
    try:
        while not stop.is_set() and not _exited(process):
            stop.wait(0.01)
    finally:
        try:
            if os.name != "nt":
                os.killpg(process.pid, signal.SIGKILL)
            elif process.returncode is None:
                process.kill()
        except ProcessLookupError:
            pass
        finally:
            code = process.wait()

    if stop.is_set():
        return _error("killed")
    if code != 0:
        return _error("worker exited")
    try:
        with request.with_name("answer.json").open("rb") as stream:
            return _reply(_unpack(stream.read(_MAX_WIRE + 1)))
    except (OSError, ValueError, RecursionError):
        return _error("invalid reply")


def _serve(ticket: str, payload: dict, stop: threading.Event) -> dict:
    root = Path(payload["queue"]).absolute()
    folder = root / f"ruler-{ticket}"
    queue_lock = root / ".ruler.lock"
    root.mkdir(parents=True, exist_ok=True)
    created = False
    try:
        with ExitStack() as lease:
            with _lock(queue_lock, stop=stop) as mine:
                if not mine:
                    return _error("killed")
                folder.mkdir()
                created = True
                lease.enter_context(_lock(folder / ".live"))
            request = folder / "request.json"
            request.write_bytes(_pack(payload["request"]))
            argv = payload["command"] or [sys.executable, str(_SCRIPT), "--child"]
            return _workload(argv, request, stop)
    finally:
        if created:
            with _lock(queue_lock, stop=stop) as mine:
                if mine:                       # else the next start's sweep clears it (orphans)
                    shutil.rmtree(folder, ignore_errors=True)


def _watch(ticket: str) -> int:
    if _TICKET.fullmatch(ticket) is None:
        return 2
    line = sys.stdin.buffer.readline(_MAX_WIRE + 1)
    if not line.endswith(b"\n"):
        return 2
    stop = threading.Event()
    threading.Thread(target=_parent_pipe, args=(stop,), daemon=True).start()
    try:
        if os.name == "nt":
            _windows_job()
        result = _serve(ticket, _unpack(line[:-1]), stop)
        reply = _pack(result)
    except (OSError, ValueError, TypeError, KeyError, RuntimeError):
        reply = _pack(_error("could not run call"))
    try:
        sys.stdout.buffer.write(reply)
        sys.stdout.buffer.flush()
    except OSError:
        return 1
    return 0


def reachable(connect=socket.create_connection, environ=None) -> bool:
    """(0.114) Can the service be reached at all? A line opened and shut, nothing sent. Behind a proxy it can't be told
    this way: True, and the call itself shows it."""
    environ = os.environ if environ is None else environ
    if any(environ.get(k) for k in ("https_proxy", "HTTPS_PROXY", "http_proxy", "HTTP_PROXY")):
        return True
    for _try in range(2):
        try:
            connect((HOST, 443), timeout=8).close()
            return True
        except OSError:                    # (no name found, refused, no way there, no answer)
            pass
    return False


def _subscription(request: dict) -> dict:
    if request.get("look") is not False and not reachable():
        return _error(NO_NET)              # (nothing was sent: the purse gives the reservation back)
    # Exception details can contain credentials or prompt text that belong outside the queue.
    try:
        import backends
    except ImportError:
        return _error("backend unavailable")

    os.environ.update(LIMITS)
    try:
        backend = backends.SubscriptionBackend({"strategist_model": request["model"]})
        reply = backend.ask(request["front"], request["message"])
        return _reply({"text": reply.text, "used": reply.budget_tokens, "error": None, "limit": False})
    except backends.BackendUnavailable:
        return _error("backend unavailable")
    except Exception as exc:
        if getattr(exc, "paid_key", False) is True:
            return {**_error(PAID_KEY), "unsent": getattr(exc, "unsent", False) is True}      # (seen with the answer: it was billed)
        if getattr(exc, "overage", False) is True:
            return _error("overage", limit=True)
        if backends.is_rate_limit(exc):
            return _error("rate limit", limit=True)
        why = _kind_of(exc)
        # (0.117) given back only when it surely cost nothing: asked who pays before anything went out, or the service's own 401
        if why == "not signed in" and getattr(exc, "unsent", False) is not True and getattr(exc, "status", None) != 401:
            why = SIGN_LOST
        return {**_error(why), "unsent": True} if getattr(exc, "unsent", False) is True else _error(why)


def _kind_of(exc) -> str:
    """The failure in words of our own: what the service said may hold a credential or the prompt."""
    try:
        text = str(exc).lower()
    except Exception:  # noqa: BLE001
        text = ""
    if type(exc).__name__ == "TimeoutError":
        return "timeout"
    for words, told in ((("log in", "login", "logged in", "authenticat", "oauth", "401"), "not signed in"),
                        (("overloaded", "529", "503"), "the service is overloaded"),
                        (("unable to connect", "connection refused", "can't reach", "no internet route", "connection dropped",
                          "connection error", "econn", "enotfound", "fetch failed"), "the connection failed"),
                        (("model",), "the model was refused")):
        if any(word in text for word in words):
            return told
    return "backend failed"


def _child(request: Path) -> int:
    for key in tuple(os.environ):
        if paid_name(key):
            os.environ.pop(key, None)
    try:
        with request.open("rb") as stream:
            payload = _unpack(stream.read(_MAX_WIRE + 1))
        result = _subscription(payload)
        try:
            data = _pack(result)
        except ValueError:
            data = _pack(_error("reply too large"))
        temporary = request.with_name("answer.tmp")
        temporary.write_bytes(data)
        os.replace(temporary, request.with_name("answer.json"))
    except (OSError, ValueError, RecursionError):
        return 1
    return 0


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--child":
        raise SystemExit(_child(Path(sys.argv[2])))
    if len(sys.argv) == 3 and sys.argv[1] == "--watch":
        raise SystemExit(_watch(sys.argv[2]))
    raise SystemExit(2)
