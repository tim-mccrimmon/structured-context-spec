# SCS Roadmap

Current stable: **0.8.0** (tagged `v0.8.0`).

Granular backlog: `ISSUES.md`. Design proposals: `rfcs/`.

## Previous releases

- **0.5.0:** the Domain Ontology replaced "concerns" (RFC 0001); structured context reframed
  for any AI actor; runtime decisions on immutability, versioning, and drift. See
  `RELEASE-0.5.0.md`.
- **0.6.0:** Domain (Global) and Project bundles as independent trees; standards as citations
  only; prohibitions, directives, and facts compiled into a deterministic runtime artifact by
  `scs compile`; the packaged meta bundle. See `RELEASE-NOTES-0.6.0.md`.
- **0.7.0** (2026-11-17)**:** agent-mediated SCS (RFC 0002): Domain repositories, verifiable
  versions, the machine interface, intake and Agent Skills. 0.7.1 (2026-11-17) installs from the
  GitHub release. See `RELEASE-NOTES-0.7.0.md` and `RELEASE-NOTES-0.7.1.md`.
- **0.8.0:** enforceable Policy SCDs (RFC 0004): `kind: policy`, the action vocabulary, the
  Cedar compile target with stable rule ids, and RFC 8785 canonical JSON. See
  `RELEASE-NOTES-0.8.0.md`.

The 0.7.0 theme and workstreams below are kept as the record of that release.

## SCS 0.7.0 (released): theme

**Approved, versioned context as the source of truth for AI, produced through conversation.**
Through 0.6.0, using SCS means learning the spec. 0.7.0 makes an AI assistant the intended way
to create, maintain, validate, version, and compile bundles, with the spec as the authority,
the validator as the gate, and a named person approving every version. It also makes versioned
bundles verifiably immutable.

Design: `rfcs/RFC-0002-agent-mediated-scs.md`, accepted 2026-10-25. 0.7.0 is additive: no
breaking changes to SCDs or bundles.

**Scope.** SCS ends at a validated, versioned bundle and its compiled artifact. Placing
artifacts where AI services read them, multi-user review and approval workflows, registries,
hosting, and runtime serving stay outside SCS.

## Workstreams

In the RFC's implementation order. Each is usable on its own.

### 1. Hardening

Make the lifecycle dependable before an agent drives it.

- ISS-042: `scs --version` reports the wrong version
- ISS-043: version manifests and tags collide when several bundles share a version
- ISS-044: cdmo templates carry a misleading profile header
- ISS-045: versioned bundles are not verifiably immutable (content digest, verified by the
  validator and compiler, carried in the artifact)
- ISS-047: no approver taken silently from `git config`

### 2. Domain repositories (ISS-048)

One git repository per Domain, holding the Domain workspace and its Projects, with agent
instructions and a CI workflow. A `personal` Domain profile for individual developers. Each
workspace reserves the directories `plan/`, `test-plan/`, and `qa/` and the bundle names
`plan`, `test-plan`, and `qa` for a later release; 0.7 refuses those bundle names and ignores
those directories.

### 3. Machine mode (ISS-049)

`--json` and `--dry-run` across the CLI, a single result envelope, no prompts.

### 4. Intake, provenance, and review findings (ISS-050)

The intake record schema, item-level `derived_from`, and recorded decisions on advisory review
findings.

### 5. Agent Skills (ISS-051)

The primary interface: intake, draft, review, validate, version, compile, and explain, in the
open Agent Skills format.

### 6. Change summary (ISS-052)

`scs bundle diff`: a deterministic summary of what an approver is approving.

### 7. Placement guide (ISS-053)

Non-normative docs on where Domain and Project artifacts typically go for common AI services.

### 8. Release engineering

- Releases are published as GitHub releases with the wheels attached (from 0.7.0), not on
  PyPI (ISS-014, decided 2026-11-17). The `release` workflow builds and attaches them when a
  `v*` tag is pushed.

### 9. MCP server (ISS-054)

A local stdio adapter over the engine. Lowest priority; started when there is demand.

### 10. Acceptance (ISS-055)

Onboard Omarchy entirely through a chat client using the skills, compared against a baseline
run with the 0.6 tools.

## Governance

The specification is maintained by Tim McCrimmon as sole maintainer. RFCs and Discussions
inform decisions; the maintainer may shorten an RFC's comment period, as was done for RFC 0002.
The transition to broader community governance is deferred to 1.0, which this roadmap does not
schedule.

## 0.8.0 (released)

Scope was deliberately narrow (decided 2026-11-29, revised 2026-12-15): 0.8 makes Policy SCDs
enforceable in a common way, in one RFC (RFC 0004, accepted 2026-12-17). SCS holds static context
owned by roles and never names people; authorizations, departments, owners by name and tool maps
belong to the runtime.

- **Cedar compile target** for enforceable Policy SCDs, forbid-only, with stable rule ids (ISS-083).
- **Action vocabulary** that policies can name alongside capability classes (ISS-089).
- **RFC 8785 canonical JSON** and the digest and rule ids a runtime records with each decision (ISS-086).

## Beyond 0.8.0

Not scheduled:

- **Review profiles** (RFC 0003, stub): declarative, citable checks per framework (for example
  CHAI, HIPAA, ISO 13485) that structure the advisory review.
- **Model-routing metadata** (ISS-010): routing is runtime behavior, kept out of scope for now.
- **Multi-author provenance** (ISS-011): conditional on single-source approval proving
  insufficient. Multi-user approval workflows are outside SCS under RFC 0002.
- Carried from the 0.3 roadmap: a domain registry or marketplace; expert-authored domains
  (legal, clinical, financial); cross-domain dependency management; a public working group.

Resolved by 0.7.0: the **personal tier** deferred since 0.5.0 becomes the personal Domain
(RFC 0002).
