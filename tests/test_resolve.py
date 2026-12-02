from datetime import datetime

import pytest

from memorymesh import retrieval
from memorymesh.engine import MemoryEngine
from memorymesh.models import Decision, Memory, Status


def make(attribute, value, when, source, reliability, depends_on=None):
    return Memory(subject="Server A", attribute=attribute, value=value, valid_from=when,
                  source=source, source_reliability=reliability, depends_on=depends_on or [])


def setup():
    e = MemoryEngine()
    current = make("python_version", "3.12", datetime(2025, 6, 1), "ops", 0.95)
    dependent = make("numpy_version", "1.26", datetime(2025, 6, 1), "ops", 0.95, [current.id])
    e.ingest(current)
    e.ingest(dependent)
    disputed = make("python_version", "3.13", datetime(2025, 9, 1), "rumor", 0.4)
    assert e.ingest(disputed).decision == Decision.DISPUTE
    return e, current, dependent, disputed


def test_accept_dispute_replaces_current():
    e, current, dependent, disputed = setup()
    r = e.resolve(disputed.id, accept=True)
    assert r.decision == Decision.REPLACE
    assert e.memories[disputed.id].status == Status.CURRENT
    assert e.memories[current.id].status == Status.HISTORICAL
    assert e.memories[current.id].valid_to == datetime(2025, 9, 1)
    assert e.memories[dependent.id].stale
    now = retrieval.as_of(e, "Server A", "python_version", datetime(2026, 1, 1))
    assert [m.value for m in now] == ["3.13"]


def test_reject_dispute_keeps_current():
    e, current, dependent, disputed = setup()
    r = e.resolve(disputed.id, accept=False)
    assert r.decision == Decision.REJECT
    assert e.memories[disputed.id].status == Status.REJECTED
    assert e.memories[current.id].status == Status.CURRENT
    assert not e.memories[dependent.id].stale


def test_only_disputed_can_be_resolved():
    e, current, dependent, disputed = setup()
    with pytest.raises(ValueError):
        e.resolve(current.id, accept=True)
