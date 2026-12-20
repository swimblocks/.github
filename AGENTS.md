# Agent guide — SwimBlocks

This file is the canonical entry point for any AI coding agent (Claude Code, OpenAI Codex,
Cursor, GitHub Copilot, Aider, Gemini CLI, etc.) working on a [SwimBlocks](https://github.com/swimblocks)
repository. It is also a fine "start here" for a human contributor.

The long-form house rules live in [CONTRIBUTING.md](CONTRIBUTING.md). This document is a
distilled, agent-oriented summary plus the bootstrapping a newcomer needs cold.

---

## 1. Project scope

SwimBlocks tools target **Swimming Canada's ecosystem and Canadian provincial associations**.
Some repos are hard-locked to Canadian data sources (e.g. `rems-sync`, `swim-club-tech-survey`);
others are Canada-default but architecturally extensible (e.g. `deck-eval-parser` templates).
**Do not generalise features to other countries unless an issue explicitly asks.**

## 2. Bootstrapping (humans + agents)

> **Setting up a new machine?** See [`docs/development.md`](docs/development.md) for
> the recommended ghq layout and the install script for user-local agent pointer files.

If you've just cloned a SwimBlocks repo for the first time:

```bash
# Prereqs (one-time, per machine):
#   uv          (https://docs.astral.sh/uv/ — manages the venv, and Python itself if needed)
#   gcloud CLI  (only needed for repos that touch Google Sheets / Drive)
#   gh CLI      (for opening issues / PRs)

cd <repo-root>
uv sync                           # creates/refreshes .venv from uv.lock; nothing to activate
uv run ruff check .
uv run pytest -q

# If the repo touches Google APIs (rems-sync, etc.):
gcloud auth application-default login
# Share the target Google Sheet with your own Google account.
```

## 3. The work loop (the rule agents most often break)

For **every** change:

1. **Open a GitHub issue first.** Describe the change. This is the unit of work. Draft it
   for the author and post it on their yes (see [below](#acting-in-the-authors-name)).
   - *Exception:* a change small enough to explain itself — a typo, a doc clarification,
     recording a decision already made — may go straight to a PR. Label it `no-issue` and
     end the description with `NO-ISSUE: <short reason>`. Use a real issue whenever the
     change needs discussion or has acceptance criteria.
2. **Branch** off `main`, named `<issue-number>-<short-slug>` (or a descriptive slug, for a
   `no-issue` PR).
3. **Make focused commits.** Coherent, single-purpose. Run `ruff check .` and `pytest -q`
   locally before pushing. Before handing off, review your own diff for bugs (in Claude Code,
   `/code-review`) and fix what you find, so the author isn't reading problems a reviewer
   raises minutes after the PR opens.
   - **Keep PRs small.** One issue can take several PRs. A PR that lands self-contained
     progress says `Refs #N` and leaves the issue open; the one that finishes it says
     `Closes #N` ([CONTRIBUTING.md](CONTRIBUTING.md#sizing-a-pr)).
4. **Hand off for local review — do not open the PR.** Nobody opens a pull request carrying
   work its author hasn't read, and the author hasn't seen yours. Push the branch, post a
   short summary (what changed, why, lint/test results), and stop. The author reviews
   locally, then opens the PR or asks you to.
   - **Raise open questions here, not in the PR description.** A question written into a PR
     reads as though the author is asking their reviewers — it sponsors a question they never
     asked and hands your decision to their collaborators.
5. **Wait for CI green** (lint + tests) once the PR exists. The automatic readability review
   comments against the [style guide](docs/styleguide/README.md); when asked to address its
   findings, change the code or reply saying why not, in each thread. The security review
   checks the [security guide](docs/security/README.md); fix what it finds.
6. **Do not self-merge.** Post the PR link and stop. *Exception:* a large mechanical change
   spanning many repos may be agent-opened and agent-merged by prior agreement with the author.
7. The human reviews and squash-merges.

Do not push directly to `main`. Do not use `--no-verify` or otherwise skip hooks. Create new
commits rather than amending already-pushed ones.

### Acting in the author's name

You work through the author's accounts: `gh`, `gcloud`, a tool's saved login. Whatever you
post, overwrite or change there appears as the author's own doing, to people who will read
it as the author's words. Closing an issue does not un-post it.

- **Draft, then ask, before anything visible goes out in the author's name:** issues,
  issue and PR comments, review replies, edits to an issue or PR body, and writes to shared
  documents or sheets. Show the exact text, or say exactly what will be overwritten, and
  wait for a yes. "File an issue for X" settles that the issue exists, not what it says.
  Step 1's "open an issue first" is not the go-ahead either.
- **Ask before changing the author's saved state:** logging a tool in or out, or replacing
  a stored credential.
- **When the author asks for it, that is the go-ahead.** "Open the PR" or "post the
  replies" means do it, not hand back a link to click. Asking a second time reads as not
  listening.
- **A yes covers what was asked about, once.** Approving one post or one run does not
  approve the next.
- **No pause needed** for committing, pushing a branch, or reading what the task needs.
  These are visible, but they are not phrased as the author's own statement.
- **No unasked-for status comments.** Report finished work to the author directly, and let
  them close their own issues.
- **If a plan changes after something is posted,** say so promptly rather than quietly
  cleaning up.

A repo whose own commands can post, overwrite something shared, or change saved state
should say in its `AGENTS.md` which of them you may run without asking (`semotion-sync`
does). Where a repo does not say, ask before running any command that does one of those.

## 4. Code comments

- **Aspirational / TODO comments must link to a GitHub issue.** A note that says "out of
  scope" or "should add X later" is just a wish. File an issue and reference it inline:
  `# See https://github.com/swimblocks/<repo>/issues/N — the cheap stopgap below covers …`.
  Reviewers will push back on bare TODOs. Full rationale in
  [CONTRIBUTING.md](CONTRIBUTING.md#code-comments).

## 5. Quality gates

**Python repos:**

- Lint: `uv run ruff check .` (config in each repo's `pyproject.toml`). Auto-fix with `--fix`.
- Tests: `uv run pytest -q`. Add coverage for new behaviour and regressions.
- CI: each repo's `ci.yml` calls
  [`swimblocks/.github/.github/workflows/reusable-python-ci.yml@main`](.github/workflows/reusable-python-ci.yml).

**Go repos** (`fetch-service`):

- Lint: `golangci-lint run` (config in the repo's `.golangci.yml`, which carries the org set
  from [CONTRIBUTING.md](CONTRIBUTING.md#quality-gates); don't add linters per repo).
  Auto-fix with `--fix`.
- Build and test: `go build ./...` and `go test ./...`. Keep `go.mod`/`go.sum` tidy
  (`go mod tidy`); CI fails on `go mod tidy -diff`.
- CI: each repo's `ci.yml` calls
  [`swimblocks/.github/.github/workflows/reusable-go-ci.yml@main`](.github/workflows/reusable-go-ci.yml).
- Go version: the current stable release, named only by `go.mod`'s `go` directive.

**TypeScript repos:**

- Type check: `pnpm exec tsc --noEmit` (`strict`).
- Lint: `pnpm exec eslint .` (config in the repo's `eslint.config.js`, which carries the org
  set from [CONTRIBUTING.md](CONTRIBUTING.md#quality-gates); don't add rules per repo).
  Auto-fix with `--fix`. Format: `pnpm exec prettier --check .` (`--write` to fix).
- Tests: `pnpm exec vitest run`.
- Dependencies: pnpm. Commit `pnpm-lock.yaml`; change deps with `pnpm add` / `pnpm remove`.
  Don't add to `allowBuilds` without saying why.
- CI: each repo's `ci.yml` calls
  [`swimblocks/.github/.github/workflows/reusable-typescript-ci.yml@main`](.github/workflows/reusable-typescript-ci.yml).
- Node version: the current LTS release, named only by `package.json`'s `engines.node`.

## 6. Dependencies

- **`uv` manages dependencies.** Direct runtime deps go in `pyproject.toml` under
  `[project] dependencies` with `>=` minimums; dev-only tools (e.g. `ruff`, `pytest`) go in
  `[dependency-groups] dev`. Commit `uv.lock` — it holds the transitive pins, and nobody
  hand-edits it. Change deps with `uv add` / `uv remove` (add `--dev` for dev tools), which
  re-lock for you.
- *Legacy repos* still on `requirements.txt` / `requirements-dev.txt` keep working (the shared
  CI detects which flow a repo uses) until they migrate. Don't start new work on that flow.
- Dependabot config lives **per repo** at `.github/dependabot.yml` (no org-wide inheritance).
- **Never install project dependencies into the global interpreter.** `uv sync` and `uv run`
  always use the project's `.venv` (creating it if missing), so there is nothing to activate —
  just don't reach for a bare `pip install`. A repo's devcontainer should run `uv sync` via
  `postCreateCommand`. Full rationale:
  [CONTRIBUTING.md](CONTRIBUTING.md#environments-uv) /
  [`docs/design/0004-uv-standard.md`](docs/design/0004-uv-standard.md) (which supersedes the
  pip mechanism in [0002](docs/design/0002-venv-standard.md)).

## 7. Secrets, data, and PII

- Never commit `.env`, credentials, or service-account keys (all gitignored).
- Never commit personal data — officials' names/emails, club contact lists, REMS exports.
  Treat such CSV/PDF as local sample data and gitignore it, or scrub before commit.
- Report any exposure privately via the repo's Security tab, not a public issue.

**Test fixtures use [Faker](https://faker.readthedocs.io/)** (`faker>=30.0`, locale `en_CA`).
This is the standard — don't hand-roll a substitution scheme.

- **Seed it** (`Faker.seed(n)`) and record the seed, so the same seed and Faker version
  reproduce the fixture byte for byte.
- **Same real value → same fake value**, keyed on a stable identifier, so references between
  rows still line up. Keep any real→fake mapping **out of git**.
- **Faker doesn't know swimming.** Roles, club codes and credential names come from a
  constrained vocabulary in the generator, not from Faker.
- **Put the generator beside the fixture** it produces, so regenerating is one documented
  command.
- **Prefer generating synthetic data outright.** Pseudonymize real data only when its real
  structure is the point — a correctness oracle, say — and then read only the columns you
  need, so personal data is never fetched in the first place.

Reference implementation:
[`deck-eval-parser/tests/fixtures/form_field/make_synthetic_fixture.py`](https://github.com/swimblocks/deck-eval-parser/blob/main/tests/fixtures/form_field/make_synthetic_fixture.py).

## 8. Creating a new repo

Use [`scripts/create-repo.sh`](scripts/create-repo.sh) — **never** the GitHub UI. It applies
the canonical settings from [`.github/settings.yml`](.github/settings.yml) automatically,
commits the readability and security reviews' callers as the repo's first commits, and
tells you the `ghq get` line to clone it into the standard local layout.

Settings ship as a weekly release: [`release.yml`](.github/workflows/release.yml) publishes a
`settings-YYYY-MM-DD` tag and [`rollout.yml`](.github/workflows/rollout.yml) applies it to every
repo in the org, which is also what heals drift made through the GitHub UI. A repo created
outside `create-repo.sh` is picked up by the `repo-created` dispatch, or by the next rollout.
See [`docs/reconciler.md`](docs/reconciler.md).

## 9. Other agent-specific files

Each repo carries thin pointer files so any tool finds the right context:

- `CLAUDE.md` -> imports this file (`@AGENTS.md`)
- `.github/copilot-instructions.md` -> "see AGENTS.md"
- `.cursor/rules/main.mdc` -> "see AGENTS.md"

Edit `AGENTS.md`. The pointer files don't need changes.

## 10. When in doubt

- **Don't widen scope.** If an issue says "fix X," fix X. Don't refactor unrelated code.
- **Don't generalise away the Canada specifics.** They are load-bearing.
- **Ask the human** directly if a requirement is ambiguous, rather than guessing, and
  not in issue or PR comments, which would post the question in their name.
- For the full rationale of any rule above, read [CONTRIBUTING.md](CONTRIBUTING.md).
