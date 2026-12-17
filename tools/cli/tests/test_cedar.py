"""scs compile --target cedar: enforceable Policy SCDs to Cedar (SCS 0.8, RFC 0004 §3)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from click.testing import CliRunner

from scs_tools.cli import cli

cedarpy = pytest.importorskip("cedarpy")
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "enforceable-policy"
POLICY = Path("context/project/policy-controlled-documents.yaml")
ROLES = Path("context/meta/quality-roles.yaml")
SCD = "scd:project:policy-controlled-documents"


@pytest.fixture
def ws(tmp_path: Path, monkeypatch) -> Path:
    shutil.copytree(FIXTURE, tmp_path / "ws")
    monkeypatch.chdir(tmp_path / "ws")
    return tmp_path / "ws"


def cedar(*args: str):
    return CliRunner().invoke(
        cli, ["compile", "bundles/project-bundle.yaml", "--target", "cedar", "--allow-draft", *args]
    )


def edit(path: Path, old: str, new: str) -> None:
    text = path.read_text()
    assert old in text
    path.write_text(text.replace(old, new))


def test_the_rfc_example_compiles_to_the_rfcs_policies(ws: Path):
    result = cedar("--stdout")
    assert result.exit_code == 0, result.output
    digest = result.stderr.split("source digest ")[1].split()[0]
    assert result.stdout == f"""@id("{SCD}#only:controlled-document")
@source_digest("{digest}")
forbid (principal, action, resource) when {{
  principal.roles.contains("role:quality-engineer") &&
  context has resource && context.resource == "controlled-document" &&
  !(context has capability && context.capability == "fetch-data")
}};

@id("{SCD}#no-delete")
@source_digest("{digest}")
forbid (principal, action == Action::"file_delete", resource) when {{
  principal.roles.contains("role:quality-engineer") &&
  context has resource && context.resource == "controlled-document"
}};
"""
    assert "not a verified version" in result.stderr


def test_it_writes_the_schema_and_policies_and_the_same_release_gives_the_same_bytes(ws: Path):
    first = cedar("--json")
    assert first.exit_code == 0, first.output
    out = next((ws / "dist").iterdir())
    names = sorted(p.name for p in out.iterdir())
    assert names == ["scs-policies.cedar", "scs.cedarschema"]
    before = {p.name: p.read_bytes() for p in out.iterdir()}
    assert cedar().exit_code == 0
    assert {p.name: p.read_bytes() for p in out.iterdir()} == before
    checked = cedarpy.validate_policies(
        before["scs-policies.cedar"].decode(), before["scs.cedarschema"].decode()
    )
    assert checked.validation_passed


def decide(policies: str, roles, action: str, context: dict) -> str:
    permit_all = '@id("runtime#allow")\npermit (principal, action, resource);\n'
    entities = [
        {
            "uid": {"__entity": {"type": "Principal", "id": "p"}},
            "attrs": {"roles": roles},
            "parents": [],
        }
    ]
    request = {
        "principal": 'Principal::"p"',
        "action": f'Action::"{action}"',
        "resource": 'Resource::"r"',
        "context": context,
    }
    return cedarpy.is_authorized(request, permit_all + policies, entities).decision.name


def test_cedar_decides_as_the_rfc_describes(ws: Path):
    policies = cedar("--stdout").stdout
    qe = ["role:quality-engineer"]
    doc = {"resource": "controlled-document"}
    assert decide(policies, qe, "file_read", {**doc, "capability": "fetch-data"}) == "Allow"
    assert decide(policies, qe, "file_write", {**doc, "capability": "write-data"}) == "Deny"
    assert decide(policies, qe, "file_delete", {**doc, "capability": "fetch-data"}) == "Deny"
    assert decide(policies, qe, "file_write", {"resource": "notes"}) == "Allow"
    assert decide(policies, ["role:other"], "file_delete", doc) == "Allow"


def test_reordering_rules_changes_no_rule_id(ws: Path):
    edit(
        ws / POLICY,
        "  forbidden_operations:\n",
        "  forbidden_operations:\n    - id: no-shell\n      action: shell\n",
    )
    before = cedar("--json")
    text = (ws / POLICY).read_text()
    first, second = (
        "    - id: no-shell\n      action: shell\n",
        "    - id: no-delete\n      action: file_delete\n      resource: controlled-document\n",
    )
    (ws / POLICY).write_text(text.replace(first + second, second + first))
    after = cedar("--json")

    def ids(r):
        return sorted(json.loads(r.stdout)["result"]["rule_ids"])

    assert (
        ids(before)
        == ids(after)
        == [f"{SCD}#no-delete", f"{SCD}#no-shell", f"{SCD}#only:controlled-document"]
    )


def test_a_role_or_capability_class_nobody_defined_is_refused(ws: Path):
    edit(
        ws / POLICY, "applies_to_roles: [role:quality-engineer]", "applies_to_roles: [role:auditor]"
    )
    edit(ws / POLICY, "capability: fetch-data", "capability: sign-record")
    result = cedar("--stdout")
    assert result.exit_code != 0
    assert (
        "role:auditor' is not defined" in result.output
        and "'sign-record' is not a default class" in result.output
    )


def test_a_domain_defined_capability_class_is_accepted(ws: Path):
    edit(ws / POLICY, "capability: fetch-data", "capability: sign-record")
    edit(
        ws / ROLES,
        "  roles:\n",
        "  capabilities:\n    - id: capability:sign-record\n      name: Sign a record\n"
        "      description: Apply an electronic signature.\n  roles:\n",
    )
    assert cedar("--stdout").exit_code == 0


def test_a_bundle_without_enforceable_policy_has_nothing_to_compile(ws: Path):
    edit(ws / POLICY, "kind: policy\n", "")
    result = cedar("--stdout")
    assert result.exit_code != 0 and "no enforceable Policy SCDs" in result.output


def test_enforceable_policy_never_enters_the_runtime_artifact(ws: Path):
    result = CliRunner().invoke(
        cli, ["compile", "bundles/project-bundle.yaml", "--allow-draft", "--stdout"]
    )
    assert "policy-controlled-documents" not in result.output
