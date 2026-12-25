"""0.112 clear-out, step 1: the back-off of the AI's calls lives in backends.py, so the
chronicle and the connection check need nothing of the old strategist."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
CODE = """
import sys
sys.path.insert(0, 'brain')
sys.modules['strategist'] = sys.modules['review'] = None      # an import of either raises
import check_ai, storyteller
from backends import RateLimited, backoff_active, note_failure, note_success
class M: ai_backoff = {}
m = M()
assert backoff_active(m, 0) is None
bo = note_failure(m, 1000, RateLimited('limit'))
assert bo['rate_limited'] and bo['wait_days'] >= 7 and backoff_active(m, 1001) is bo
assert note_failure(m, 1000, RuntimeError('x'))['fails'] == 2
assert note_success(m) == {'fails': 2, 'since': 1000} and backoff_active(m, 1001) is None
assert check_ai.answered('```json\\n{"note":"connection works","actions":[]}\\n```')
for bad in ('', None, 'no', '{"note": 1}', '[]', '{x}'):
    assert not check_ai.answered(bad), bad
"""


def test_no_strategist_needed():
    r = subprocess.run([sys.executable, "-c", CODE], cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-900:]


def test_the_reviews_use_the_same_record():
    import backends
    import review
    assert review.note_failure is backends.note_failure and review.backoff_active is backends.backoff_active


if __name__ == "__main__":
    test_no_strategist_needed()
    test_the_reviews_use_the_same_record()
    print("2 passed, 0 failed")
