from datetime import datetime

from memorymesh import retrieval
from memorymesh.engine import MemoryEngine
from memorymesh.models import Memory


def show(step, title, engine, memory):
    result = engine.ingest(memory)
    print(f"\n[{step}] {title}")
    print(f"    Incoming : {memory.subject} / {memory.attribute} = {memory.value} "
          f"(source: {memory.source}, reliability {memory.source_reliability}, context: {memory.context})")
    print(f"    Decision : {result.decision.value.upper()}")
    print(f"    Reason   : {result.reason}")
    return result


def line(text):
    print("\n" + "=" * 70)
    print(text)
    print("=" * 70)


def main():
    e = MemoryEngine()

    line("PART 1: INGESTING INTENTIONALLY CONFLICTING INFORMATION")

    py310 = Memory(subject="Server A", attribute="python_version", value="3.10",
                   valid_from=datetime(2024, 1, 1), source="infra-docs", source_reliability=0.9)
    show(1, "First fact about Server A", e, py310)

    numpy = Memory(subject="Server A", attribute="numpy_version", value="1.26",
                   valid_from=datetime(2024, 1, 1), source="infra-docs", source_reliability=0.9,
                   depends_on=[py310.id])
    show(2, "A fact that depends on the Python version", e, numpy)

    job = Memory(subject="Server A", attribute="nightly_job", value="enabled",
                 valid_from=datetime(2024, 1, 1), source="infra-docs", source_reliability=0.9,
                 depends_on=[numpy.id])
    show(3, "A fact that depends on the numpy version", e, job)

    show(4, "Duplicate report from a weaker source", e,
         Memory(subject="Server A", attribute="python_version", value="3.10",
                valid_from=datetime(2024, 3, 1), source="team-wiki", source_reliability=0.6))

    show(5, "Same attribute, different context (staging)", e,
         Memory(subject="Server A", attribute="python_version", value="3.12",
                valid_from=datetime(2024, 9, 1), source="staging-notes", source_reliability=0.8,
                context="staging"))

    show(6, "Migration announced by a reliable source", e,
         Memory(subject="Server A", attribute="python_version", value="3.12",
                valid_from=datetime(2025, 6, 1), source="ops-team", source_reliability=0.95))

    show(7, "Old, unreliable blog post surfaces", e,
         Memory(subject="Server A", attribute="python_version", value="3.8",
                valid_from=datetime(2023, 1, 1), source="old-blog", source_reliability=0.3))

    show(8, "Newer but unreliable rumor", e,
         Memory(subject="Server A", attribute="python_version", value="3.13",
                valid_from=datetime(2025, 9, 1), source="chat-rumor", source_reliability=0.4))

    line("PART 2: TIME TRAVEL - WHAT WAS TRUE ON A GIVEN DATE?")
    for when in (datetime(2023, 6, 1), datetime(2024, 9, 1), datetime(2026, 1, 1)):
        found = retrieval.as_of(e, "Server A", "python_version", when, context="production")
        values = [m.value for m in found] or ["nothing recorded"]
        print(f"    On {when.date()} : Python {', '.join(values)}")

    line("PART 3: CONTEXT-AWARE RETRIEVAL")
    for ctx in ("production", "staging"):
        found = retrieval.current(e, "Server A", "python_version", context=ctx)
        print(f"    Current Python in {ctx:<10}: {', '.join(m.value for m in found)}")

    line("PART 4: FULL HISTORY OF python_version")
    for m in retrieval.history(e, "Server A", "python_version"):
        end = m.valid_to.date() if m.valid_to else ("now" if m.status.value == "current" else "-")
        print(f"    {m.value:<5} {m.status.value:<10} {m.valid_from.date()} -> {end}  "
              f"[{m.source}, ctx: {m.context}, conf {m.confidence:.2f}]")

    line("PART 5: MEMORIES FLAGGED STALE BY THE MIGRATION")
    for m in retrieval.stale_memories(e):
        print(f"    {m.attribute} = {m.value} (depends on a replaced fact, needs re-verification)")


if __name__ == "__main__":
    main()
