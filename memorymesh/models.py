from datetime import datetime
from enum import Enum
from typing import Optional
from uuid import uuid4

from pydantic import BaseModel, Field


class Status(str, Enum):
    CURRENT = "current"
    HISTORICAL = "historical"
    DISPUTED = "disputed"
    REJECTED = "rejected"


class Decision(str, Enum):
    ADD = "add"
    REPLACE = "replace"
    COEXIST = "coexist"
    MERGE = "merge"
    REJECT = "reject"
    DISPUTE = "dispute"


class Memory(BaseModel):
    id: str = Field(default_factory=lambda: uuid4().hex[:8])
    subject: str
    attribute: str
    value: str
    valid_from: datetime
    valid_to: Optional[datetime] = None
    source: str = "unknown"
    sources: list[str] = []           # every source that reported this fact
    source_reliability: float = 0.5
    confidence: float = 0.5
    context: str = "global"
    depends_on: list[str] = []
    contradicts: list[str] = []       # ids of memories this one conflicts with
    status: Status = Status.CURRENT
    stale: bool = False


class IngestResult(BaseModel):
    decision: Decision
    memory_id: str
    affected_ids: list[str] = []
    reason: str
