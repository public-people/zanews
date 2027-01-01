# zanews

News article API (Django/DRF + Postgres full-text search). See README.md for setup.

## Behaviour and architecture documentation

- `features/*.feature` contains BDD-style behaviour contracts (documentation, not an
  automated BDD suite). Keep them aligned with the API whenever search, filtering or
  pagination behaviour changes.
- Record technical/architectural decisions in `docs/adr/` as numbered ADRs with
  context, decision and consequences — not only in code comments.
- Keep feature files, ADRs and README.md consistent with the code and each other.
