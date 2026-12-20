# 0010 — Reviewer agents as machine users, in lanes

Status: proposed

Tracking issue: [#112](https://github.com/swimblocks/.github/issues/112), the first slice.

## Context

Every pull request in a public repo needs an approving review from a code owner
(`swimblocks-default`'s `pull_request` rule), and every file's code owner is one person. That
person can't approve a pull request opened under their own account, which is how agents
working for them open theirs. So today those pull requests merge through the ruleset's admin
bypass, and nothing but the author's own reading stands between them and `main`.

Dependabot pull requests have the opposite problem: they need that one person's approval even
when the change is a patch bump with green CI. On 2026-12-20, 41 were open across seven repos,
nearly all patch or minor updates that passed CI and needed only a click.

[0007](0007-review-standard.md) already has reviewers read every pull request: the readability
review and the security review. They comment as `github-actions[bot]`, which can't be a code
owner, so their verdicts never count as approvals. [0008](0008-dependabot-standard.md) left
auto-merge waiting on this question: "something that counts as a code owner approves for them,
which is the gate approving itself."

The goal is that bots open, review and approve changes within a lane each, and that a person
reads only what carries real risk: a major version, a migration, a question a reviewer can't
answer.

## Design

### Each reviewer agent is a machine user

A reviewer agent is a GitHub account of its own, a machine user named for its role:
`swimblocks-dependency-reviewer`, later `swimblocks-security-reviewer`, and so on. Each is an
org member in a team of the same role (`@swimblocks/dependency-reviewers`) with write access to
the repos in its lane.

Only an account can be a code owner: a GitHub App or `github-actions[bot]` can't. Only an
account with write access can give an approval that counts toward a ruleset's required reviews,
and a code owner must have write access too.

A machine user is a real account. A person holds its password and 2FA. Workflows hold only its
token (below).

### CODEOWNERS is the switch

Whether a reviewer's approval counts, and for which files, is set in each repo's CODEOWNERS by
listing its team beside the maintainers' team. CODEOWNERS names only teams, never a person's
or a bot's account, so who is on a team changes in the org, not in every repo:

```
*                          @swimblocks/maintainers
pyproject.toml             @swimblocks/maintainers @swimblocks/dependency-reviewers
uv.lock                    @swimblocks/maintainers @swimblocks/dependency-reviewers
**/go.mod                  @swimblocks/maintainers @swimblocks/dependency-reviewers
**/go.sum                  @swimblocks/maintainers @swimblocks/dependency-reviewers
/.github/                  @swimblocks/maintainers
/CODEOWNERS                @swimblocks/maintainers
```

CODEOWNERS is last-match-wins, so each file has one line and one set of owners. A pull request
needs an approval from an owner of every owned file it changes. A dependency reviewer's
approval covers a lockfile, and code in the same pull request still needs its own owner. The
maintainers' team stays on every line, so a person can still approve any file.

Taking a team off a line takes its approvals away. Adding a lane is a CODEOWNERS change.

**A change to CODEOWNERS always needs a person.** The last lines give `CODEOWNERS` and
`.github/` (where the workflows that hold reviewers' tokens live) to the maintainers alone, and
last-match-wins means no earlier line can widen them. The reconciler checks every repo's
CODEOWNERS and fails one where a reviewer team owns `CODEOWNERS`, `.github/` or `*`, or where
those lines aren't last, so a change that slipped through is reported at the next rollout.

### Lanes

| Lane | Reviews | Owns | Phase 1 |
|---|---|---|---|
| Dependencies | Version bumps, and licences of what's added ([#99](https://github.com/swimblocks/.github/issues/99)) | Manifests and lockfiles | Approves Dependabot pull requests |
| Security | Known vulnerabilities in dependencies ([#98](https://github.com/swimblocks/.github/issues/98)), secrets, the security guide | No files: it's a required check on every pull request | Today's `security / secrets` check |
| CI and workflows | `.github/workflows/`, reusable workflows | Workflow files | The person only |
| Infrastructure and deploy | `terraform/`, `Dockerfile`, deploy workflows | Those files | The person only |
| API contracts | `api/**/*.proto`, generated code | Those files | The person only |
| Service code | Everything else, per repo | `*` | The person only |

Workflows stay with the person until last. A workflow holds a reviewer's token, so a reviewer
that could approve workflow changes could approve a change to its own approval rules. The cost
is that GitHub Actions version bumps, which edit workflow files, still go to the person.
CODEOWNERS can't tell a version bump from any other edit.

Security owns no files because vulnerabilities aren't in one place. It gates every pull request
as a required check, and it can author fixes: a security reviewer that opens a pull request
bumping a vulnerable dependency gets it approved by the dependency reviewer, never by itself.

### Separation of duties

- **No account approves its own work.** GitHub already refuses an author's approval of their
  own pull request. `require_last_push_approval` turns on in `swimblocks-default`, so an account
  that pushed the latest commit can't approve it either. An author bot that pushes to someone
  else's pull request can't then approve it.
- **Reviewers don't author, and authors don't review, within a lane.** An account is a reviewer
  or an author in each lane, never both.
- **Agents working for a person act as that person.** Their pull requests are the person's, so
  a reviewer bot can approve them, within its lane, and the person (or an agent acting for them)
  merges them.

### Tokens, and keeping merges off the bots

Write access is needed for an approval to count, and write access is also enough to merge. Two
guards keep merges off the bots:

1. **Narrow tokens.** A reviewer's fine-grained token has *Pull requests: write* and *Contents:
   read*: enough to approve or comment, not enough to push or merge. An author's token adds
   *Contents: write*, to push its branch.
2. **Restrict updates.** A second ruleset, `swimblocks-merge`, carries the `update` rule ("only
   allow users with bypass permission to update matching refs") on the default branch, with
   repo admins as its only bypass actor. Merging a pull request updates `main`, so only an
   admin can merge, whatever a token allows. It's a ruleset of its own because a bypass applies
   to a whole ruleset. An admin's bypass on `swimblocks-merge` shouldn't stretch to skipping
   review by accident.

**Break glass stays.** Admins keep their `always` bypass on `swimblocks-default`, so a person
can still merge a pull request whose reviews haven't passed: a stuck or broken reviewer never
blocks an urgent fix. GitHub records each bypass in the audit log.

Tokens are stored as Actions secrets in the org, scoped to the repos that use them, and the
workflows that use them run on `pull_request_target`. That runs the base branch's copy of the
workflow, so a pull request can't change the workflow to leak the token. A pull request from
Dependabot gets Actions secrets on `pull_request_target`, because its base branch wasn't made
by Dependabot. Each token expires within a year and is rotated before it does.

**The private-repo gap.** On GitHub Free, private repos have no rulesets and no enforced code
owners. An approval there gates nothing, and no ruleset can stop a merge. The narrow reviewer
token still can't merge, but an author's token can. Until the org moves to GitHub Team, a
private repo relies on its workflows never calling merge.

### Phases

1. **Bots approve, people merge.** Reviewers review and approve in their lane, and never merge.
   The person, or an agent acting for them, merges approved pull requests, which can be one
   step over all of them. The dependency lane goes first ([#112](https://github.com/swimblocks/.github/issues/112)).
2. **More lanes.** Each new lane is a reviewer account, its review and a CODEOWNERS line, in a
   design of its own if it needs one.
3. **Bots merge in their lane.** A lane whose approvals the person has merged unchanged for a
   while gets to merge. That needs CI as a required check
   ([#43](https://github.com/swimblocks/.github/issues/43)), the reviewer's bypass on
   `swimblocks-merge` limited to its lane's pull requests, and an answer to the private-repo gap.

### The first slice: Dependabot

A reusable workflow in this repo, and its caller in each repo, run on every Dependabot pull
request, on `pull_request_target`:

- It reads the update type with `dependabot/fetch-metadata`.
- A patch or minor update whose checks have all passed is approved by
  `swimblocks-dependency-reviewer` and labelled `ready-to-merge`.
- A major update, or a minor one whose release notes mention breaking changes or a migration,
  gets a review comment saying what changes for this repo, and `needs-review`, with no approval.
- A pull request with a failing check gets `needs-review` and nothing else.

It's piloted in semotion-sync (private) and deck-eval-gen (public, with the ruleset), then rolled
out to every repo under [#16](https://github.com/swimblocks/.github/issues/16). Each update stays
its own pull request: small, frequent pull requests are wanted, now that a person no longer
reads each one.

### Accounts and cost

**The plan costs nothing.** GitHub's terms allow one person a single free machine account, and
on GitHub Free org members are free. Phase 1 needs one account, so it's free.

More lanes stay free too, by keeping that one account as the only approver: each lane's
reviewer reports its verdict as a check, and the approver approves a pull request only for the
files whose lane checks passed. CODEOWNERS then has one reviewer team, not one per lane, so
the lanes live in the approving workflow rather than in CODEOWNERS.

Money comes in only by choice:

| Choice | Cost | Buys |
|---|---|---|
| An account per reviewer | GitHub Pro, about $4 a month for each account past the first | Lanes in CODEOWNERS, and each reviewer's approval under its own name |
| GitHub Team | About $4 a user a month, machine users included | Rulesets and code owners in private repos, closing the private-repo gap |

Each account also brings upkeep, paid or not: a token to rotate, 2FA held by a person, and a
team.

## Rollout

1. The person creates `swimblocks-dependency-reviewer`, adds it to the org and to
   `@swimblocks/dependency-reviewers`, and stores its token as an org Actions secret. The
   maintainers join `@swimblocks/maintainers`.
2. `settings.yml` adds `swimblocks-merge` and turns on `require_last_push_approval`. The
   reconciler's ruleset check compares rules, not just names
   ([#45](https://github.com/swimblocks/.github/issues/45)), so a rule GitHub drops doesn't read
   as OK.
3. The workflow and its caller land, with the new CODEOWNERS in the two pilot repos, and the
   reconciler's CODEOWNERS check.
4. After a few weeks of pilot, rollout under #16.

## Verification

- In deck-eval-gen, a green patch update gets an approval from the reviewer that satisfies the
  ruleset, and the pull request shows as mergeable by an admin.
- A major update gets a comment and `needs-review`, and no approval.
- The reviewer's token is refused on the merge endpoint and on a push.
- A non-admin account with write access can't merge into `main` in a public repo.
- A pull request that edits the workflow's caller doesn't change what the run does.
- A pull request that adds a reviewer team to `CODEOWNERS`'s own line can't be approved by
  that reviewer, and the reconciler fails the repo if it's merged anyway.

## Open items

- **0008's grouping.** [0008](0008-dependabot-standard.md) proposes one weekly group for minor
  and patch updates, to cut how many a person reads. Once a reviewer approves them, single
  updates are wanted instead, so a failure names its update. 0008 changes before its rollout.
- **One approver, or an account per reviewer.** One free approver is the plan. Paying for an
  account per reviewer is decided, if ever, before a second lane.
- **The private-repo gap,** decided before phase 3: GitHub Team, or accepting that private repos
  rely on workflows.
- **Moving the readability and security reviews to their own accounts,** if their verdicts
  should approve.
