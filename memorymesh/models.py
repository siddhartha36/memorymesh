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
    subject: str                      # e.g. "Server A"
    attribute: str                    # e.g. "python_version"
    value: str                        # e.g. "3.10"
    valid_from: datetime
    valid_to: Optional[datetime] = None
    source: str = "unknown"
    source_reliability: float = 0.5   # 0.0 to 1.0
    confidence: float = 0.5           # 0.0 to 1.0
    context: str = "global"           # e.g. "production", "staging"
    depends_on: list[str] = []        # ids of other memories
    status: Status = Status.CURRENT
    stale: bool = False


class IngestResult(BaseModel):
    decision: Decision
    memory_id: str
    affected_ids: list[str] = []
    reason: str
