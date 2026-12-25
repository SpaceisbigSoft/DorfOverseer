"""(0.112, 2.7) The game spoken to over DFHack's own port, without starting dfhack-run for every call.

Each call used to be a program of its own: started by Windows, looked over by the virus scanner, connected, asked,
ended. Measured on 25 Dec that is most of the 62-86 ms a call takes beside its work in the game, 7-19 times a game day,
and 8-12 polls more. dfhack-run does nothing else than this file: a connection to 127.0.0.1, the greeting
"DFHack?\\n" and version 1, then RunCommand (number 1: the command and its arguments as protobuf strings), and the
answer: text pieces, then "done" or a failure code (docs.dfhack.org, docs/dev/Remote).

Safe by its order of things:
- a new connection for each call, as dfhack-run made one: nothing is left over from a broken one;
- it carries real calls only after it has PROVED itself on this port: a call that only reads (version, status) brought
  readable JSON over it. Until then, and wherever it can't connect, dfhack-run does it as before;
- NotSent means that no byte of the command left: only then may dfhack-run be asked in its place. After that a
  broken line is an error like dfhack-run's own (it may have run), and the bridge's numbers make one resend safe;
- after a fault it rests REST_S, after FAULTS_MAX of them it is off until the next start.

`direct_line_on` False (or its name in config.json's switches_off): dfhack-run for every call, as before."""

from __future__ import annotations

import json
import socket
import struct
import time

CONFIG = {"direct_line_on": True}
REST_S = 60.0
FAULTS_MAX = 5
TRIAL_S = 5.0                        # an unproven line's own limit: dfhack-run asks after that
CONNECT_S = 3.0                      # (Windows tries a refused port for some 2 s)
SIZE_MAX = 64 * 1048576              # DFHack's own limit for a message
CR_LINK_FAILURE = -3
READS = frozenset({"version", "status"})        # ai-bridge commands that change nothing: the line is tried with these

HELLO, WELCOME = b"DFHack?\n", b"DFHack!\n"
RUN_COMMAND = 1
RESULT, FAIL, TEXT, QUIT = -1, -2, -3, -4

LINES: dict = {}                     # port -> {"proved", "faults", "rest"}
COUNT = {"calls": 0}                 # calls that went this way (perf.jsonl "direct")


class NotSent(Exception):
    """No line: nothing of the command reached the game. `refused`: nobody listens on the port."""
    refused = False


class Broken(Exception):
    """The line broke after the command was sent: it may have run."""


def on() -> bool:
    try:
        from switches_off import asked           # (the keeper's process applies no switches_off)
        if asked("direct_line_on"):
            return False
        from planner_config import PLANNER_CONFIG
        return bool(PLANNER_CONFIG.get("direct_line_on", CONFIG["direct_line_on"]))
    except Exception:  # noqa: BLE001
        return CONFIG["direct_line_on"]


def line(port: int) -> dict:
    return LINES.setdefault(int(port), {"proved": False, "faults": 0, "rest": float("-inf")})


def fit(port: int, args) -> bool:
    """May this call go over the line now?"""
    st = line(port)
    if st["faults"] >= FAULTS_MAX or time.monotonic() < st["rest"] or not on():
        return False
    return st["proved"] or (len(args) == 2 and args[0] == "ai-bridge" and args[1] in READS)


def fault(port: int) -> None:
    st = line(port)
    st["faults"] += 1
    st["rest"] = time.monotonic() + REST_S


def rest(port: int) -> None:
    """Nobody there: no fault of the line's."""
    line(port)["rest"] = time.monotonic() + REST_S


def readable(output: str) -> bool:
    for row in reversed(output.splitlines()):
        if row.strip().startswith("{"):
            try:
                return isinstance(json.loads(row), dict)
            except ValueError:
                return False
    return False


# --- the wire ---------------------------------------------------------------------------

def _varint(n: int) -> bytes:
    out = bytearray()
    while n > 127:
        out.append(n & 127 | 128)
        n >>= 7
    out.append(n)
    return bytes(out)


def _field(tag: int, data: bytes) -> bytes:
    return _varint(tag << 3 | 2) + _varint(len(data)) + data


def request(args) -> bytes:
    """CoreRunCommandRequest: command = 1, arguments = 2."""
    b = [str(a).encode("utf-8") for a in args]
    return _field(1, b[0]) + b"".join(_field(2, a) for a in b[1:])


def _read_varint(data: bytes, i: int) -> tuple[int, int]:
    n = shift = 0
    while True:
        if i >= len(data) or shift > 63:
            raise ValueError("a number cut short")
        n |= (data[i] & 127) << shift
        i, shift = i + 1, shift + 7
        if data[i - 1] < 128:
            return n, i


def _fields(data: bytes):
    i = 0
    while i < len(data):
        key, i = _read_varint(data, i)
        kind = key & 7
        if kind == 0:
            v, i = _read_varint(data, i)
        elif kind in (1, 2, 5):
            n = 8 if kind == 1 else 4
            if kind == 2:
                n, i = _read_varint(data, i)
            if i + n > len(data):
                raise ValueError("a field cut short")
            v, i = data[i:i + n], i + n
        else:
            raise ValueError("an unknown kind of field")
        yield key >> 3, v


def text_of(data: bytes) -> bytes:
    """CoreTextNotification: fragments = 1, each with its text = 1 (and a colour)."""
    return b"".join(t for tag, frag in _fields(data) if tag == 1 and isinstance(frag, bytes)
                    for sub, t in _fields(frag) if sub == 1 and isinstance(t, bytes))


def _recv(sock, n: int, until: float) -> bytes:
    out = bytearray()
    while len(out) < n:
        left = until - time.monotonic()
        if left <= 0:
            raise TimeoutError
        sock.settimeout(left)
        part = sock.recv(min(n - len(out), 1 << 20))
        if not part:
            raise Broken("the game closed the line")
        out += part
    return bytes(out)


def call(port: int, args, limit: float) -> tuple[int, str]:
    """Run a DFHack command: (0 or DFHack's failure code, its text). NotSent, Broken or TimeoutError (sent, no answer)."""
    until = time.monotonic() + limit
    body = request(args)
    if len(body) > SIZE_MAX:
        raise NotSent("too long for DFHack")
    sock = None
    try:
        try:
            sock = socket.create_connection(("127.0.0.1", int(port)), timeout=min(CONNECT_S, limit))
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            sock.sendall(HELLO + struct.pack("<i", 1))
            got = _recv(sock, 12, until)
        except (OSError, Broken) as e:           # (TimeoutError is an OSError)
            no = NotSent(str(e) or type(e).__name__)
            no.refused = isinstance(e, ConnectionRefusedError)
            raise no from e
        if got != WELCOME + struct.pack("<i", 1):
            raise NotSent("another program answered on the port")
        try:
            sock.settimeout(max(0.1, until - time.monotonic()))
            sock.sendall(struct.pack("<hhi", RUN_COMMAND, 0, len(body)) + body)
            said = []
            while True:
                kind, _, size = struct.unpack("<hhi", _recv(sock, 8, until))
                if kind == FAIL:                  # (the size is the code, and nothing follows)
                    code = size or -1
                    break
                if not 0 <= size <= SIZE_MAX:
                    raise Broken("an answer of a size that can't be")
                data = _recv(sock, size, until)
                if kind == TEXT:
                    said.append(text_of(data))
                elif kind == RESULT:
                    code = 0
                    break
        except TimeoutError:
            raise
        except (OSError, ValueError) as e:
            raise Broken(str(e) or type(e).__name__) from e
        try:
            sock.sendall(struct.pack("<hhi", QUIT, 0, 0))
        except OSError:
            pass
        COUNT["calls"] += 1
        return code, b"".join(said).decode("utf-8", errors="replace")
    finally:
        if sock is not None:
            try:
                sock.close()
            except OSError:
                pass
