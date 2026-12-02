from datetime import datetime

from memorymesh import retrieval
from memorymesh.engine import MemoryEngine
from memorymesh.models import Memory


def make(subject, attribute, value, when, context="global", depends_on=None):
    return Memory(subject=subject, attribute=attribute, value=value, valid_from=when,
                  source_reliability=0.9, context=context, depends_on=depends_on or [])


def test_dependency_propagation_is_transitive():
    e = MemoryEngine()
    py = make("Server A", "python_version", "3.10", datetime(2024, 1, 1))
    lib = make("Server A", "numpy_version", "1.26", datetime(2024, 1, 1), depends_on=[py.id])
    job = make("Server A", "nightly_job", "enabled", datetime(2024, 1, 1), depends_on=[lib.id])
    for m in (py, lib, job):
        e.ingest(m)

    result = e.ingest(make("Server A", "python_version", "3.12", datetime(2025, 6, 1)))

    assert e.memories[lib.id].stale
    assert e.memories[job.id].stale
    assert "stale" in result.reason


def test_time_travel():
    e = MemoryEngine()
    e.ingest(make("Server A", "python_version", "3.10", datetime(2024, 1, 1)))
    e.ingest(make("Server A", "python_version", "3.12", datetime(2025, 6, 1)))

    past = retrieval.as_of(e, "Server A", "python_version", datetime(2024, 9, 1))
    now = retrieval.as_of(e, "Server A", "python_version", datetime(2026, 1, 1))
    before = retrieval.as_of(e, "Server A", "python_version", datetime(2023, 1, 1))

    assert [m.value for m in past] == ["3.10"]
    assert [m.value for m in now] == ["3.12"]
    assert before == []


def test_context_aware_retrieval():
    e = MemoryEngine()
    e.ingest(make("Server A", "python_version", "3.10", datetime(2024, 1, 1), context="production"))
    e.ingest(make("Server A", "python_version", "3.12", datetime(2024, 1, 1), context="staging"))

    prod = retrieval.current(e, "Server A", "python_version", context="production")
    assert [m.value for m in prod] == ["3.10"]
