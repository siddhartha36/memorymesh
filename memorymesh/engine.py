from .models import Decision, IngestResult, Memory, Status


class MemoryEngine:
    def __init__(self):
        self.memories: dict[str, Memory] = {}

    def _current_matches(self, new: Memory) -> list[Memory]:
        return [
            m for m in self.memories.values()
            if m.subject == new.subject
            and m.attribute == new.attribute
            and m.status == Status.CURRENT
        ]

    def ingest(self, new: Memory) -> IngestResult:
        new.confidence = new.source_reliability
        matches = self._current_matches(new)

        # Nothing known about this subject/attribute yet
        if not matches:
            new.status = Status.CURRENT
            self.memories[new.id] = new
            return IngestResult(
                decision=Decision.ADD, memory_id=new.id,
                reason="No existing memory for this subject and attribute, so it was added.",
            )

        same_context = [m for m in matches if m.context == new.context]

        # Same fact, different context (e.g. staging vs production)
        if not same_context:
            new.status = Status.CURRENT
            self.memories[new.id] = new
            return IngestResult(
                decision=Decision.COEXIST, memory_id=new.id,
                affected_ids=[m.id for m in matches],
                reason=f"Different context ('{new.context}'), so both memories stay valid.",
            )

        old = same_context[0]

        # Same value: duplicate, so strengthen the existing memory
        if old.value == new.value:
            old.confidence = min(1.0, old.confidence + (1 - old.confidence) * new.source_reliability * 0.5)
            return IngestResult(
                decision=Decision.MERGE, memory_id=old.id, affected_ids=[old.id],
                reason=f"Same value already stored, so confidence was raised to {old.confidence:.2f}.",
            )

        # Conflicting value in the same context
        if new.valid_from < old.valid_from:
            return self._reject(new, old, "It is older than the current memory.")

        if new.valid_from > old.valid_from:
            if new.source_reliability >= old.source_reliability:
                return self._replace(new, old)
            return self._dispute(
                new, old,
                f"It is newer, but its source reliability ({new.source_reliability}) "
                f"is lower than the existing one ({old.source_reliability}).",
            )

        # Same timestamp
        if new.source_reliability > old.source_reliability:
            return self._replace(new, old)
        if new.source_reliability < old.source_reliability:
            return self._reject(
                new, old,
                f"Same time, but source reliability {new.source_reliability} "
                f"is lower than {old.source_reliability}.",
            )
        return self._dispute(new, old, "Same time and equal source reliability, so it needs review.")

    def _replace(self, new: Memory, old: Memory) -> IngestResult:
        old.status = Status.HISTORICAL
        old.valid_to = new.valid_from
        new.status = Status.CURRENT
        self.memories[new.id] = new
        stale_ids = self._mark_dependents(old.id)
        reason = (
            f"'{old.value}' is now historical (valid until {new.valid_from.date()}). "
            f"'{new.value}' is current."
        )
        if stale_ids:
            reason += f" Flagged {len(stale_ids)} dependent memory(ies) as possibly stale."
        return IngestResult(
            decision=Decision.REPLACE, memory_id=new.id,
            affected_ids=[old.id] + stale_ids, reason=reason,
        )

    def _reject(self, new: Memory, old: Memory, why: str) -> IngestResult:
        new.status = Status.REJECTED
        self.memories[new.id] = new
        return IngestResult(
            decision=Decision.REJECT, memory_id=new.id, affected_ids=[old.id],
            reason=f"Rejected '{new.value}'. {why}",
        )

    def _dispute(self, new: Memory, old: Memory, why: str) -> IngestResult:
        new.status = Status.DISPUTED
        self.memories[new.id] = new
        return IngestResult(
            decision=Decision.DISPUTE, memory_id=new.id, affected_ids=[old.id],
            reason=f"Disputed '{new.value}' against '{old.value}'. {why}",
        )

    def _mark_dependents(self, changed_id: str) -> list[str]:
        """Flag every memory that depends on changed_id (directly or indirectly) as stale."""
        flagged = []
        queue = [changed_id]
        while queue:
            current = queue.pop()
            for m in self.memories.values():
                if current in m.depends_on and not m.stale:
                    m.stale = True
                    flagged.append(m.id)
                    queue.append(m.id)
        return flagged
