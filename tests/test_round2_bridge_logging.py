"""Bridge logs keep the same bytes while disabled logs skip serialization."""

import io
import itertools
import json
import logging
import sys
from unittest.mock import patch

from harness import ROOT, finish, test

sys.path.insert(0, str(ROOT / "brain"))
import bridge as bridge_mod  # noqa: E402
from bridge import Bridge, BridgeError  # noqa: E402
from dfhack import DFHackError  # noqa: E402


class Game:
    timeout_s = 10

    def __init__(self, *replies):
        self.replies = iter(replies)
        self.calls = []

    def run_json(self, *args, **kwargs):
        self.calls.append((args, kwargs))
        reply = next(self.replies)
        if isinstance(reply, Exception):
            raise reply
        return reply


def bridge_for(level, *replies):
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(logging.Formatter("%(levelname)s %(message)s"))
    logger = logging.Logger("bridge-replay", level)
    logger.addHandler(handler)
    with patch.object(bridge_mod, "_setup_logger", return_value=logger):
        return Bridge(Game(*replies)), stream


@test("disabled status, action, and batch logs avoid reply dumps and compact batch log payloads")
def _():
    poll = {"ok": True, "mode": "monitor"}
    ok, rejected = {"ok": True, "name": "é"}, {"ok": False, "rejected": True}
    malformed = {"ok": True, "results": []}
    batch = {"ok": True, "results": [ok, rejected]}
    bridge, stream = bridge_for(logging.INFO, poll, ok, batch, malformed, malformed)
    action = {"type": "tool", "_n": "fixed", "_v": "fixed"}
    with patch.object(bridge_mod.json, "dumps", wraps=json.dumps) as dumps:
        assert bridge.status() is poll
        bridge.log.setLevel(logging.CRITICAL)
        assert bridge.act(action) is ok
        assert bridge._batch_call([action, action], has_host=False) is batch["results"]
        assert bridge._batch_call([action], has_host=False) is None
        assert isinstance(bridge._batch_call([{"type": "tool"}], has_host=True), DFHackError)
    assert stream.getvalue() == ""
    # Keep the single action's pre-send plain text until the action optimization.
    assert [call.args[0] for call in dumps.call_args_list] == [
        {"type": "tool"}, action, action, action, action, {"type": "tool"},
    ]
    refusal = {"type": "work_order", "_n": "other"}
    bridge, stream = bridge_for(logging.WARNING, batch)
    with patch.object(bridge_mod.json, "dumps", wraps=json.dumps) as dumps:
        assert bridge._batch_call([action, refusal], has_host=False) is batch["results"]
    assert [call.args[0] for call in dumps.call_args_list] == [
        action, refusal, {"type": "work_order"}, rejected,
    ]
    assert stream.getvalue() == f'WARNING act {{"type":"work_order"}} -> {json.dumps(rejected)} (0 ms)\n'


@test("enabled bridge log bytes, RPC arguments, timings, and refusal paths stay fixed")
def _():
    poll, bad = {"ok": True, "text": "é"}, {"ok": False, "error": "paused"}
    action = {"type": "tool", "_n": "fixed", "_v": "fixed"}
    plain = '{"type":"tool"}'
    wire = '{"type":"tool","_n":"fixed","_v":"fixed"}'
    batch = {"ok": True, "results": [poll, {"ok": False, "rejected": True}], "times": [7, None], "ms": 7}
    malformed = {"ok": True, "results": []}
    wire_error = DFHackError("wire broke")
    bridge, stream = bridge_for(logging.DEBUG, poll, bad, poll, batch, malformed, malformed, wire_error)
    counters = {
        "CALL_MS": {"ms": 0, "calls": 0},
        "CALL_GAME": {"ms": 0, "wait": 0},
        "CALL_POLL": {"ms": 0, "calls": 0},
    }
    with patch.multiple(bridge_mod, **counters), patch.object(bridge_mod.time, "perf_counter", side_effect=itertools.count(1, .125)):
        assert bridge.status() is poll
        try:
            bridge.status()
        except BridgeError as error:
            assert str(error) == "paused"
        else:
            raise AssertionError("bad status was accepted")
        assert bridge.act(action) is poll
        assert bridge._batch_call([action, action], has_host=False) is batch["results"]
        assert bridge._batch_call([action], has_host=False) is None
        assert isinstance(bridge._batch_call([{"type": "tool"}], has_host=True), DFHackError)
        try:
            bridge._call("map", "area", timeout=4)
        except DFHackError as error:
            assert error is wire_error
        else:
            raise AssertionError("wire error was lost")
    assert counters["CALL_POLL"] == {"ms": 250, "calls": 2}
    assert counters["CALL_MS"] == {"ms": 500, "calls": 4}
    assert counters["CALL_GAME"] == {"ms": 7, "wait": 118}
    assert bridge.df.calls == [
        (("ai-bridge", "status"), {}), (("ai-bridge", "status"), {}),
        (("ai-bridge", "act", wire), {}),
        (("ai-bridge", "batch", f"[{wire},{wire}]"), {"timeout": 12.0}),
        (("ai-bridge", "batch", f"[{wire}]"), {"timeout": 10.0}),
        (("ai-bridge", "batch", f"[{plain}]"), {"timeout": 10.0}),
        (("ai-bridge", "map", "area"), {"timeout": 4}),
    ]
    assert stream.getvalue().encode() == (
        'DEBUG status -> {"ok": true, "text": "\\u00e9"} (125 ms)\n'
        'INFO status -> {"ok": false, "error": "paused"} (125 ms)\n'
        f'INFO act {plain} -> {json.dumps(poll)} (125 ms)\n'
        f'INFO act {plain} -> {json.dumps(poll)} (7 ms)\n'
        f'WARNING act {plain} -> {json.dumps(batch["results"][1])} (0 ms)\n'
        'INFO batch of 2 -> ok (125 ms, 7 ms in the game)\n'
        f'WARNING batch of 1 -> {json.dumps(malformed)} (125 ms); sent one by one\n'
        f'ERROR batch of 1 [{plain}] -> malformed answer {json.dumps(malformed)} (125 ms); not sent again\n'
        'ERROR map area -> wire broke\n'
    ).encode()


@test("the direct legacy action and first batch reuse their wire JSON")
def _():
    ok = {"ok": True}
    direct, stream = bridge_for(logging.INFO, ok)
    bridge, _ = bridge_for(logging.CRITICAL, {"ok": True, "results": [ok, ok]})
    action = {"type": "tool", "name": 'quote" and \\ slash'}
    other = {"type": "work_order"}
    action_text = json.dumps(action, separators=(",", ":"))
    other_text = json.dumps(other, separators=(",", ":"))
    with patch.object(bridge_mod.json, "dumps", wraps=json.dumps) as dumps:
        assert direct.act(action) is ok
        assert bridge._send([(action, None)], host=other) is ok
    assert [call.args[0] for call in dumps.call_args_list if call.kwargs] == [action, action, other]
    assert direct.df.calls + bridge.df.calls == [
        (("ai-bridge", "act", action_text), {}),
        (("ai-bridge", "batch", f"[{action_text},{other_text}]"), {"timeout": 12.0}),
    ]
    assert f"INFO act {action_text} -> " in stream.getvalue()


@test("callbacks can mutate a later action after a batch, oversized single, or fallback")
def _():
    for lead in ("batch", "single", "fallback"):
        first = {"type": "tool"}
        if lead == "single":
            first["text"] = ('"\\' * 100)
        later = {"type": "tool", "details": {"text": "before"}}
        seen = []
        ok = {"ok": True}
        batch = {"ok": True, "results": [ok, ok]}
        refusal = {"ok": False, "rejected": True, "error": "batch refused before it ran"}
        replies = {"batch": [batch, batch], "single": [ok, batch], "fallback": [refusal, ok, ok]}
        bridge, _ = bridge_for(logging.CRITICAL, *replies[lead])

        def changed(reply, error):
            seen.append((reply, error))
            later["details"]["text"] = "after"

        held = {
            "batch": [(first, changed), ({"type": "tool"}, None), (later, None)],
            "single": [(first, changed), (later, None)],
            "fallback": [(first, changed)],
        }[lead]
        host = later if lead == "fallback" else {"type": "work_order"}
        with patch.multiple(bridge_mod, BATCH_MAX_ACTIONS=2, BATCH_MAX_CMDLINE=120):
            assert bridge._send(held, host=host) is ok
        assert seen == [(ok, None)]
        sent = [json.loads(args[2]) for args, _ in bridge.df.calls]
        if lead == "fallback":
            assert sent[0][1]["details"]["text"] == "before"
            assert sent[2]["details"]["text"] == "after"
        else:
            assert sent[1][0]["details"]["text"] == "after"
        assert [args[1] for args, _ in bridge.df.calls] == {
            "batch": ["batch", "batch"], "single": ["act", "batch"], "fallback": ["batch", "act", "act"],
        }[lead]


if __name__ == "__main__":
    finish()
