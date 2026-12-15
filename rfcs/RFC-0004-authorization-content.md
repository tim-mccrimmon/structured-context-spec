# RFC 0004: Authorization Content

- **Start Date**: 2026-12-15
- **RFC PR**: (leave blank, will be filled by maintainer)
- **Tracking Issue**: (leave blank, will be filled when RFC is accepted)
- **Author(s)**: Tim McCrimmon (@tim-mccrimmon)
- **Status**: Draft (not yet open for review)
- **Target**: SCS 0.8.0 (additive)
- **Depends on**: RFC 0001 (Domain Ontology), RFC 0002 (Agent-Mediated SCS)
- **Issues**: ISS-083 to ISS-088

---

## Summary

This RFC lets an SCS release carry an organization's AI authorizations alongside its context:
which departments exist, which AI systems, tools and models each department (or, by exception, a
named person or an application's agent) may use, who owns each of those decisions, and how real
tool names map onto a fixed vocabulary of actions. It adds five kinds of SCD, selected by a new
optional `kind` field: `department-tree`, `authorizations`, `identity-map`, `tool-map`, and an
enforceable form of the existing Policy SCD (`policy`). Authorizations grant access; Policy SCDs
only narrow it. Both compile to a Cedar policy set with a stable id on every rule
(`scs compile --target cedar`). The RFC also adopts RFC 8785 (JCS) as the canonical JSON used for
every SCS digest, and defines which digests a runtime records with each decision. A runtime's own
content, such as its rule formats, can travel in the same release under an extension kind without
SCS defining it.

---

## Motivation

SCS 0.7 already treats a tool's permitted operations as governed context: the Policy SCD
(`project-tier.md` §5.7, `any-ai-actor-model.md` §3) records which roles may use which capability
classes. It stops at the declaration. Three things are missing for that declaration to govern a
real AI deployment:

- **An authority for who may use what.** Organizations approve AI use per department, sometimes
  per person, and increasingly per agent in an automated workflow. Each approval has an
  accountable owner, often a risk assessment, and a supplier. Today that record lives in
  spreadsheets and tickets, separate from the policy it should match. Putting it in the release
  gives one approved, versioned, digest-bound source for both.
- **A bridge from policy words to real tools.** A Policy SCD says `write-data` on
  `risk-register`; an agent calls `eqms__update_document` or runs a shell command. Without an
  approved map between them, each runtime invents its own, and an auditor cannot tell which
  mapping applied to a decision.
- **A defined enforcement form.** `any-ai-actor-model.md` §3.4 leaves compilation to each runtime.
  Runtimes that want the same decision from the same release need a shared target. Cedar is
  open source (Apache 2.0), has a formal semantics, a schema validator and implementations in Rust
  and Go, and is already used for agent tool authorization (for example in Amazon Bedrock
  AgentCore Gateway).

The guiding constraints come from how regulated organizations approve change:

1. **One approval channel.** Anything that widens access arrives as a versioned, approved release.
   A runtime may restrict without a release; it may not widen.
2. **Nothing enforces what an auditor can't trace.** Every allow or deny must be attributable to a
   rule id in a specific release, and every tool call to a specific map entry.
3. **Membership stays in the identity system.** Who is in which department changes daily and is
   already governed by HR and IT processes. SCS defines the departments and what they may use; it
   never lists the people in them.

---

## Guide-level Explanation

### An authorization bundle

An organization adds a concept bundle to its Domain, for example `bundle:ai-authorizations`, owned
by the role that approves AI use (often quality or IT governance). It holds:

- a **department tree** SCD: the organization's departments and their parents;
- an **identity map** SCD: which identity-system attribute holds a person's department, and how its
  values match the tree;
- one or more **authorizations** SCDs: the line items;
- optionally, **policy** SCDs that narrow what the line items grant.

A second concept bundle, `bundle:tool-map`, holds the **tool map**. It is separate because tools
change far more often than authorizations, and the people who classify tools are often not the
people who approve their use. Both bundles version independently (`bundle-format.md` §7.4) and are
imported by the Domain bundle, so the Domain's content digest covers both.

### Departments and inheritance

```yaml
kind: department-tree
content:
  departments:
    - id: dept:organization
      name: Organization
    - id: dept:quality
      name: Quality
      parent: dept:organization
    - id: dept:quality-engineering
      name: Quality Engineering
      parent: dept:quality
```

An authorization on `dept:quality` applies to `dept:quality-engineering` too. Inheritance only
adds access, so an AI system that not everyone should have is authorized on the departments that
use it, not at the root.

### Line items

```yaml
kind: authorizations
content:
  items:
    - id: qe-coding-agent
      subject: { department: dept:quality-engineering }
      grant: { ai_system: ai-system:coding-agent }
      owner: { person: "j.rivera@example.org", role: quality-systems-manager }
      risk_reference: { system: qms, type: risk-assessment, id: "RA-0142" }
      supplier: { kind: open-source, name: "Coding Agent project" }
    - id: qe-eqms-read
      subject: { department: dept:quality-engineering }
      grant: { tool: eqms-read }
      owner: { person: "j.rivera@example.org", role: quality-systems-manager }
      supplier: { kind: vendor, name: "Example eQMS Inc." }
```

Each line item grants one thing (an AI system, a tool, or a model) to one subject (a department,
a named person, or an application's agent), and names an owner and the owner's role. A call is
allowed only when both the AI system making it and the tool it calls are granted to the person.

### Where membership comes from

```yaml
kind: identity-map
content:
  person_key: email
  department:
    source: attribute
    attribute: department
    values:
      "Quality Engineering": dept:quality-engineering
      "Quality Assurance": dept:quality
```

The identity map is read by the runtime, which asks the identity system for each person's
department value and matches it to the tree. A value the map doesn't list grants nothing.

### Tool map

```yaml
kind: tool-map
content:
  mode: strict
  entries:
    - id: eqms-read
      match: { server: eqms, tool: get_document }
      definition_digest: "sha256:9f2c..."
      action: mcp_call
      capability: fetch-data
      resource: controlled-document
    - id: editor-view
      match: { tool: text_editor, discriminator: { argument: command, in: [view] } }
      action: file_read
    - id: editor-write
      match: { tool: text_editor, discriminator: { argument: command, in: [create, str_replace] } }
      action: file_write
```

Each entry maps a real tool, optionally narrowed by one argument, to exactly one **action** from a
fixed list that SCS defines (`shell`, `file_read`, `file_write` and so on). The optional
**capability** and **resource** keep the business meaning that 0.7 Policy SCDs already use. If the
tool's live definition no longer matches `definition_digest`, or no entry matches, the call is
`unmapped`; in `strict` mode it is denied, in `observe` mode it is allowed and reported.

### Policies narrow

```yaml
kind: policy
content:
  applies_to_departments: [dept:quality-engineering]
  permitted_operations:
    - capability: fetch-data
      resource: controlled-document
```

With `kind: policy`, a Policy SCD becomes enforceable, and it can only take access away. Here,
Quality Engineering can still use every tool its line items grant, but on `controlled-document`
it may only fetch. A Policy SCD never grants a tool no line item grants.

### Compiling and recording

`scs compile --target cedar` turns the Domain tree's authorization content into a Cedar schema, a
policy set and an entity file for the department tree. Every policy carries an `@id` taken from
the line item or Policy SCD it came from. A runtime evaluates calls against that output and
records, with each decision, the release's content digest, the ids of the rules that decided, and
the tool-map entry that classified the call.

---

## Reference-level Explanation

### 1. The `kind` field

An SCD MAY carry a top-level `kind` field. Values defined by this RFC:

| `kind` | Content defined in | Compiled to Cedar |
|---|---|---|
| `department-tree` | §2 | Entities |
| `authorizations` | §3 | `permit` and `forbid` policies |
| `identity-map` | §4 | No (read by the runtime) |
| `tool-map` | §5 | Actions, and context for policies |
| `policy` | §6 | `forbid` policies |

An SCD with one of these kinds MUST have `type: project`, and its `content` MUST validate against
the kind's schema (`schema/scd/kinds/<kind>.schema.json`), which is closed
(`additionalProperties: false`). Its `content` MUST NOT carry `directives`, `prohibitions` or
`facts`; authorization content is never compiled into the runtime artifact.

A Policy SCD without `kind` keeps its 0.7 meaning: advisory, not compiled, unvalidated beyond the
project-tier schema.

**Extension kinds.** A value of the form `x-<name>.<kind>` (for example `x-acme.alert-rules`)
names content a runtime defines for itself. SCS validates such an SCD as an ordinary project-tier
SCD, ignores its content, and covers it with the content digest like any other SCD. Its meaning,
schema and validation belong to the runtime that defines it.

**Placement.** SCDs of the kinds in this RFC MUST be in concept bundles imported, directly or
through other concept bundles, by a Domain bundle. A Project bundle MUST NOT contain them. In a
resolved Domain tree there MUST be at most one `department-tree` SCD and at most one
`identity-map` SCD, and there MAY be any number of `authorizations`, `tool-map` and `policy` SCDs.

### 2. Department tree

```yaml
content:
  departments:            # required, at least one
    - id: dept:<name>     # required, ^dept:[a-z][a-z0-9-]*$
      name: <string>      # required
      parent: dept:<name> # required on every department but the root
```

Validation: ids unique; exactly one department without `parent` (the root); every `parent` names a
department in the same SCD; no cycles.

Departments are the only principals an authorization names in bulk. A department removed from the
tree loses every grant made to it; a runtime SHOULD report persons whose identity-system value
maps to no department in the current tree.

### 3. Authorizations

```yaml
content:
  items:
    - id: <string>                      # required, ^[a-z][a-z0-9-]*$, unique in the Domain tree
      subject:                          # required, exactly one of:
        department: dept:<name>
        person: <person key value>      # see §4 person_key
        agent: { application: app:<name>, agent: <person key value> }
      grant:                            # required, exactly one of:
        ai_system: ai-system:<name>
        tool: <tool-map entry id>       # §5
        model: { name: <string>, version: <string> }
      owner:                            # required
        person: <person key value>
        role: <string>                  # ^[a-z][a-z0-9-]*$, a label, never resolved
      risk_reference:                   # optional, typed reference
        system: <string>                # e.g. qms
        type: <string>                  # e.g. risk-assessment
        id: <string>
        uri: <string>                   # optional
      supplier:                         # optional
        kind: vendor | in-house | open-source
        name: <string>                  # required when kind is vendor
      description: <string>             # optional
```

Validation:

- `id` unique across every `authorizations` SCD in the resolved Domain tree. Ids are stable:
  changing what a line item grants under the same id is allowed (the release changes), reusing a
  removed id for a different grant SHOULD be avoided.
- `subject.department` names a department in the tree; `grant.tool` names a tool-map entry in the
  tree.
- `owner.person` and `owner.role` are both present. Neither is checked against the identity system
  by SCS; a runtime MAY report owners it can't find.
- For `subject.agent`, every line item naming the same `agent` names the same `application`: an
  agent belongs to one application.

Semantics:

- A department grant applies to that department and every department beneath it.
- A person grant applies to that person whatever their department. (A runtime MAY end a person
  grant when the person leaves the department they were in; SCS doesn't model that.)
- An agent grant applies only to that agent. An application's agents get nothing through
  departments.
- **A call is allowed only if** the AI system making it is granted to the principal **and** the
  tool (or, for a model call, the model) is granted to the principal, **and** no Policy SCD
  forbids it (§6). Everything else is denied.

### 4. Identity map

```yaml
content:
  person_key: <string>            # required: the identity-system attribute that identifies a
                                  # person in subject.person and owner.person (e.g. email, upn)
  department:                     # required
    source: attribute | group     # required
    attribute: <string>           # required when source is attribute
    group_prefix: <string>        # optional when source is group: only groups with this prefix
    values:                       # required: identity-system value -> department id
      "<value>": dept:<name>
```

Validation: every department id in `values` is in the tree; a value appears once. Several values
MAY map to one department.

Semantics: a runtime reads a person's department value from the identity system, read only, and
maps it through `values`. A value not in `values`, or a person with no value, belongs to no
department and receives only person grants. With `source: group` and more than one matching group,
the person belongs to each mapped department. Identity-system names (Entra, Okta, Keycloak) never
appear; the map names only attributes and values.

### 5. Tool map

```yaml
content:
  mode: strict | observe          # required
  entries:
    - id: <string>                # required, ^[a-z][a-z0-9-]*$, unique in the Domain tree
      match:                      # required
        server: <string>          # optional: MCP server or extension name
        tool: <string>            # optional if server is present: the platform's tool name
        discriminator:            # optional
          argument: <string>      # a top-level argument name
          in: [<string>, ...]     # values that select this entry
      definition_digest: <digest> # optional; see below
      action: <action>            # required, from the action vocabulary
      capability: <string>        # optional, a capability class (any-ai-actor-model.md §3.3)
      resource: <string>          # optional
```

**Action vocabulary, version 1.** The fixed set an entry's `action` is drawn from:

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
| `unmapped` | Reserved: assigned by a runtime when no entry matches; MUST NOT appear in an entry |

Adding an action needs a new SCS version. A domain MUST NOT extend the action set; it extends
capability classes instead.

**Matching.** An entry with only `server` matches every tool on that server. An entry with `tool`
and no `discriminator` matches every call of that tool. When several entries match a call, the
most specific wins: `server`+`tool`+`discriminator`, then `server`+`tool` or
`tool`+`discriminator`, then `tool`, then `server`. Validation rejects two entries in the tree with
the same match.

**Definition digest.** When present, the RFC 8785 digest (§7) of the tool's definition as the
platform reports it: an object with the tool's `name`, `description` and input schema
(`inputSchema` for MCP tools). If a runtime can read the live definition and its digest differs,
the entry does not match. Entries at server level carry no digest.

**Mode.** `strict`: an `unmapped` call is denied. `observe`: it is allowed and the runtime records
it as unmapped. If the tree holds several `tool-map` SCDs, they MUST declare the same mode.

### 6. Policy SCDs that narrow

A Policy SCD with `kind: policy` has this content:

```yaml
content:
  applies_to_roles: [role:<name>, ...]          # 0.7, optional
  applies_to_departments: [dept:<name>, ...]    # new, optional
  permitted_operations:                         # optional
    - capability: <string>                      # one of capability or action
      action: <action>
      resource: <string>                        # required
  forbidden_operations:                         # new, optional
    - capability: <string>                      # at least one of capability, action, resource
      action: <action>
      resource: <string>
```

At least one of `applies_to_roles` and `applies_to_departments`, and at least one of
`permitted_operations` and `forbidden_operations`, MUST be present. `requires_approval` (0.7) is
not allowed with `kind: policy` (see Unresolved Questions).

Semantics, for the principals the policy applies to:

- each `forbidden_operations` entry forbids every call matching it;
- for each `resource` named in `permitted_operations`, every call on that resource whose action or
  capability is not listed for it is forbidden.

A Policy SCD never permits. Calls that match no Policy SCD are decided by the authorizations alone.

### 7. Canonical JSON and digests

SCS 0.8 adopts **RFC 8785, the JSON Canonicalization Scheme**, as the canonical form in
`bundle-format.md` §7.6, replacing "keys sorted, no insignificant whitespace, non-ASCII
unescaped". The YAML-to-JSON rules for dates and timestamps stay as they are. A value with no
canonical form (duplicate keys, NaN or infinity, a lone surrogate, an integer outside
±(2^53 − 1)) makes the document invalid.

For every bundle, SCD and manifest in this repository the two definitions give identical bytes
(checked 2026-12-09), so no existing digest changes. They differ only for non-integer numbers,
keys outside the Basic Multilingual Plane and very large integers.

**What a runtime records with each decision (ISS-086).** For a decision made against a release, a
runtime SHOULD record:

| Field | Value |
|---|---|
| `release` | The root bundle reference and its `content_digest` |
| `rules` | The `@id` of every policy that determined the decision (all permits that matched for an allow; all forbids that matched, or none, for a deny) |
| `tool_map_entry` | The id of the entry that classified the call, or `unmapped` |
| `tool_map_digest` | The digest of the `tool-map` SCD holding that entry, from the version manifest's `content_inputs` |
| `identity_map_digest` | The digest of the `identity-map` SCD, from `content_inputs` |

A verifier recomputes the root digest from the tagged release (`bundle-format.md` §7.7), finds the
rule ids in the compiled policy set, and checks the two SCD digests against `content_inputs`.

### 8. Cedar compile target (ISS-083)

`scs compile --target cedar <domain bundle>` emits three files, deterministic for a given release:

- `schema.cedarschema`: entity types `Person`, `Department`, `Agent`, `Application`, `AISystem`,
  `Tool`, `Model`; one Cedar action per vocabulary action; a context record with `ai_system`,
  `tool_entry`, `capability` and `resource`.
- `policies.cedar`: the policy set.
- `entities.json`: the departments, each with its parent as a Cedar parent, so
  `principal in Department::"quality"` covers every department beneath it. Persons and their
  departments are not in this file; the runtime supplies them per request from the identity system.

Compilation:

| Source | Cedar |
|---|---|
| Tool or model line item | `@id("<line item id>") permit (principal in <subject>, action, resource == Tool::"<entry id>");` (models: `Model::"<name>@<version>"`) |
| AI system line items | One policy per AI system: `@id("ai-system:<name>") forbid (principal, action, resource) when { context.ai_system == AISystem::"<name>" } unless { principal in [<every subject granted it>] };` annotated with the line item ids it came from |
| Policy SCD | One `forbid` per derived restriction, `@id("<SCD id>#<n>")`, in the order written |
| Tool map, `strict` | `@id("tool-map:unmapped") forbid (principal, action == Action::"unmapped", resource);` |

The compiler MUST validate its output with a Cedar schema validator and refuse to emit an invalid
policy set. Because Cedar denies by default and a `forbid` overrides any `permit`, the rule that
Policy SCDs only narrow holds by construction.

### 9. Validation summary

| Check | Severity |
|---|---|
| `kind` content against its schema | Error |
| Placement (§1) and at most one tree and one identity map | Error |
| Department tree structure (§2) | Error |
| Line item ids unique; references to departments and tool-map entries resolve | Error |
| Owner person and role present | Error |
| Agent in one application only | Error |
| Identity map values resolve to departments | Error |
| Tool-map entry ids unique; no duplicate match; `unmapped` not used; modes agree | Error |
| Policy SCD names a department or role not defined | Error |
| A department, AI system or tool granted to no one | Warning |
| A line item without `risk_reference` | Info |

### 10. Compatibility

Additive. 0.7 SCDs and bundles validate unchanged, and their digests are unchanged (§7). A 0.7
Policy SCD stays advisory until `kind: policy` is added. Tools that don't know `kind` treat the
SCDs as ordinary project-tier SCDs.

---

## Drawbacks

- **Personal data in releases.** Person grants and owners name people, and a versioned release is
  immutable and copied wherever it is deployed. Removing a name means a new release, not deleting
  the old one.
- **A fixed action list** means a new kind of tool action (for example, a browser action) waits
  for an SCS release.
- **Cedar becomes a de facto requirement** for runtimes that want the shared target, though the
  content itself is engine-neutral and other targets can be added.
- **More for authors.** Organizations that only want context gain nothing from these kinds, and
  need not use them.

---

## Alternatives

### New bundle types instead of SCD kinds

`authorization` and `tool-map` bundle types with their own manifest formats. Rejected: it needs new
manifest schemas, validator passes and digest rules, while concept bundles already provide
versioning, owners, approval, digests and independent release cadence.

### One vocabulary only

Capability classes only would leave no common, fixed classification for shell, files and the web;
actions only would drop the business meaning 0.7 Policy SCDs rely on. Layering keeps both.

### Fold line items into the Policy SCD

One artifact, but it mixes the AI inventory (owner, supplier, risk reference) with access rules,
and departments don't fit the Policy SCD's role-based design. Two ways to grant access would also
make reviews harder.

### Identity-to-policy-set mapping (ISS-084 as first written)

Mapping identity-system groups to policy sets puts the authorization decision in the mapping.
With a department tree and line items, the mapping only has to say where membership comes from,
which is smaller and easier to review.

### Do nothing

Each runtime defines its own authorization records, tool map and compile step. Decisions can't be
traced to an approved release in a common way, and the same release governs differently on
different runtimes.

---

## Unresolved Questions

1. **Roles.** 0.7 Policy SCDs apply to `role:` values, but nothing maps a role to a person. Should
   the identity map gain a role source, or should 0.8 Policy SCDs with `kind: policy` require
   departments?
2. **`requires_approval`.** Cedar decides; it doesn't pause for approval. Drop it from enforceable
   policies, or define a decision outcome ("allow with approval") that runtimes implement?
3. **The AI-system forbid.** §8 compiles AI-system grants into one `forbid ... unless` per AI
   system so that "both must be granted" holds in Cedar. The alternative is entity attributes and
   one generic policy, which loses per-line-item ids. Is the per-AI-system rule id (with line item
   ids as annotations) traceable enough?
4. **Person identifiers.** Is a person key value (an email or UPN) acceptable in a release, or
   should person grants use an opaque identifier resolved by the identity system?
5. **Definition digest inputs.** Is `name`, `description` and input schema the right set? MCP
   tools also carry annotations and an output schema.
6. **Field name.** `kind` against alternatives such as `pattern`.

---

## Future Possibilities

- Other compile targets (OPA/Rego, a gateway's native format) from the same content.
- Time-limited grants (`valid_until`) for pilots.
- A Keycloak or directory export that pre-fills a first department tree.
- Review profiles (RFC 0003) that check authorization content, for example every grant to an
  external model has a risk reference.

---

## Appendix

### Related RFCs

- RFC 0001: concept bundles and the Domain Ontology, which these SCDs live in.
- RFC 0002: the agent interface, which can draft these SCDs from an intake.
- RFC 0003: review profiles.

### Implementation Notes

- Schemas: `schema/scd/kinds/*.schema.json`; `project-scd-template.json` gains `kind`.
- Validator: a kind pass after the schema pass; tree-wide checks in the bundle pass.
- Compiler: `--target cedar`, validated against the official Cedar CLI in CI.
- Canonicalization: replace the serializer with an RFC 8785 implementation and add test vectors.
