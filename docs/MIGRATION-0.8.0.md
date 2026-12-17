# Migration Guide: Upgrading to SCS 0.8.0

SCS 0.8.0 is additive. SCDs and bundles written for 0.7 validate and compile unchanged, and no
content digest changes, so released versions verify as before. Nothing has to change unless you
want enforceable policy.

## Steps

1. **Install the 0.8 tools** from the
   [GitHub release](https://github.com/tim-mccrimmon/structured-context-spec/releases): the
   `scs-validator` and `scs-tools` 0.8.0 wheels, in one `pip install`. Add `cedarpy` (or install
   `scs-tools[cedar]`) if you will compile for Cedar.
2. **Update generated CI.** In `.github/workflows/scs-validate.yml`, which `scs new domain`
   wrote, change the wheel in the `pip install` line from `v0.7.1/scs_validator-0.7.1` to
   `v0.8.0/scs_validator-0.8.0`.
3. **Optional: make a Policy SCD enforceable.** For each Policy SCD you want a runtime to
   enforce:
   1. Add `kind: policy`.
   2. Give each `forbidden_operations` entry an `id`.
   3. Remove `requires_approval`. A policy that needs approval stays advisory, so leave that one
      without `kind`.
   4. Make sure its roles are defined in a meta-tier SCD in the bundle tree.

   Then run `scs-validate` and
   `scs compile <bundle> --version <v> --target cedar`. The validator's `POLICY_KIND_SUGGESTED`
   note lists Policy SCDs that would already validate as enforceable.

## What changed

See `RELEASE-NOTES-0.8.0.md` for the full list and `spec/0.8/enforceable-policy.md` for the
specification. In short:

- `kind: policy`, its content schema, and author-written rule ids;
- the action vocabulary (`schema/vocabulary/actions-v1.json`);
- `scs compile --target cedar`;
- RFC 8785 as the canonical JSON behind every digest, with no digest changed;
- `scs_version` reported as 0.8.0 in machine output and new intake records. Existing intake
  records keep the version they were written with.
