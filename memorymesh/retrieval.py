from datetime import datetime
from typing import Optional

from .engine import MemoryEngine
from .models import Memory, Status


def current(engine: MemoryEngine, subject: str, attribute: Optional[str] = None,
            context: Optional[str] = None) -> list[Memory]:
    """Currently valid memories. A context query also returns 'global' memories."""
    results = []
    for m in engine.memories.values():
        if m.subject != subject or m.status != Status.CURRENT:
            continue
        if attribute and m.attribute != attribute:
            continue
        if context and m.context not in (context, "global"):
            continue
        results.append(m)
    return results


def as_of(engine: MemoryEngine, subject: str, attribute: str, when: datetime,
          context: Optional[str] = None) -> list[Memory]:
    """Time travel: what was true on a given date?"""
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
    return results


def history(engine: MemoryEngine, subject: str, attribute: str) -> list[Memory]:
    """Full timeline for one fact, oldest first, including rejected and disputed entries."""
    items = [m for m in engine.memories.values()
             if m.subject == subject and m.attribute == attribute]
    return sorted(items, key=lambda m: m.valid_from)


def stale_memories(engine: MemoryEngine) -> list[Memory]:
    return [m for m in engine.memories.values() if m.stale]
