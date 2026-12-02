from datetime import datetime
from typing import Optional

from .engine import MemoryEngine
from .models import Memory, Status


def _prefer_specific(results, context):
    if not context:
        return results
    best = {}
    for m in results:
        key = (m.subject, m.attribute)
        if key not in best or (m.context == context and best[key].context != context):
            best[key] = m
    return list(best.values())


def current(engine: MemoryEngine, subject: str, attribute: Optional[str] = None,
            context: Optional[str] = None) -> list[Memory]:
    results = []
    for m in engine.memories.values():
        if m.subject != subject or m.status != Status.CURRENT:
            continue
        if attribute and m.attribute != attribute:
            continue
        if context and m.context not in (context, "global"):
            continue
        results.append(m)
    return _prefer_specific(results, context)


def as_of(engine: MemoryEngine, subject: str, attribute: str, when: datetime,
          context: Optional[str] = None) -> list[Memory]:
    results = []
    for m in engine.memories.values():
        if m.subject != subject or m.attribute != attribute:
            continue
        if m.status not in (Status.CURRENT, Status.HISTORICAL):
            continue
        if context and m.context not in (context, "global"):
            continue
        if m.valid_from <= when and (m.valid_to is None or when < m.valid_to):
            results.append(m)
    return _prefer_specific(results, context)


def history(engine: MemoryEngine, subject: str, attribute: str) -> list[Memory]:
    items = [m for m in engine.memories.values()
             if m.subject == subject and m.attribute == attribute]
    return sorted(items, key=lambda m: m.valid_from)


def stale_memories(engine: MemoryEngine) -> list[Memory]:
    return [m for m in engine.memories.values() if m.stale]
