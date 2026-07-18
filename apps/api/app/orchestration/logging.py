from __future__ import annotations

import logging
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import UUID


@dataclass(slots=True)
class ExecutionRecord:
    execution_id: UUID
    request_id: UUID
    agent_name: str
    step_name: str
    status: str
    started_at: str
    finished_at: str
    payload_summary: dict[str, Any]


class ExecutionLogger:
    def __init__(self, logger: logging.Logger | None = None) -> None:
        self._logger = logger or logging.getLogger("veloq.execution")

    def log(self, record: ExecutionRecord) -> None:
        self._logger.info("agent_execution", extra={"record": asdict(record)})


def get_execution_logger() -> ExecutionLogger:
    return ExecutionLogger()


def utc_now() -> str:
    return datetime.now(UTC).isoformat()
