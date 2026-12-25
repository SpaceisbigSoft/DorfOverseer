"""(0.113 needs, 3.9) Make contact where DF says "Too hostile" under its row: B y257, Skinneddoor, four runs that pressed the
grey row and stopped on "no topic chosen", each asked again. DF's own no is told as one, and the site is passed over.

    python tests/test_113_needs_contact.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
from test_r47_mission_send import clicks, send, world  # noqa: E402

HOSTILE = ("G.topics_empty = true; local rt = G.env.dfhack.screen.readTile; G.env.dfhack.screen.readTile = function(x, y) "
           "local w = ' Too hostile'; if y == 18 and x >= 96 and x < 96 + #w and rt(97, 17).ch ~= 32 then return {ch = w:byte(x - 95)} end return rt(x, y) end")


@test("'Too hostile' under the row: nothing pressed, reason 'unavailable' with DF's word")
def _():
    env, G = world(HOSTILE)
    r, last = send(env, G)
    assert last.reason == "unavailable" and "Too hostile" in last.why, dict(last)
    assert (101, 17) not in clicks(G)


@test("the topic's own value says no where the text can't tell; OKAY and an unread one are pressed as before")
def _():
    for v, want in ((5, "unavailable"), (0, None), (99, None)):
        env, G = world(f"G.topics_empty = true; local ow = G.open_world; G.open_world = function() ow(); G.screen.diplomacy_topic = {{}}; "
                       f"for i = 0, 16 do G.screen.diplomacy_topic[i] = {v} end end")
        r, last = send(env, G)
        assert last.reason == want, (v, dict(last))


@test("the brain passes such a site over at once and for good")
def _():
    import planner_contact as C
    from planner import Memory, PLANNER_CONFIG
    m, row = Memory(), {"id": 532, "name": "Skinneddoor", "dist": 36, "owner_civ": 286, "relation": "NoContact", "type": "Hamlet"}
    s = {"date": {"year": 257, "tick": 1000, "season": "autumn"}, "missions": {"sites": {"nearest": [row]}, "send": {"last_by_goal": {
        "make_contact": {"goal": "make_contact", "site_id": 532, "result": "stopped", "step": "make_contact", "tick": 900,
                         "reason": "unavailable", "why": "DF offers no contact there: Too hostile"}}}}}
    C.note_contacts(s, m, PLANNER_CONFIG)
    assert C.contact_book(m)["sites"]["532"]["st"] == "failed" and not C.contact_candidates(s, m, PLANNER_CONFIG)


if __name__ == "__main__":
    finish()
