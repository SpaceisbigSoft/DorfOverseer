"""(0.114, 2.7) What waiting for DF's saves must show (plain data: the ledger reads it)."""

PACKAGE = "2.7"
SWITCH = "save_wait_on"
TITLE = "DF's saves waited out, nothing asked of the game meanwhile"
EFFECTS = []        # it does nothing in the fort
MEASURES = []       # (perf.jsonl: `save_ms` beside `wait_ms` and `poll_ms`; bridge.log's "did not answer")
DONE = "no batch waits over 1 s for a save, at most one \"did not answer\" a save, `version` asked once a start"
