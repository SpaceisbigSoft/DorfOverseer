"""(0.109.5) bridge.log held open by another program: nothing is lost, and it is turned over once it is free.

    python tests/test_1095_log_held.py
"""

from __future__ import annotations

import logging
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402

import bridge  # noqa: E402


@test("the rename refused: every line is still written, no error raised, no older copy moved; free again: turned over")
def _():
    with tempfile.TemporaryDirectory() as d:
        f, errors, real = Path(d) / "bridge.log", [], os.rename
        h = bridge._KeepsWriting(f, maxBytes=200, backupCount=3, encoding="utf-8")
        h.handleError = lambda r: errors.append(r)
        say = lambda i: h.emit(logging.LogRecord("x", 20, "", 0, f"line {i} " + "." * 40, (), None))  # noqa: E731

        def refuse(a, b):
            raise PermissionError(13, "held", str(a))
        (Path(d) / "bridge.log.1").write_text("older", encoding="utf-8")
        os.rename = refuse
        try:
            for i in range(20):
                say(i)
        finally:
            os.rename = real
        text = f.read_text(encoding="utf-8")
        assert not errors and all(f"line {i} " in text for i in range(20)), (len(errors), text)
        assert (Path(d) / "bridge.log.1").read_text(encoding="utf-8") == "older"
        h._next = 0.0
        say(20)
        h.close()
        assert "line 20 " in f.read_text(encoding="utf-8") and "line 19 " in (Path(d) / "bridge.log.1").read_text(encoding="utf-8")
        assert (Path(d) / "bridge.log.2").read_text(encoding="utf-8") == "older" and not errors


@test("the bridge uses it")
def _():
    assert any(isinstance(h, bridge._KeepsWriting) for h in logging.getLogger("bridge").handlers) or \
        "_KeepsWriting(" in (ROOT / "brain" / "bridge.py").read_text(encoding="utf-8").split("def _setup_logger")[1]


finish()
