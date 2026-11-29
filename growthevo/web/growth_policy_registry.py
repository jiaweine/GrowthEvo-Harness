"""Immutable shadow evaluation snapshots and non-deployment review lifecycle."""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
import json
from typing import Any

from .growth_store import GrowthConflict, GrowthMissing, GrowthStore
from .growth_uplift import ShadowUpliftEvaluator


def _digest(value: Any) -> str:
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                             ensure_ascii=False, allow_nan=False).encode()).hexdigest()


class ShadowPolicyRegistry:
    """Scope-owned evidence archive, not a serving model registry or approval authority."""

    def __init__(self, store: GrowthStore, scope: str):
        self.store = store
        self.scope = scope

    @staticmethod
    def _read(tx: Any, version_id: str, *, allow_synthetic: bool) -> dict[str, Any]:
        record = tx.get("shadow_policy_versions", version_id)
        if record is None or (record["synthetic"] and not allow_synthetic):
            raise GrowthMissing("shadow policy version not found")
        if _digest(record["report"]) != record["report_digest"]:
            raise GrowthConflict("shadow evidence digest mismatch")
        review = tx.get("shadow_policy_reviews", version_id)
        if review is None:
            raise GrowthConflict("shadow review history missing")
        return {**record, **review, "promotion_allowed": False, "serving_enabled": False}

    def register(self, version_id: str, target_action_id: str, placement: str, *,
                 synthetic: bool = False) -> dict[str, Any]:
        request = {"target_action_id": target_action_id, "placement": placement,
                   "synthetic": synthetic}

        def write(tx: Any) -> dict[str, Any]:
            previous = tx.get("shadow_policy_versions", version_id)
            if previous is not None:
                if previous["request"] != request:
                    raise GrowthConflict("version identifier reused with different evaluation parameters")
                return self._read(tx, version_id, allow_synthetic=True)
            report = ShadowUpliftEvaluator(self.store, self.scope).evaluate(
                target_action_id, placement, synthetic=synthetic, transaction=tx)
            now = datetime.now(timezone.utc).isoformat()
            record = {"version_id": version_id, "request": request, "synthetic": synthetic,
                      "registered_at": now, "report": report, "report_digest": _digest(report),
                      "model_artifact_available": False}
            tx.put("shadow_policy_versions", version_id, record, new=True)
            tx.put("shadow_policy_reviews", version_id, {
                "status": "pending_review", "revision": 0,
                "history": [{"revision": 0, "action": "registered", "at": now}],
            }, new=True)
            return self._read(tx, version_id, allow_synthetic=True)
        return self.store.run(self.scope, write, write=True)

    def detail(self, version_id: str, *, allow_synthetic: bool = False) -> dict[str, Any]:
        return self.store.run(self.scope, lambda tx: self._read(
            tx, version_id, allow_synthetic=allow_synthetic))

    def list(self, *, offset: int = 0, limit: int = 20,
             allow_synthetic: bool = False) -> dict[str, Any]:
        if offset < 0 or not 1 <= limit <= 100:
            raise ValueError("invalid registry page")

        def read(tx: Any) -> dict[str, Any]:
            records = sorted(
                (row for row in tx.all("shadow_policy_versions")
                 if allow_synthetic or not row["synthetic"]),
                key=lambda row: (row["registered_at"], row["version_id"]), reverse=True)
            items = []
            for row in records[offset:offset + limit]:
                entry = self._read(tx, row["version_id"], allow_synthetic=allow_synthetic)
                report = entry["report"]
                items.append({
                    "version_id": entry["version_id"], "status": entry["status"],
                    "revision": entry["revision"], "registered_at": entry["registered_at"],
                    "source": report["source"], "target_action_id": report["target_action_id"],
                    "placement": report["placement"], "model_version": report["model_version"],
                    "evidence_status": report["status"], "report_digest": entry["report_digest"],
                    "promotion_allowed": False,
                })
            return {"items": items, "total": len(records), "offset": offset, "limit": limit}
        return self.store.run(self.scope, read)

    def review(self, version_id: str, action: str, reason: str, expected_revision: int, *,
               allow_synthetic: bool = False) -> dict[str, Any]:
        if action not in {"acknowledge", "reject", "withdraw"} or not 5 <= len(reason.strip()) <= 1000:
            raise ValueError("invalid review action or reason")

        def write(tx: Any) -> dict[str, Any]:
            record = self._read(tx, version_id, allow_synthetic=allow_synthetic)
            if record["revision"] != expected_revision:
                raise GrowthConflict("review revision changed; reload current version")
            if record["status"] == "withdrawn":
                raise GrowthConflict("withdrawn versions cannot be reopened")
            if action != "withdraw" and record["status"] != "pending_review":
                raise GrowthConflict("version already reviewed")
            if action == "acknowledge" and record["report"]["status"] != "shadow_diagnostic_only":
                raise GrowthConflict("insufficient evidence cannot be acknowledged as evaluated")
            status = {"acknowledge": "reviewed_diagnostic", "reject": "rejected",
                      "withdraw": "withdrawn"}[action]
            revision = expected_revision + 1
            history = record["history"] + [{
                "revision": revision, "action": action, "reason": reason.strip(),
                "at": datetime.now(timezone.utc).isoformat(), "actor_scope": self.scope,
                "report_digest": record["report_digest"],
            }]
            tx.put("shadow_policy_reviews", version_id, {
                "status": status, "revision": revision, "history": history,
            })
            return self._read(tx, version_id, allow_synthetic=allow_synthetic)
        return self.store.run(self.scope, write, write=True)
