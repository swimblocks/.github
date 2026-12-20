# .github

Organization-wide defaults for [SwimBlocks](https://github.com/swimblocks).

- [`profile/README.md`](profile/README.md) — the org profile page shown at github.com/swimblocks
- [`CONTRIBUTING.md`](CONTRIBUTING.md) — shared development standards (issue → branch → PR → squash)
- [`AGENTS.md`](AGENTS.md) — canonical entry point for AI coding agents (Codex, Cursor, Claude Code, …)
- [`SECURITY.md`](SECURITY.md) — how to report vulnerabilities and exposed data
- [`PULL_REQUEST_TEMPLATE.md`](PULL_REQUEST_TEMPLATE.md) — default PR template
- [`CODEOWNERS`](CODEOWNERS) — review requirements for policy-bearing files
- [`.github/ISSUE_TEMPLATE/`](.github/ISSUE_TEMPLATE) — bug / feature / chore issue forms
- [`.github/settings.yml`](.github/settings.yml) — declarative org-wide repo settings
- [`.github/workflows/reusable-python-ci.yml`](.github/workflows/reusable-python-ci.yml),
  [`reusable-go-ci.yml`](.github/workflows/reusable-go-ci.yml) and
  [`reusable-typescript-ci.yml`](.github/workflows/reusable-typescript-ci.yml) — shared CI for
  each org language, called by each repo's `ci.yml`
- [`docs/styleguide/`](docs/styleguide/README.md) — the org style guide (general points, then
  Go, Python and TypeScript), which the readability review applies
- [`docs/design/`](docs/design/README.md) — design records for non-trivial changes to these
  standards
- [`.github/workflows/release.yml`](.github/workflows/release.yml) — publishes a weekly
  `settings-YYYY-MM-DD` release pinning the version of `settings.yml` the org is on
- [`.github/workflows/rollout.yml`](.github/workflows/rollout.yml) — applies a released
  `settings.yml` across the org, on release / dispatch / new-repo events
- [`scripts/create-repo.sh`](scripts/create-repo.sh) — **the** way to create a new SwimBlocks
  repo (defaults to private; aligns settings immediately)
- [`scripts/make-public.sh`](scripts/make-public.sh) — **the** way to promote a private repo
  to public (runs pre-public checks: secret scans of tree + history, required-files audit,
  then flips visibility and applies branch protection). This is the documented home for any
  pre-public step we learn we need.
- [`scripts/apply_settings.py`](scripts/apply_settings.py) — applies `settings.yml` to a given
  repo; used by the rollout workflow, `create-repo.sh`, and `make-public.sh`
- [`scripts/install-local-agent-files.sh`](scripts/install-local-agent-files.sh) — writes the
  user-local agent pointer files (`~/src/AGENTS.md` etc.) so agents invoked outside any
  specific repo still pick up the canonical rules. See
  [`docs/development.md`](docs/development.md).
- [`.github/workflows/reusable-readability-review.yml`](.github/workflows/reusable-readability-review.yml)
  — the automatic readability review, called from each repo's copy of
  [`workflow-templates/readability-review.yml`](workflow-templates/readability-review.yml).
  See [`docs/readability-review.md`](docs/readability-review.md).
- [`scripts/calibrate.py`](scripts/calibrate.py) — the weekly calibration report, run from
  `swimblocks/.github-private`: counts lint suppressions (Go and TypeScript) and how review
  findings were answered, and opens an issue for each case for changing the lint set or the
  style guide
- [`.github/workflows/reusable-security-review.yml`](.github/workflows/reusable-security-review.yml)
  — the automatic security review, which checks each pull request against the
  [security guide](docs/security/README.md), called from each repo's copy of
  [`workflow-templates/security-review.yml`](workflow-templates/security-review.yml).
  See [`docs/security-review.md`](docs/security-review.md).
- [`docs/development.md`](docs/development.md) — recommended local layout (ghq),
  user-local agent files, and how they relate to per-repo files. Start here when setting up
  a new machine.

GitHub automatically applies the community-health files above to any repo in the org that
doesn't define its own. Reusable workflows are referenced explicitly via
`uses: swimblocks/.github/.github/workflows/reusable-python-ci.yml@main` (or the Go or
TypeScript workflow).

See [CONTRIBUTING.md → Repo settings (org-wide policy)](CONTRIBUTING.md#repo-settings-org-wide-policy)
for the policy table and enforcement details.

> **Per-repo, not inherited:** Dependabot config (`.github/dependabot.yml`) and branch-protection
> rules are configured per repository — GitHub does not inherit these from the org `.github` repo.
