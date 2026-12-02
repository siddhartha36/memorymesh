from datetime import datetime

from memorymesh.engine import MemoryEngine
from memorymesh.nlp import answer_question, parse_statement


def test_parse_migration_sentence():
    m = parse_statement("Server A migrated to Python 3.12", datetime(2025, 6, 1),
                        known_subjects=["Server A"])
    assert (m.subject, m.attribute, m.value) == ("Server A", "python_version", "3.12")


def test_parse_context_date_and_case():
    m = parse_statement("server a now uses Python 3.11 in staging on 2025-03-01",
                        datetime(2025, 1, 1), known_subjects=["Server A"])
    assert m.subject == "Server A"
    assert m.context == "staging"
    assert m.valid_from == datetime(2025, 3, 1)


def test_parse_possessive_and_unknown():
    m = parse_statement("Server A's owner is Priya", datetime(2025, 1, 1))
    assert (m.attribute, m.value) == ("owner", "Priya")
    assert parse_statement("hello there", datetime(2025, 1, 1)) is None


def test_end_to_end_questions():
    e = MemoryEngine()
    e.ingest(parse_statement("Server A uses Python 3.10", datetime(2024, 1, 1), "docs", 0.9, []))
    e.ingest(parse_statement("Server A migrated to Python 3.12", datetime(2025, 6, 1), "ops", 0.95,
                             ["Server A"]))
    assert "3.12" in answer_question(e, "What Python version does Server A run?")
    assert "3.10" in answer_question(e, "What Python did Server A use on 2024-09-01?")
    assert "3.10" in answer_question(e, "Show the history of Server A python")
