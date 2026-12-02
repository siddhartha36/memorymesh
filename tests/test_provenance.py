from datetime import datetime

from memorymesh.engine import MemoryEngine
from memorymesh.models import Decision, Memory


def make(value, when, source, reliability):
    return Memory(subject="Server A", attribute="python_version", value=value,
                  valid_from=when, source=source, source_reliability=reliability)


def test_merge_tracks_all_sources():
    e = MemoryEngine()
    first = make("3.10", datetime(2024, 1, 1), "infra-docs", 0.9)
    e.ingest(first)
    e.ingest(make("3.10", datetime(2024, 3, 1), "team-wiki", 0.6))
    assert e.memories[first.id].sources == ["infra-docs", "team-wiki"]


def test_independent_source_boosts_more_than_repeat():
    a, b = MemoryEngine(), MemoryEngine()
    m1 = make("3.10", datetime(2024, 1, 1), "docs", 0.7)
    m2 = make("3.10", datetime(2024, 1, 1), "docs", 0.7)
    a.ingest(m1)
    b.ingest(m2)
    a.ingest(make("3.10", datetime(2024, 2, 1), "wiki", 0.7))
    b.ingest(make("3.10", datetime(2024, 2, 1), "docs", 0.7))
    assert a.memories[m1.id].confidence > b.memories[m2.id].confidence


def test_dispute_links_to_conflicting_memory():
    e = MemoryEngine()
    current = make("3.12", datetime(2025, 6, 1), "ops", 0.95)
    e.ingest(current)
    result = e.ingest(make("3.13", datetime(2025, 9, 1), "rumor", 0.4))
    assert result.decision == Decision.DISPUTE
    assert e.memories[result.memory_id].contradicts == [current.id]
    assert result.memory_id in e.memories[current.id].contradicts
