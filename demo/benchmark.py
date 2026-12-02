import time
from datetime import datetime, timedelta

from memorymesh.engine import MemoryEngine
from memorymesh.models import Memory
from memorymesh.nlp import answer_question

e = MemoryEngine()
N = 1000
base = datetime(2020, 1, 1)

t0 = time.perf_counter()
for i in range(N):
    e.ingest(Memory(subject=f"Server {i % 50}", attribute="python_version",
                    value=f"3.{i % 14}", valid_from=base + timedelta(days=i),
                    source="bench", source_reliability=0.9))
ingest_ms = (time.perf_counter() - t0) / N * 1000

t0 = time.perf_counter()
for _ in range(N):
    answer_question(e, "What Python version does Server 7 run?")
ask_ms = (time.perf_counter() - t0) / N * 1000

print(f"Memories stored : {len(e.memories)}")
print(f"Avg ingest      : {ingest_ms:.3f} ms per fact")
print(f"Avg question    : {ask_ms:.3f} ms per question")
