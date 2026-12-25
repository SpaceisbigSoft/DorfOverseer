"""(0.112, 2.7) What the direct line to the game must show (plain data: the ledger reads it)."""

PACKAGE = "2.7"
SWITCH = "direct_line_on"
TITLE = "The game asked over its own port, no program started for each call"
EFFECTS = []        # it does nothing in the fort
MEASURES = []       # (perf.jsonl: `direct` beside `calls` + `polls`, `wait_ms`, `poll_ms`)
DONE = "nearly every call of a game day direct, a poll under 20 ms (33-67 ms on 25 Dec), no call failed that dfhack-run would have carried"
