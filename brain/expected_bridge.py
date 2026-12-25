"""(F4) The ai-bridge version this Python code was released with.

(0.110) The one place the version is set, by `python tools/release_prep.py
<version>`; the marks in lua/*.lua are written from it (tools/merge_up.py), never
by hand. They stay in each file: a mark is how the bridge sees a file a delivery
left behind. tests/test_f4_read_guard.py fails when this differs from
lua/ai-bridge.lua's BRIDGE_VERSION, test_109_v1-preflight when any mark does. Bridge.state() compares every full
report's bridge_version (and its stale parts, when the report lists them)
with it: on a mismatch the Lua was reloaded but this Python was not (the
keepers restart it), so nothing is acted on until the keeper is restarted.
"""

EXPECTED_BRIDGE_VERSION = "0.109.5"
