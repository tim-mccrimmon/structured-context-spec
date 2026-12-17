# SCS 0.8.0 Release Notes

**Status:** released &nbsp;|&nbsp; **Spec version:** 0.8.0

SCS 0.8.0 makes Policy SCDs enforceable in a common way (RFC 0004, `rfcs/RFC-0004-enforceable-policy.md`),
without SCS taking on enforcement itself. It is additive: SCDs and bundles written for 0.7
validate and compile unchanged, and no content digest changes.

Specification: `spec/0.8/`, with the new `spec/0.8/enforceable-policy.md`. Migration:
`docs/MIGRATION-0.8.0.md`.

## Added

- **Enforceable Policy SCDs.** A Policy SCD with a top-level `kind: policy` is enforceable. Its
  content is validated strictly against `schema/scd/kinds/policy.schema.json`. It only ever
  forbids: what is allowed in the first place is the runtime's decision. It applies to roles, or
  to everyone the bundle governs. `requires_approval` is not allowed with `kind: policy`, so a
  policy that needs approval stays advisory.
- **Stable rule ids.** Each `forbidden_operations` entry carries an `id` written by the author,
  and its rule is `<SCD id>#<id>`. The restriction derived from a resource in
  `permitted_operations` is `<SCD id>#only:<resource>`. Reordering entries changes no id, so
  records and reports that name a rule keep pointing at the same one across releases.
- **Action vocabulary, version 1** (`schema/vocabulary/actions-v1.json`): `shell`, `file_read`,
  `file_write`, `file_delete`, `web_fetch`, `web_search`, `mcp_call`, `agent_delegate` and
  `model_call`. `unmapped` is reserved for runtimes. Policies name actions alongside capability
  classes. The vocabulary changes only with an SCS version.
- **Cedar compile target.** `scs compile --target cedar` writes `scs.cedarschema` and
  `scs-policies.cedar`: one `forbid` policy per rule, annotated with `@id` and
  `@source_digest`.
  - Roles and capability classes must be defined in the bundle tree.
  - The output is checked with a Cedar validator before it is written. Install it with
    `pip install 'scs-tools[cedar]'`; it uses `cedarpy`, which wraps the Rust Cedar engine.
  - CI also checks the output with the official Cedar CLI.
  - Enforceable policies never enter the runtime artifact.
- **Diagnostics:**
  - `SCHEMA_POLICY_INVALID`
  - `POLICY_KIND_TIER`
  - `POLICY_REQUIRES_APPROVAL`
  - `POLICY_ACTION_UNKNOWN`
  - `POLICY_ACTION_RESERVED`
  - `POLICY_RULE_ID_DUPLICATE`
  - `POLICY_KIND_SUGGESTED` (info): an advisory Policy SCD would validate as enforceable.

## Changed

- **Canonical JSON is RFC 8785**, the JSON Canonicalization Scheme (`bundle-format.md` §7.6).
  For every document 0.7 could version it gives the same bytes as 0.7's rule, so no digest
  changes. A value with no canonical form (NaN or infinity, an integer outside ±(2^53 − 1), a
  lone surrogate) is refused.
- **Decision references.** A runtime that enforces compiled policy should record, with each
  decision, the release's content digest and the ids of the SCS policies that forbade the call
  (`enforceable-policy.md` §4).
- **Versions.** `scs-validator` and `scs-tools` are 0.8.0. Machine output and new intake records
  report `scs_version: 0.8.0`. The runtime artifact format stays `scs_runtime: "0.7"`.

## Install

```bash
U=https://github.com/tim-mccrimmon/structured-context-spec/releases/download/v0.8.0
pip install $U/scs_validator-0.8.0-py3-none-any.whl $U/scs_tools-0.8.0-py3-none-any.whl
pip install cedarpy   # only for scs compile --target cedar
```
