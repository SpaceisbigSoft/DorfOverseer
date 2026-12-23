"""(0.106) trade and the called migrant waves: brain/planner_trade_terms.py and
brain/planner_migrant_calls.py plugged into the planner."""

from planner_migrant_calls import DEFAULTS as CALL_DEFAULTS, calls_journal
from planner_trade_terms import (DEFAULTS, first_goods_filter, first_goods_rule, note_trade, record_first_goods, record_trade, trade_journal,
                                 trade_terms_rule)


def _record(action, reply, memory, now):
    from planner_config import PLANNER_CONFIG
    record_trade(action, reply, memory, now, PLANNER_CONFIG)
    record_first_goods(action, reply, memory, now)


FEATURE = {
    "name": "trade",
    "config": {**DEFAULTS, **CALL_DEFAULTS},
    "rules": [("needs", trade_terms_rule), ("works", first_goods_rule), ("filter", first_goods_filter)],
    "classes": {"trade_terms": "survival", "migrant_call": "survival", "first_goods": "expansion"},
    "words": {"trade_terms": "set the terms the fort trades by"},
    "themes": {"first_goods": "trade with the caravans", "trade_terms": "trade with the caravans", "migrant_call": "call for migrants"},
    "no_cooldown": ["trade_terms"],     # time stands still while the trade screen is open
    "limit_exempt": ["trade_terms"],
    "note_cycle": note_trade,
    "record": _record,
    "journal": lambda s, memory: trade_journal(memory) + calls_journal(memory),
}
