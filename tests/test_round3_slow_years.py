from pathlib import Path
import sys
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tests'), str(ROOT / 'brain')]

from features import f_showpieces
from harness import finish, need_lua, test
from planner import Memory, PLANNER_CONFIG, note_cycle, plan
from planner_core import Proposal, TICKS_PER_DAY, abs_tick
from test_110_halls_showpieces import due, fort
from test_r2_h8 import chronicle_offer_fixture

DAY = TICKS_PER_DAY


def sample(s, m, tick, fps, cap=100, *, paused=False, cfg=PLANNER_CONFIG):
    s.update(paused=paused, perf={'fps': fps}, game_speed={'cap': cap})
    s['date']['tick'] = tick
    return note_cycle(s, m, cfg)


@test('only sustained running samples count, caps and earlier saves reset the window, and a reload keeps the hold')
def _():
    s, m = fort(), Memory()
    sample(s, m, 0, 100)
    sample(s, m, DAY, 8)
    sample(s, m, DAY, 8)
    unproved = {**s, 'date': {**s['date'], 'tick': DAY * 2}}
    unproved.pop('paused')
    note_cycle(unproved, m)
    sample(s, m, DAY * 2, 8, paused=True)
    sample(s, m, DAY * 3, None)
    book = m.ext['slow_years']
    assert not book.get('holding') and len(book['samples']) == 2, book
    sample(s, m, DAY * 4, 8, cap=60)
    assert len(book['samples']) == 1 and not book.get('holding'), book
    for day in (5, 6):
        sample(s, m, DAY * day, 8, cap=60)
    assert book['holding'] is True
    m = Memory.from_dict(m.to_dict())
    sample(s, m, DAY * 7, 60, cap=60)
    assert m.ext['slow_years']['holding'] is True
    sample(s, m, DAY * 3, 60, cap=60)
    assert not m.ext['slow_years'].get('holding') and len(m.ext['slow_years']['samples']) == 1
    sample(s, m, DAY * 4, 8, cap=60)
    sample(s, m, DAY * 5, 8, cap=60, cfg=dict(PLANNER_CONFIG, game_speed_cap=150))
    assert len(m.ext['slow_years']['samples']) == 1 and m.ext['slow_years']['cap'] == 60


@test('a migrant wave can invalidate a pending recovery streak')
def _():
    s, m = fort(), Memory()
    s['dwarves']['total'] = 75
    for day in (0, 1, 2):
        sample(s, m, day * DAY, 8)
    assert m.ext['slow_years']['holding']
    for day in (3, 4):
        sample(s, m, day * DAY, 31)
    m = Memory.from_dict(m.to_dict())
    s['dwarves']['total'] = 95
    for day in (5, 6):
        sample(s, m, day * DAY, 40)
        assert m.ext['slow_years']['holding']
    sample(s, m, 7 * DAY, 40)
    assert not m.ext['slow_years']['holding']


@test('the slow period leaves routine slots, essentials and active showpieces available')
def _():
    s = fort()
    s['projects']['open'] = [{'id': 1, 'phase': 'dig', 'kind': 'dining'}]
    m = due(last=abs_tick(s) - DAY * 500)
    for i in range(3):
        sample(s, m, i * DAY, 8)
    ctx = SimpleNamespace(memory=m, cfg=PLANNER_CONFIG, traits={'grandeur': 60})
    proposals = [Proposal('build', {'type': 'start_project', 'kind': 'garden'}, '', 5),
                 Proposal('ward', {'type': 'start_project', 'kind': 'hospital', 'ward_zone': 8}, '', 3),
                 Proposal('repair', {'type': 'repair_rooms'}, '', 4),
                 Proposal('landmark', {'type': 'build_blueprint', 'purpose': 'god_hall'}, '', 6),
                 Proposal('landmark_step', {'type': 'landmark_step', 'landmark_id': 44}, '', 6),
                 Proposal('showpieces_resume', {'type': 'landmark_resume', 'landmark_id': 45}, '', 6),
                 Proposal('furnish', {'type': 'furnish_project', 'project_id': 1}, '', 5)]
    notes = []
    f_showpieces.hold_filter(s, ctx, proposals, notes)
    assert 'build' in [p.rule for p in proposals]
    f_showpieces.defer_displays(s, ctx, proposals, notes)
    assert [p.rule for p in proposals] == ['build', 'ward', 'repair', 'landmark_step', 'showpieces_resume', 'furnish']
    assert any('slow' in line for line in notes), notes


@test('normal planning resumes an overdue display after sustained recovery and off uses the old path')
@chronicle_offer_fixture()
def _():
    s = fort(busy=False)
    s['settings']['traits'].update(grandeur=60, wonder=80, verticality=20)
    m = due(last=abs_tick(s) - 500 * DAY)
    off = dict(PLANNER_CONFIG, slow_years_on=False)

    def searches(memory, cfg=PLANNER_CONFIG):
        return [p.action for p in plan(s, memory, cfg)[0] if p.action['type'] == 'blueprint_sites']

    before = searches(m)
    assert before, 'the fort must offer a normal landmark search'
    for i in range(3):
        sample(s, m, DAY * i, 8)
    m = Memory.from_dict(m.to_dict())
    assert not searches(m) and searches(m, off) == before
    sample(s, m, DAY * 3, 90)
    sample(s, m, DAY * 4, 8)
    assert not searches(m)
    for i in (5, 6, 7):
        sample(s, m, DAY * i, 90)
    assert searches(m) == before
    clean = Memory()
    sample(s, clean, DAY * 8, 8, cfg=off)
    assert 'slow_years' not in clean.ext


@test('a start read back from the game is adopted before deferral even if the reply was lost')
def _():
    from planner_design import active_landmark, landmark_request

    s, m = fort(busy=False), due()
    e = active_landmark(m)
    e['since'] = abs_tick(s) - DAY * 500
    s['landmarks'] = {'list': [{'id': 44, 'design_request': landmark_request(e), 'purpose': e['kind'],
                              'status': 'building', 'stage': 'tall_finish', 'project_ids': [102]}]}
    for i in range(3):
        sample(s, m, DAY * i, 8)
    m = Memory.from_dict(m.to_dict())
    actions = [p.action for p in plan(s, m)[0]]
    assert {'type': 'landmark_step', 'landmark_id': 44, 'careful': True} in actions
    assert not any(a['type'] in ('build_blueprint', 'blueprint_sites') for a in actions)
    assert active_landmark(m)['status'] == 'building'


@test('a retried native design request returns its existing project IDs after its site is consumed')
def _():
    need_lua()
    import test_d0_sites as D

    D._reset()
    D.rock_site()
    bp, meta = D.lt(D.descent()), D.meta(design_request='1:1000:0')
    r = D.B.build_landmark(bp, 'S1', meta, D.lt(D.NOW), False)
    assert r.ok and not r.already
    count = D.designated_count()
    retry = D.B.build_landmark(bp, 'S1', meta, D.lt(D.NOW), False)
    assert retry.ok and retry.already and retry.landmark_id == r.landmark_id, dict(retry)
    assert D.lua_list(retry.project_ids) == D.lua_list(r.project_ids) and D.designated_count() == count
    assert D.lua_list(D.B.landmarks_report().list)[0].design_request == '1:1000:0'


if __name__ == '__main__':
    finish()
