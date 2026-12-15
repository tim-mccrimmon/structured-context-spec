# RFC 0004: Enforceable Policy

- **Start Date**: 2026-12-15
- **RFC PR**: (leave blank, will be filled by maintainer)
- **Tracking Issue**: (leave blank, will be filled when RFC is accepted)
- **Author(s)**: Tim McCrimmon (@tim-mccrimmon)
- **Status**: Draft (not yet open for review)
- **Target**: SCS 0.8.0 (additive)
- **Depends on**: RFC 0001 (Domain Ontology)
- **Issues**: ISS-083, ISS-086, ISS-089

---

## Summary

SCS 0.7 Policy SCDs declare what roles may do with tool capabilities, but leave enforcement to
each runtime. This RFC makes a Policy SCD enforceable in a common way, without SCS taking on
enforcement itself. It adds three things: a fixed **action vocabulary** that policies can name
alongside capability classes; a **Cedar compile target** (`scs compile --target cedar`) that turns
enforceable Policy SCDs into Cedar `forbid` policies with a stable id on each; and **RFC 8785
(JCS)** as the canonical JSON behind every SCS digest, with the values a runtime should record so
a decision can be traced to the approved release.

SCS stays what it is: static context, owned by roles, at Domain and Project level. Who may use
which AI systems and tools, who holds a role, and how real tool names map onto actions change far
more often, name people or assets, and belong to the runtime.

---

## Motivation

- **One meaning across runtimes.** Today each runtime invents its own compilation of a Policy SCD
  (`any-ai-actor-model.md` §3.4). The same release can then govern differently on different
  runtimes, and an auditor can't compare them.
- **Words that match what agents do.** A Policy SCD says `write-data` on `risk-register`; an agent
  runs a shell command or writes a file. Capability classes carry the business meaning, but there
  is no shared, fixed list for the mechanisms underneath. A small action vocabulary gives every
  runtime the same words for shell, files, the web, MCP calls, delegation and model calls.
- **Traceable decisions.** A regulated organization approves a release in its QMS by version and
  content digest (`governance-and-compliance.md` §8). For an enforced decision to point back to
  that approval, rules need stable ids and the digest needs a published, reproducible
  definition.

### What this RFC does not do

SCS does not define who may use which AI systems or tools, departments, owners by name, asset
registers, or how a platform's tool names map to actions. Those change often and name people or
assets; they belong to the runtime that enforces policy, which composes them with what SCS
compiles. Earlier drafts of this RFC included them and were narrowed on 2026-12-15 (see
Alternatives).

---

## Guide-level Explanation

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
    - action: file_delete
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
the rule id `scd:project:policy-controlled-documents#1`. An auditor can recompute the digest from
the tagged release, find the rule, and see it is the one the QMS approved.

---

## Reference-level Explanation

### 1. Enforceable Policy SCDs

A Policy SCD MAY carry a top-level `kind: policy`. Such an SCD MUST have `type: project`, MUST NOT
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
    - capability: <capability class>       # at least one of capability, action, resource
      action: <action>
      resource: <string>
```

At least one of `permitted_operations` and `forbidden_operations` MUST be present. `role:` values
MUST be defined in the meta tier or the Domain's ontology. `requires_approval` (0.7) is not
allowed with `kind: policy` (see Unresolved Questions).

A Policy SCD without `kind` keeps its 0.7 meaning: advisory and not compiled.

**Semantics**, for the principals the policy applies to:

- each `forbidden_operations` entry forbids every call matching it;
- for each `resource` named in `permitted_operations`, every call on that resource whose action
  and capability are not listed for it is forbidden.

An enforceable Policy SCD never permits. Calls that match none are decided by the runtime alone.

**Roles.** SCS names roles; it never says who holds them. A runtime resolves a principal's roles
from its own records. A Policy SCD with no `applies_to_roles` applies to every principal the
Domain or Project governs.

### 2. Action vocabulary, version 1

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

### 3. Cedar compile target (ISS-083)

`scs compile --target cedar <bundle>` emits, deterministically for a given release:

- `scs.cedarschema`: a `Principal` type with a `roles` set attribute; one Cedar action per
  vocabulary action; a `Resource` type; and a context record with `capability` and `resource`
  (strings, optional).
- `scs-policies.cedar`: one `forbid` policy per derived restriction, in the order written, each
  annotated `@id("<SCD id>#<n>")` and `@source_digest("<content digest>")`.

Example output for the guide-level SCD:

```cedar
@id("scd:project:policy-controlled-documents#1")
forbid (principal, action, resource)
when {
  principal.roles.contains("role:quality-engineer") &&
  context has resource && context.resource == "controlled-document" &&
  !(context has capability && context.capability == "fetch-data")
};

@id("scd:project:policy-controlled-documents#2")
forbid (principal, action == Action::"file_delete", resource)
when {
  principal.roles.contains("role:quality-engineer") &&
  context has resource && context.resource == "controlled-document"
};
```

The compiler MUST validate its output against the emitted schema with a Cedar validator and refuse
to emit an invalid policy set. A runtime adds its own `permit` policies; because a Cedar `forbid`
always overrides a `permit`, an SCS policy can only narrow what the runtime allows.

### 4. Canonical JSON and decision references (ISS-086)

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

### 5. Validation

| Check | Severity |
|---|---|
| `kind: policy` content against its schema | Error |
| An `action` not in the vocabulary, or `unmapped` used | Error |
| A `role:` not defined | Error |
| A capability class not defined by the meta tier or the Domain | Error |
| A Policy SCD without `kind` that would validate as `kind: policy` | Info (suggest adding it) |

### 6. Compatibility

Additive. 0.7 SCDs and bundles validate and compile unchanged, and their digests are unchanged.

---

## Drawbacks

- A fixed action list means a new kind of agent action waits for an SCS release.
- Cedar becomes the shared target; runtimes on other engines need their own compilation, as today.
- Forbid-only policy can't express "only these roles may do X" without the runtime's permits.
  That is deliberate: granting is the runtime's job.

---

## Alternatives

### Authorization content in SCS (earlier draft, withdrawn 2026-12-15)

The first draft of this RFC added SCD kinds for a department tree, authorization line items with
owners by name, an identity map and a tool map. They were removed because SCS holds static context
owned by roles: those items change often (reorganizations, handovers, new tools) and name people or
assets, which would force a new approved release for routine changes and put personal data into
immutable releases. They belong to the runtime, which keeps them in its own records.

### Capability classes only

No fixed words for shell, files and the web, so runtimes would each invent them.

### Policy SCDs that grant

Two places could widen access, the runtime and SCS, which makes reviews harder. Forbid-only keeps
one place.

### Do nothing

Each runtime compiles Policy SCDs its own way, and decisions can't be traced to an approved rule in
a common way.

---

## Unresolved Questions

1. **`requires_approval`.** Cedar decides; it doesn't pause for approval. Drop it from enforceable
   policies, or define an "allow with approval" outcome runtimes implement?
2. **Field name.** `kind` against alternatives such as `enforce: true`.
3. **Principals without roles.** Should a policy be able to scope by something other than role,
   such as a Project, or is "everyone the bundle governs" enough?
4. **Rule id stability.** `#<n>` follows the order written, so reordering changes ids. Should each
   operation carry its own `id` instead?

---

## Future Possibilities

- Other compile targets (OPA/Rego) from the same content.
- Review profiles (RFC 0003) that check enforceable policies.

---

## Appendix

### Implementation Notes

- Schemas: `schema/scd/kinds/policy.schema.json`, `schema/vocabulary/actions-v1.json`;
  `project-scd-template.json` gains `kind`.
- Validator: a kind pass after the schema pass.
- Compiler: `--target cedar`, checked against the official Cedar CLI in CI.
- Canonicalization: an RFC 8785 implementation, with test vectors.
