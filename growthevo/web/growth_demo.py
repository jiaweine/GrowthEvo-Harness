"""Read-only synthetic Customer 360 preview; never used as an API failure fallback."""
from __future__ import annotations

from copy import deepcopy
import json
from typing import Any

from .growth_ops import GrowthOperations
from .growth_seed import seed_records


class DemoCustomerStore:
    """Explicit preview data only. All profile calculations reuse the domain service."""

    def __init__(self) -> None:
        self.records = {(kind, key): payload for kind, key, payload in seed_records()}

    def run(self, scope: str, operation: Any, *, write: bool = False) -> Any:
        if write:
            raise ValueError("customer demo is read-only")
        return operation(self)

    def get(self, kind: str, key: str) -> dict[str, Any] | None:
        return deepcopy(self.records.get((kind, key)))

    def all(self, kind: str) -> list[dict[str, Any]]:
        return [deepcopy(row) for (collection, _), row in sorted(self.records.items()) if collection == kind]

    def for_customer(self, kind: str, customer_id: str) -> list[dict[str, Any]]:
        return [row for row in self.all(kind) if row.get("customer_id") == customer_id]

    def customer_directory(self, *, query: str, origin: str, consent: bool | None,
                           offset: int, limit: int) -> dict[str, Any]:
        rows = self.all("customers")
        term = query.casefold()
        matched = [row for row in rows if origin != "observed"
                   and (consent is None or row["consent"] is consent)
                   and (not term or term in row["customer_id"].casefold()
                        or term in json.dumps(row["attributes"], ensure_ascii=False).casefold())]
        return {"items": matched[offset:offset + limit], "matched": len(matched),
                "offset": offset, "limit": limit,
                "counts": {"total": len(rows), "authorized": sum(row["consent"] for row in rows),
                           "observed": 0, "synthetic": len(rows)}}


def customer_demo_operations() -> GrowthOperations:
    return GrowthOperations(DemoCustomerStore(), "explicit-demo-preview")


def customer_demo_snapshot(operations: GrowthOperations | None = None) -> dict[str, Any]:
    service = operations or customer_demo_operations()
    directory = service.customer_directory(limit=100)
    return {"mode": "demo", "read_only": True, "directory": directory,
            "segments": service.list("segments"),
            "profiles": [service.profile(row["customer_id"]) for row in directory["items"]]}
