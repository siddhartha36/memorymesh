from datetime import datetime

from memorymesh.engine import MemoryEngine
from memorymesh.models import Decision, Memory, Status


def mem(value, when, reliability=0.9, context="global", source="docs"):
    return Memory(
        subject="Server A", attribute="python_version", value=value,
        valid_from=when, source=source,
        source_reliability=reliability, context=context,
    )


def test_replace_python_upgrade():
    e = MemoryEngine()
    old = mem("3.10", datetime(2024, 1, 1))
    e.ingest(old)
    result = e.ingest(mem("3.12", datetime(2025, 6, 1)))

    assert result.decision == Decision.REPLACE
    assert e.memories[old.id].status == Status.HISTORICAL
    assert e.memories[old.id].valid_to == datetime(2025, 6, 1)
    assert e.memories[result.memory_id].status == Status.CURRENT
    print(result.reason)


def test_coexist_different_context():
    e = MemoryEngine()
    e.ingest(mem("3.10", datetime(2024, 1, 1), context="production"))
    result = e.ingest(mem("3.12", datetime(2024, 1, 1), context="staging"))
    assert result.decision == Decision.COEXIST
    assert all(m.status == Status.CURRENT for m in e.memories.values())


def test_merge_same_value():
    e = MemoryEngine()
    first = mem("3.10", datetime(2024, 1, 1))
    e.ingest(first)
    before = e.memories[first.id].confidence
    result = e.ingest(mem("3.10", datetime(2024, 3, 1)))
    assert result.decision == Decision.MERGE
    assert e.memories[first.id].confidence > before
    assert len(e.memories) == 1


def test_reject_older_information():
    e = MemoryEngine()
    e.ingest(mem("3.12", datetime(2025, 6, 1)))
    result = e.ingest(mem("3.9", datetime(2023, 1, 1)))
    assert result.decision == Decision.REJECT
    assert e.memories[result.memory_id].status == Status.REJECTED


def test_dispute_equal_reliability_same_time():
    e = MemoryEngine()
    e.ingest(mem("3.10", datetime(2024, 1, 1), reliability=0.7))
    result = e.ingest(mem("3.11", datetime(2024, 1, 1), reliability=0.7))
    assert result.decision == Decision.DISPUTE
    assert e.memories[result.memory_id].status == Status.DISPUTED
