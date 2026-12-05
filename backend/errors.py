"""Typed application errors and standardized API error payloads."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class FieldErrorDetail:
    field: str
    message: str


@dataclass
class AppError(Exception):
    """Domain or HTTP boundary error serialized consistently by the API layer."""

    status_code: int
    code: str
    message: str
    field_errors: list[FieldErrorDetail] = field(default_factory=list)
    extra: dict[str, Any] = field(default_factory=dict)

    def to_payload(self, request_id: str) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "code": self.code,
            "message": self.message,
            "requestId": request_id,
        }
        if self.field_errors:
            payload["fieldErrors"] = [
                {"field": item.field, "message": item.message} for item in self.field_errors
            ]
        if self.extra:
            payload["details"] = self.extra
        return payload
