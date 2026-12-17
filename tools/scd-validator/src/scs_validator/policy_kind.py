"""Enforceable Policy SCDs (SCS 0.8, RFC 0004 §1, §5).

A Policy SCD with ``kind: policy`` is checked strictly here, after its tier schema: its content
against ``scd/kinds/policy.schema.json``, its actions against the action vocabulary, and its rule
ids for uniqueness. Roles and capability classes are defined elsewhere in the bundle tree, so
``scs compile --target cedar`` checks those.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from jsonschema import Draft202012Validator

from scs_validator.utils import ValidationError, ValidationInfo, ValidationResult

POLICY_SCHEMA = Path("scd") / "kinds" / "policy.schema.json"
VOCABULARY = Path("vocabulary") / "actions-v1.json"
OPERATIONS = ("permitted_operations", "forbidden_operations")


def _load(schema_dir: Path, rel: Path) -> Dict[str, Any]:
    path = schema_dir / rel
    try:
        return dict(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError) as e:
        raise ValidationError(f"Failed to load {rel.as_posix()}: {e}", code="SCHEMA_LOAD_FAILED")


class PolicyKindValidator:
    def __init__(self, schema_dir: Path):
        self.schema_dir = schema_dir
        self._schema: Optional[Dict[str, Any]] = None
        self._actions: Optional[Set[str]] = None
        self._reserved: Set[str] = set()

    @property
    def schema(self) -> Dict[str, Any]:
        if self._schema is None:
            self._schema = _load(self.schema_dir, POLICY_SCHEMA)
        return self._schema

    @property
    def actions(self) -> Set[str]:
        if self._actions is None:
            vocab = _load(self.schema_dir, VOCABULARY)
            entries = [a for a in vocab.get("actions", []) if isinstance(a, dict)]
            self._actions = {str(a["id"]) for a in entries if not a.get("reserved")}
            self._reserved = {str(a["id"]) for a in entries if a.get("reserved")}
        return self._actions

    def validate_scd(
        self, scd: Dict[str, Any], file_path: Optional[str] = None
    ) -> ValidationResult:
        result = ValidationResult("schema")
        scd_id = str(scd.get("id") or "")
        content = scd.get("content")
        if scd.get("kind") != "policy":
            if (
                isinstance(content, dict)
                and any(k in content for k in OPERATIONS)
                and scd.get("type") == "project"
                and self._content_errors(content) == []
            ):
                result.add_info(
                    ValidationInfo(
                        "This Policy SCD would validate as enforceable; add 'kind: policy' to "
                        "compile it with scs compile --target cedar",
                        level="schema",
                        scd_id=scd_id,
                        file_path=file_path,
                        code="POLICY_KIND_SUGGESTED",
                    )
                )
            return result

        def error(message: str, code: str) -> None:
            result.add_error(
                ValidationError(message, scd_id=scd_id, file_path=file_path, code=code)
            )

        if scd.get("type") != "project":
            error(
                "kind: policy is allowed only on a Project SCD (type: project)", "POLICY_KIND_TIER"
            )
            return result
        if not isinstance(content, dict):
            error("kind: policy needs a content mapping", "SCHEMA_POLICY_INVALID")
            return result
        for message, code in self._content_errors(content):
            error(message, code)
        return result

    def _content_errors(self, content: Dict[str, Any]) -> List[tuple]:
        errors: List[tuple] = []
        for key in OPERATIONS:
            for n, op in enumerate(content.get(key) or [], 1):
                if isinstance(op, dict) and "requires_approval" in op:
                    errors.append(
                        (
                            f"{key}[{n}]: requires_approval is not allowed with kind: policy; "
                            "a policy that needs approval stays advisory (RFC 0004 §1)",
                            "POLICY_REQUIRES_APPROVAL",
                        )
                    )
        if errors:
            return errors
        for e in sorted(
            Draft202012Validator(self.schema).iter_errors(content), key=lambda e: list(e.path)
        ):
            where = "/".join(str(p) for p in e.path) or "content"
            errors.append(
                (
                    f"content/{where}: {e.message}" if e.path else f"content: {e.message}",
                    "SCHEMA_POLICY_INVALID",
                )
            )
        if errors:
            return errors
        actions = self.actions
        seen: Set[str] = set()
        for key in OPERATIONS:
            for n, op in enumerate(content.get(key) or [], 1):
                action = op.get("action")
                if action is not None and action in self._reserved:
                    errors.append(
                        (
                            f"{key}[{n}]: the action '{action}' is reserved for runtimes and "
                            "must not appear in a Policy SCD",
                            "POLICY_ACTION_RESERVED",
                        )
                    )
                elif action is not None and action not in actions:
                    errors.append(
                        (
                            f"{key}[{n}]: '{action}' is not in the SCS action vocabulary "
                            f"({', '.join(sorted(actions))})",
                            "POLICY_ACTION_UNKNOWN",
                        )
                    )
                if key == "forbidden_operations":
                    rule = str(op.get("id"))
                    if rule in seen:
                        errors.append(
                            (
                                f"{key}[{n}]: the rule id '{rule}' is used twice in this SCD",
                                "POLICY_RULE_ID_DUPLICATE",
                            )
                        )
                    seen.add(rule)
        return errors
