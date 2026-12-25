"""0.112 speed: the game asked over DFHack's own port (brain/direct_line.py), against a server that speaks its protocol."""
from __future__ import annotations

import json
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import test, finish  # noqa: E402
sys.path.insert(0, str(ROOT / "brain"))

import dfhack  # noqa: E402
import direct_line as L  # noqa: E402
import switches_off  # noqa: E402

PINNED = bytes([0x0a, 9]) + b"ai-bridge" + bytes([0x12, 6]) + b"status"     # written out by hand from CoreProtocol.proto


class Server:
    """DFHack's side: greets, reads one RunCommand, answers by `how(args)` -> (pieces of text, code) or a name of a fault."""

    def __init__(self, how):
        self.how, self.seen, self.quit = how, [], 0
        self.s = socket.create_server(("127.0.0.1", 0))
        self.port = self.s.getsockname()[1]
        threading.Thread(target=self.serve, daemon=True).start()

    def close(self):
        try:
            self.s.shutdown(socket.SHUT_RDWR)        # (a thread still in accept() keeps a closed port open for one more)
        except OSError:
            pass                                     # (Windows: not connected)
        self.closed = True
        try:                                         # (Windows: the thread in accept() is woken by one more caller)
            socket.create_connection(("127.0.0.1", self.port), 0.3).close()
        except OSError:
            pass
        self.s.close()
        time.sleep(0.05)

    def serve(self):
        while True:
            try:
                c, _ = self.s.accept()
            except OSError:
                return
            if getattr(self, "closed", False):
                c.close()
                return
            threading.Thread(target=self.one, args=(c,), daemon=True).start()

    def one(self, c):
        with c:
            f = c.makefile("rb")
            hello = f.read(12)
            if self.how == "stranger":
                c.sendall(b"HTTP/1.1 400")
                return
            assert hello == b"DFHack?\n\x01\0\0\0", hello
            c.sendall(b"DFHack!\n\x01\0\0\0")
            kind, _, n = struct.unpack("<hhi", f.read(8))
            assert kind == 1
            args = [v.decode() for _, v in L._fields(f.read(n))]
            self.seen.append(args)
            got = self.how(args)
            if got == "hang":
                time.sleep(1.5)
                return
            if got == "drop":
                return
            pieces, code = got
            for p in pieces:
                frag = L._field(1, p.encode()) + b"\x10\x07"                    # the text and a colour
                body = L._field(1, frag)
                raw = struct.pack("<hhi", -3, 0, len(body)) + body
                c.sendall(raw[:5])
                time.sleep(0.001)
                c.sendall(raw[5:])
            c.sendall(struct.pack("<hhi", -2, 0, code) if code else struct.pack("<hhi", -1, 0, 0))
            self.quit += f.read(8) == struct.pack("<hhi", -4, 0, 0)


def answer(args):
    return ['{"ok": true, "args":', json.dumps(args[1:]) + "}\n"], 0


class world:
    """A server, a DFHack of its own, and what dfhack-run was asked (never started: it notes and answers)."""

    def __init__(self, how=answer, proved=True):
        self.srv, self.ran = Server(how), []
        L.LINES.clear()
        L.COUNT["calls"] = 0
        d = Path(tempfile.mkdtemp())
        (d / "dfhack-run.exe").write_text("x")
        self.df = dfhack.DFHack(d / "dfhack-run.exe", timeout_s=0.6, port=self.srv.port, port_probe=lambda p: None)
        L.line(self.srv.port)["proved"] = proved

    def __enter__(self):
        self.old = subprocess.run

        def fake(cmd, **kw):
            self.ran.append(cmd[1:])
            return subprocess.CompletedProcess(cmd, 0, '{"ok": true, "by": "dfhack-run"}\n', "")
        subprocess.run = fake
        return self

    def __exit__(self, *e):
        subprocess.run = self.old
        self.srv.close()
        L.LINES.clear()


def raises(kind, fn):
    try:
        fn()
    except dfhack.DFHackError as e:
        assert type(e) is kind, repr(e)
        return e
    raise AssertionError("nothing raised")


@test("the command as protobuf, byte for byte, and long and odd text both ways")
def _():
    assert L.request(["ai-bridge", "status"]) == PINNED
    long = json.dumps({"x": "é\"\\ " * 9000}, ensure_ascii=False)
    with world() as w:
        r = w.df.run_json("ai-bridge", "act", long)
        assert r["args"] == ["act", long] and w.ran == [] and L.COUNT["calls"] == 1
        time.sleep(0.05)
        assert w.srv.quit == 1


@test("it carries reads alone until one has come back readable; then everything")
def _():
    with world(proved=False) as w:
        assert w.df.run_json("ai-bridge", "act", "{}")["by"] == "dfhack-run" and w.srv.seen == []
        assert w.df.run_json("ai-bridge", "status")["args"] == ["status"]
        assert w.df.run_json("ai-bridge", "act", "{}")["args"] == ["act", "{}"]
        assert len(w.ran) == 1
    with world(lambda a: (["what?"], 0), proved=False) as w:
        assert w.df.run_json("ai-bridge", "status")["by"] == "dfhack-run"
        assert w.df.run_json("ai-bridge", "act", "{}")["by"] == "dfhack-run" and len(w.srv.seen) == 1
    with world(lambda a: "hang", proved=False) as w:
        assert w.df.run_json("ai-bridge", "status")["by"] == "dfhack-run" and L.line(w.srv.port)["faults"] == 1


@test("no line: dfhack-run in its place, nothing sent twice")
def _():
    with world("stranger") as w:
        assert w.df.run_json("ai-bridge", "act", "{}")["by"] == "dfhack-run"
        assert L.line(w.srv.port)["faults"] == 1
        w.df.run_json("ai-bridge", "act", "{}")       # resting: not even tried
        assert L.line(w.srv.port)["faults"] == 1 and len(w.ran) == 2


@test("after the command left it is never asked again here: a broken line and a silent game are errors")
def _():
    with world(lambda a: "drop") as w:
        raises(dfhack.DFHackError, lambda: w.df.run_json("ai-bridge", "act", "{}"))
        assert w.ran == [] and len(w.srv.seen) == 1
    with world(lambda a: "hang") as w:
        t = time.monotonic()
        raises(dfhack.NoAnswer, lambda: w.df.run_json("ai-bridge", "act", "{}"))
        assert w.ran == [] and 0.5 < time.monotonic() - t < 1.4
    with world(lambda a: (["no such command"], 1)) as w:
        assert "no such command" in str(raises(dfhack.DFHackError, lambda: w.df.run("nonsense")))
        assert w.ran == []


@test("the game closed: said as such by a proven line, and no program started")
def _():
    with world() as w:
        w.srv.close()
        w.df.timeout_s = 6              # (Windows tries a closed port for some 2 s before it says so)
        raises(dfhack.GameNotRunning, lambda: w.df.run_json("ai-bridge", "act", "{}"))
        assert w.ran == []


@test("switched off: dfhack-run as before; the name is known to switches_off")
def _():
    from planner_config import PLANNER_CONFIG
    assert switches_off.ELSEWHERE["direct_line_on"] == "direct_line"
    with world() as w:
        PLANNER_CONFIG["direct_line_on"] = False
        try:
            assert w.df.run_json("ai-bridge", "status")["by"] == "dfhack-run" and w.srv.seen == []
        finally:
            del PLANNER_CONFIG["direct_line_on"]


finish()
