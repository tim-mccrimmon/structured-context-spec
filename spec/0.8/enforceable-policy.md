# SCS 0.8.0 — Enforceable Policy

**Version:** 0.8.0 (Draft)
**Source:** RFC 0004 (accepted 2026-12-17)

A Policy SCD (`project-tier.md` §5.7) records which roles may use which tool capabilities. In 0.7
it was advisory: each runtime enforced it its own way. SCS 0.8 makes a Policy SCD enforceable in a
common way, without SCS taking on enforcement itself (`any-ai-actor-model.md` §3.4). It adds a
fixed **action vocabulary**, a **Cedar compile target** with stable rule ids, and **RFC 8785** as the
canonical JSON behind every digest (`bundle-format.md` §7.6).

SCS stays static context owned by roles. Who may use which AI systems and tools, who holds a
role, and how real tool names map onto actions change far more often, name people or assets, and
belong to the runtime.

## Example

A quality team writes a standing rule: quality engineers may read controlled documents, but not
change them through an AI agent.

```yaml
id: scd:project:policy-controlled-documents
type: project
kind: policy
title: "Controlled documents: read-only for AI agents"
version: "DRAFT"
concept: concept:document-control
description: >
  AI agents may read controlled documents but not change or delete them.
content:
  applies_to_roles: [role:quality-engineer]
  permitted_operations:
    - capability: fetch-data
      resource: controlled-document
  forbidden_operations:
    - id: no-delete
      action: file_delete
      resource: controlled-document
provenance:
  created_by: quality-lead@example.org
  created_at: "2026-12-15T00:00:00Z"
```

`kind: policy` marks the SCD as enforceable. Its content is validated strictly, and
`scs compile --target cedar` turns it into Cedar policies, each with an `@id` that names this SCD.
The policies only ever forbid: an enforceable Policy SCD narrows what a runtime would otherwise
allow and never grants anything. What is allowed in the first place is the runtime's decision.

When a runtime denies a call because of this rule, it records the release's content digest and
the rule id `scd:project:policy-controlled-documents#no-delete`. An auditor can recompute the digest from
the tagged release, find the rule, and see it is the one the QMS approved.

## 1. Enforceable Policy SCDs

A Policy SCD MAY carry a top-level `kind: policy`, which means the SCD is enforceable. Such an SCD MUST have `type: project`, MUST NOT
carry `directives`, `prohibitions` or `facts` (it is never compiled into the runtime artifact), and
its `content` MUST validate against `schema/scd/kinds/policy.schema.json`, which is closed:

```yaml
content:
  applies_to_roles: [role:<name>, ...]     # optional; omitted = everyone the bundle governs
  permitted_operations:                    # optional
    - capability: <capability class>       # one of capability or action
      action: <action>
      resource: <string>                   # required
  forbidden_operations:                    # optional
    - id: <rule id>                        # required; unique within the SCD
      capability: <capability class>       # at least one of capability, action, resource
      action: <action>
      resource: <string>
```

At least one of `permitted_operations` and `forbidden_operations` MUST be present. `role:` values
MUST be defined by a meta-tier SCD (`content.roles`) in the bundle tree being compiled. `requires_approval` (0.7) is not
allowed with `kind: policy` (decided 2026-12-17): Cedar allows or denies and can't pause a call
for approval. A Policy SCD that needs approval stays advisory. An "allow with approval" outcome
may come in a later version, once a runtime can carry it out.

A Policy SCD without `kind` keeps its 0.7 meaning: advisory and not compiled.

**Semantics**, for the principals the policy applies to:

- each `forbidden_operations` entry forbids every call matching it;
- for each `resource` named in `permitted_operations`, every call on that resource whose action
  and capability are not listed for it is forbidden.

An enforceable Policy SCD never permits. Calls that match none are decided by the runtime alone.

**Rule ids** (decided 2026-12-17). Each compiled rule has an id that stays the same across releases
for as long as the rule exists, so records, reports and anything else that names a rule keep
pointing at the same one:

- a `forbidden_operations` entry's rule is `<SCD id>#<id>`, where `id` is written by the author,
  matches `^[a-z0-9][a-z0-9-]*$` and is unique within the SCD;
- the restriction derived from a `resource` in `permitted_operations` is `<SCD id>#only:<resource>`.

Reordering the entries changes no id. Changing what a rule means while keeping its id is allowed,
and the release digest still tells the two versions apart; giving it a new id is clearer.

**Roles.** SCS names roles; it never says who holds them. A runtime resolves a principal's roles
from its own records. A Policy SCD with no `applies_to_roles` applies to every principal the
Domain or Project governs.

## 2. Action vocabulary, version 1

| Action | Means |
|---|---|
| `shell` | Run a command |
| `file_read` | Read a file |
| `file_write` | Create or change a file |
| `file_delete` | Delete a file |
| `web_fetch` | Fetch a URL |
| `web_search` | Search the web |
| `mcp_call` | Call a tool on an MCP server |
| `agent_delegate` | Hand work to a sub-agent |
| `model_call` | Call a model |
| `unmapped` | A call the runtime could not classify; reserved, MUST NOT appear in a Policy SCD |

The vocabulary is published as `schema/vocabulary/actions-v1.json`. Adding an action needs a new
SCS version; a domain MUST NOT extend it. Capability classes (`any-ai-actor-model.md` §3.3) stay
extendable by a domain as in 0.7. A runtime classifies each call into one action and, where it can,
a capability class and resource; how it does so is outside SCS.

## 3. Cedar compile target (ISS-083)

`scs compile --target cedar <bundle>` emits, deterministically for a given release:

- `scs.cedarschema`: a `Principal` type with a `roles` set attribute; one Cedar action per
  vocabulary action; a `Resource` type; and a context record with `capability` and `resource`
  (strings, optional).
- `scs-policies.cedar`: one `forbid` policy per restriction, in the order written, each annotated
  `@id` with its rule id (§1) and `@source_digest("<content digest>")`.

Example output for the guide-level SCD:

```cedar
@id("scd:project:policy-controlled-documents#only:controlled-document")
forbid (principal, action, resource)
when {
  principal.roles.contains("role:quality-engineer") &&
  context has resource && context.resource == "controlled-document" &&
  !(context has capability && context.capability == "fetch-data")
};

@id("scd:project:policy-controlled-documents#no-delete")
forbid (principal, action == Action::"file_delete", resource)
when {
  principal.roles.contains("role:quality-engineer") &&
  context has resource && context.resource == "controlled-document"
};
```

The compiler MUST validate its output against the emitted schema with a Cedar validator and refuse
to emit an invalid policy set. The reference tools write the two files to
`dist/<bundle>-<version>-cedar/` and check them with `cedarpy`, installed with
`pip install 'scs-tools[cedar]'`; their CI also checks the output with the official Cedar CLI. A
DRAFT bundle compiles only with `--allow-draft`, and its policies carry the digest of the current
content, which no approval can cite. A runtime adds its own `permit` policies; because a Cedar `forbid`
always overrides a `permit`, an SCS policy can only narrow what the runtime allows.

## 4. Canonical JSON and decision references (ISS-086)

SCS 0.8 adopts **RFC 8785, the JSON Canonicalization Scheme**, as the canonical form in
`bundle-format.md` §7.6, replacing "keys sorted, no insignificant whitespace, non-ASCII
unescaped". The YAML-to-JSON rules for dates and timestamps are unchanged. A document with a value
that has no canonical form (duplicate keys, NaN or infinity, a lone surrogate, an integer outside
±(2^53 − 1)) is invalid.

For every bundle, SCD and manifest in this repository the two definitions give identical bytes
(checked 2026-12-09), so no existing digest changes.

A runtime that enforces compiled policy SHOULD record, with each decision:

| Field | Value |
|---|---|
| `release` | The root bundle reference and its `content_digest` |
| `rules` | The `@id` of every SCS policy that forbade the call, or none |

A verifier recomputes the digest from the tagged release (`bundle-format.md` §7.7) and finds the
rule ids in the compiled policy set. What the runtime records about its own permits is its own
business.

## 5. Validation

| Check | Severity |
|---|---|
| `kind: policy` content against its schema | Error |
| An `action` not in the vocabulary, or `unmapped` used | Error |
| A `role:` not defined by a meta-tier SCD in the bundle tree | Error (at compile) |
| A capability class that is neither a default class nor defined by a meta-tier SCD (`content.capabilities`, `capability:<class>`) in the bundle tree | Error (at compile) |
| A `forbidden_operations` entry without an `id`, or an `id` used twice in one SCD | Error |
| A Policy SCD without `kind` that would validate as `kind: policy` | Info (suggest adding it) |

## 6. Compatibility

Additive. 0.7 SCDs and bundles validate and compile unchanged, and their digests are unchanged.
