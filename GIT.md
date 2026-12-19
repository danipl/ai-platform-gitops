# GIT.md

Git workflow, branching, and commit conventions for this repository. All human contributors and AI agents must follow these rules when creating branches, writing commits, or preparing pull requests.

---

## 1. Branching Strategy & Naming Format

- Never commit directly to `main`. All changes must be developed on a dedicated branch and merged via pull request.
- Branch names must use lowercase `kebab-case` and follow the format:

```text
<type>/<short-description>
```

Optionally include an issue or ADR reference when applicable:

```text
<type>/<id>-<short-description>
```

### Allowed Branch Types

| Type | Purpose |
| --- | --- |
| `feat` | New platform capability, manifest, or feature |
| `fix` | Bug fix, misconfiguration fix, or remediation |
| `docs` | Documentation-only changes (`README.md`, guides, ADRs) |
| `refactor` | Structural reorganization without behavior change |
| `chore` | Maintenance, tooling, or repository housekeeping |
| `ci` | Automation, validation, or pipeline definitions |
| `perf` | Resource efficiency or performance improvements |
| `test` | Policy tests, validation suites, or verification fixtures |

### Examples

- `docs/init-repo-foundation`
- `docs/adr-0001-gitops-controller`
- `feat/namespace-isolation-baseline`
- `fix/readiness-probe-timeout`

---

## 2. Commit Message Format (`release-please` / Conventional Commits)

Commits must strictly follow the **Conventional Commits** specification so automated versioning and changelog generation (`release-please`) work reliably.

```text
<type>(<optional-scope>)<!>: <imperative summary>

[optional body explaining why the change is needed]

[optional footer(s), e.g., BREAKING CHANGE: <details>]
```

### Version Bump Mapping

| Commit Type | SemVer Bump | Changelog | When to Use |
| --- | --- | --- | --- |
| `feat` | `MINOR` | Included | New capability, component, or user-facing behavior |
| `fix` | `PATCH` | Included | Bug fix or configuration correction |
| `perf` | `PATCH` | Included | Performance or resource-efficiency improvement |
| `revert` | `PATCH` | Included | Reverting a previous commit |
| `feat!` / `fix!` / `BREAKING CHANGE:` | `MAJOR` | Included | Breaking change to interfaces, schemas, or contracts |
| `docs` | None | Hidden | Documentation and ADR updates |
| `chore` | None | Hidden | Repository maintenance and housekeeping |
| `refactor` | None | Hidden | Internal restructuring with no behavior change |
| `ci` | None | Hidden | CI/CD and validation workflow changes |
| `test` | None | Hidden | Test and policy verification updates |
| `build` | None | Hidden | Build system or packaging changes |

### Commit Rules

- Use **imperative, present-tense** phrasing in the summary (e.g., `add`, `fix`, `update`, not `added` or `fixing`).
- Keep the summary line under **72 characters**, lowercase after the colon, with no trailing period.
- Use `<scope>` to identify the affected platform domain or area when helpful (e.g., `docs(adr):`, `feat(observability):`, `fix(rbac):`).
- Keep commits **atomic**: one logical change per commit. Do not bundle unrelated refactors with feature or fix commits.
- For breaking changes, append `!` before the colon **and** include a `BREAKING CHANGE:` footer describing migration steps.

### Examples

```text
docs: initialize README and AGENTS operating rules
```

```text
docs(adr): add ADR-0001 for declarative GitOps reconciliation
```

```text
feat(tenancy): enforce baseline network and quota isolation
```

```text
feat(gateway)!: enforce identity-based routing policy

BREAKING CHANGE: unauthenticated inference routes are no longer permitted.
```

---

## 3. Repository Hygiene

- **No secrets or environment specifics:** Never commit credentials, tokens, private keys, cluster-specific endpoints, or local-only overrides.
- **Keep history clean:** Rebase or squash fixup commits before merging so commit history remains auditable and release notes stay accurate.
- **Sync documentation in the same PR:** Structural, operational, or architectural changes must include their corresponding documentation updates in the same branch/PR.
