"""Enforceable Policy SCDs (SCS 0.8, RFC 0004 §1, §5) and RFC 8785 canonical JSON (§4)."""

from __future__ import annotations

import copy

import pytest

from scs_validator.api import validate_scd_data
from scs_validator.digest import CanonicalError, canonical_json

POLICY = {
    "id": "scd:project:policy-controlled-documents",
    "type": "project",
    "kind": "policy",
    "title": "Controlled documents: read-only for AI agents",
    "version": "DRAFT",
    "description": "AI agents may read controlled documents but not change or delete them.",
    "content": {
        "applies_to_roles": ["role:quality-engineer"],
        "permitted_operations": [{"capability": "fetch-data", "resource": "controlled-document"}],
        "forbidden_operations": [
            {"id": "no-delete", "action": "file_delete", "resource": "controlled-document"}
        ],
    },
    "provenance": {"created_by": "quality-lead@example.org", "created_at": "2026-12-15T00:00:00Z"},
}


def check(scd):
    report = validate_scd_data(scd, "policy.yaml")
    errors = [e for r in report.results for e in r.errors]
    infos = [i for r in report.results for i in r.infos]
    return [e.code for e in errors], [i.code for i in infos]


def changed(**content):
    scd = copy.deepcopy(POLICY)
    scd["content"].update(content)
    return scd


def test_the_rfc_example_validates():
    assert check(POLICY) == ([], [])


@pytest.mark.parametrize(
    "content, code",
    [
        ({"forbidden_operations": [{"action": "file_delete"}]}, "SCHEMA_POLICY_INVALID"),
        (
            {"forbidden_operations": [{"id": "No Delete", "action": "file_delete"}]},
            "SCHEMA_POLICY_INVALID",
        ),
        ({"forbidden_operations": [{"id": "x"}]}, "SCHEMA_POLICY_INVALID"),
        ({"forbidden_operations": [{"id": "x", "action": "rm_rf"}]}, "POLICY_ACTION_UNKNOWN"),
        ({"forbidden_operations": [{"id": "x", "action": "unmapped"}]}, "POLICY_ACTION_RESERVED"),
        (
            {
                "forbidden_operations": [
                    {"id": "x", "action": "shell"},
                    {"id": "x", "action": "web_fetch"},
                ]
            },
            "POLICY_RULE_ID_DUPLICATE",
        ),
        (
            {
                "permitted_operations": [
                    {"capability": "write-data", "resource": "r", "requires_approval": True}
                ]
            },
            "POLICY_REQUIRES_APPROVAL",
        ),
        ({"permitted_operations": [{"capability": "fetch-data"}]}, "SCHEMA_POLICY_INVALID"),
        (
            {
                "permitted_operations": [
                    {"capability": "fetch-data", "action": "file_read", "resource": "r"}
                ]
            },
            "SCHEMA_POLICY_INVALID",
        ),
        ({"directives": [{"id": "d1", "text": "Be careful."}]}, None),
    ],
)
def test_content_that_isnt_an_enforceable_policy_is_refused(content, code):
    errors, _ = check(changed(**content))
    assert code in errors if code else errors


def test_a_policy_must_forbid_or_permit_something():
    scd = copy.deepcopy(POLICY)
    scd["content"] = {"applies_to_roles": ["role:quality-engineer"]}
    assert "SCHEMA_POLICY_INVALID" in check(scd)[0]


def test_kind_policy_is_for_project_scds_only():
    scd = copy.deepcopy(POLICY)
    scd["id"], scd["type"] = "scd:meta:policy", "meta"
    assert check(scd)[0] != []


def test_an_advisory_policy_still_validates_and_is_told_it_could_be_enforceable():
    scd = copy.deepcopy(POLICY)
    del scd["kind"]
    assert check(scd) == ([], ["POLICY_KIND_SUGGESTED"])
    scd["content"]["permitted_operations"][0]["requires_approval"] = True
    assert check(scd) == ([], [])


def test_canonical_json_is_rfc_8785():
    assert (
        canonical_json({"b": 1, "a": "é", "c": 1.0, "d": 1e21}) == '{"a":"é","b":1,"c":1,"d":1e+21}'
    )
    for bad in (float("nan"), float("inf"), 2**53):
        with pytest.raises(CanonicalError):
            canonical_json({"x": bad})
