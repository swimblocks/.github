# 0010 — Review scopes, and one approver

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

The goal is that bots open, review and approve changes within a scope each, and that a person
reads only what carries real risk: a major version, a migration, a question a reviewer can't
answer. And it should cost nothing.

## Design

Two kinds of bot, kept apart:

- **Reviewers** read a pull request in one scope each, comment, and report a verdict as a check.
  They run as GitHub Actions jobs, as the readability and security reviews do today, so they
  need no account of their own.
- **One approver**, a machine user, approves a pull request when every scope that covers its
  changes has passed and every review thread is resolved. It reviews nothing itself.

Only an account can be a code owner: a GitHub App or `github-actions[bot]` can't. Only an account
with write access can give an approval that counts toward a ruleset's required reviews. So the
approver is the one account the design needs, and GitHub's terms allow one person a single free
machine account.

### Reviewers, as checks

Each scope has a reviewer, a job in a reusable workflow in this repo, with a check named for it:
`review / dependencies`, `review / security`, and so on. A reviewer:

- reads the files of the pull request that are in its scope, against its guide;
- comments in threads on what it finds, and resolves its own threads when a later push fixes
  them;
- reports its check as passed, failed, or neutral when none of the pull request's files are in
  its scope.

The existing readability review (`review / review`) and security review (`security / secrets`)
are reviewers in this sense already. New scopes join as their reviews are built.

### Review scopes, in one file per repo

A repo's scopes are defined in `.github/review-scopes.yml`: for each scope, the files it covers and
the check that reports its verdict.

```yaml
scopes:
  dependencies:
    check: review / dependencies
    paths: [pyproject.toml, uv.lock, "**/go.mod", "**/go.sum"]
```

A file in no scope belongs to the maintainers alone, and the approver never approves a pull
request that changes one. Today that's everything but dependency manifests and lockfiles.

The approver reads this file from the base branch, never from the pull request, so a pull
request can't widen the scopes it's judged by.

### The approver

The approver is a machine user, `swimblocks-approver`, the only member of the team
`@swimblocks/approvers`, with write access to every repo.

It runs in one place: a workflow, `approve.yml`, in this repo, never in the repos it approves in.
Every ten minutes, and on `workflow_dispatch`, it searches the org for open pull requests that
touch only scoped files. When there are none, which is most of the time, it stops there, after one
search. Otherwise it decides each one again from scratch. A pull request waits at most ten minutes
once it's ready.

It polls because the events that matter (a check finishing, a thread resolved) happen in the other
repos, and sending one to this repo would take a token in every repo that can write here
(`repository_dispatch` needs *Contents: write*). That's a worse trade than polling: this repo is
public, so its Actions minutes are free, and a run that finds nothing takes seconds. GitHub
disables a schedule after 60 days without a commit, which the weekly settings release prevents. It approves as the approver when:

1. no changed file is `CODEOWNERS` or under `.github/`, whatever the scopes say;
2. every changed file is in some scope;
3. every scope covering a changed file has passed its check, on the pull request's latest commit;
4. every review thread on the pull request is resolved;
5. the pull request's other required checks have passed.

Otherwise it does nothing, and says why in its job summary. If a later push dismisses its
approval (`dismiss_stale_reviews_on_push`), it decides again on the new commit.

The relationship between reviewers and the approver is therefore defined in two places, both
under maintainers' control: `review-scopes.yml` says which check speaks for which files, and the
approver's workflow says what "satisfied" means.

### CODEOWNERS gives the approver the scopes' files

CODEOWNERS names only teams, never a person's or a bot's account. The approver's team sits beside
the maintainers on the files that are in a scope:

```
*                          @swimblocks/maintainers
pyproject.toml             @swimblocks/maintainers @swimblocks/approvers
uv.lock                    @swimblocks/maintainers @swimblocks/approvers
**/go.mod                  @swimblocks/maintainers @swimblocks/approvers
**/go.sum                  @swimblocks/maintainers @swimblocks/approvers
/.github/                  @swimblocks/maintainers
/CODEOWNERS                @swimblocks/maintainers
```

CODEOWNERS is last-match-wins: for each file only the last line that matches counts. So `*` comes
first, as the default, and each later line replaces it for the files it names. That's also why the
maintainers appear on the approver's lines: a line replaces the owners, it doesn't add to them, and
without the maintainers there a person couldn't approve a lockfile.

A pull request needs an approval from an owner of every owned file it changes, so the approver can
only satisfy a pull request whose files it owns, which is the same set `review-scopes.yml` puts in
scopes. The reconciler fails a repo where the two disagree.

**A change to CODEOWNERS or to the scopes always needs a person.** The last two lines give
`CODEOWNERS` and everything under `.github/` (the scopes file and the workflows) back to the
maintainers alone. They're needed: `**/go.mod` also matches a `.github/tools/go.mod`, and no
earlier line can be written to leave `.github/` out. Coming last, they win over every scope line.
The approver also refuses any pull request that touches those paths (rule 1 above), whatever
CODEOWNERS says, so a new file there can't slip past before the reconciler next runs.

### The reconciler checks ownership

`scripts/apply_settings.py` gains `verify_codeowners(repo)`, run by `rollout.yml` on every repo
beside `verify_required_files`. Like the other `verify_*` functions it changes nothing: it reports
`FAIL` and fails the rollout. It reads the repo's `CODEOWNERS` and `.github/review-scopes.yml` from
the default branch, works out each tracked file's effective owners with last-match-wins, and fails
the repo if:

- any line names an account rather than a team;
- `@swimblocks/approvers` is an effective owner of `CODEOWNERS`, of any file under `.github/`, or
  of a file that no scope in `review-scopes.yml` covers;
- a file a scope covers isn't owned by `@swimblocks/approvers`;
- any line, including `*`, leaves out `@swimblocks/maintainers`.

`docs/reconciler.md` describes the check, as it does the others. It's in the pilot's definition of
done (Rollout step 3), so the approver doesn't go live in a repo the reconciler can't yet check.

### Planned scopes

| Scope | Reviews | Covers | Phase 1 |
|---|---|---|---|
| Dependencies | Version bumps; licences of what's added ([#99](https://github.com/swimblocks/.github/issues/99)) | Manifests and lockfiles | Dependabot pull requests |
| Security | Known vulnerabilities ([#98](https://github.com/swimblocks/.github/issues/98)), secrets | No files: a required check on every pull request | Today's `security / secrets` |
| CI and workflows | Workflows | `.github/` | Maintainers only, always |
| Infrastructure and deploy | Terraform, `Dockerfile`, deploy workflows | Those files | Maintainers only |
| API contracts | `api/**/*.proto`, generated code | Those files | Maintainers only |
| Service code | Everything else | `*` | Maintainers only |

Security covers no files, because vulnerabilities aren't in one place; it gates every pull request
as a required check instead. `.github/` stays with the maintainers for good, because it holds the
approver's own rules. GitHub Actions version bumps edit workflow files, so they keep coming to a
person.

### Separation of duties

- **No account approves its own work.** GitHub refuses an author's approval of their own pull
  request, and `require_last_push_approval` turns on in `swimblocks-default`, so the account that
  pushed the latest commit can't approve it either.
- **The approver never authors or pushes.** Its token can't (below).
- **Agents working for a person act as that person.** Their pull requests are the person's, so the
  approver can approve them, within the scopes, and a person merges them.
- **A bot that authors** (a security agent opening a dependency fix, say) is reviewed by the
  scope's reviewer and approved by the approver, like anyone else.

### Tokens, and keeping merges off the bots

Write access is needed for an approval to count, and write access is also enough to merge. Two
guards keep merges off the approver:

1. **A narrow token.** Its fine-grained token has *Pull requests: write* and *Contents: read*:
   enough to approve, not enough to push or merge.
2. **Restrict updates.** A second ruleset, `swimblocks-merge`, carries the `update` rule ("only
   allow users with bypass permission to update matching refs") on the default branch, with repo
   admins as its only bypass actor. Merging a pull request updates `main`, so only an admin can
   merge, whatever a token allows. It's a ruleset of its own because a bypass applies to a whole
   ruleset.

**Break glass stays.** Admins keep their `always` bypass on `swimblocks-default`, so a person can
still merge a pull request whose reviews haven't passed: a stuck or broken reviewer never blocks
an urgent fix. GitHub records each bypass in the audit log.

The token is a secret of an environment, `approver`, on this repo alone, and the environment only
releases it to runs on `main`. `main` here is gated by the maintainers' review, so no unreviewed
workflow can read the token: a workflow added on another branch, or in any other repo, never sees
it. The repos the approver works in hold no copy of it, which also means GitHub Free's rule that
private repos don't get the org's secrets doesn't matter. The token expires within a year and is
rotated before it does.

**The private-repo gap.** On GitHub Free, private repos have no rulesets and no enforced code owners.
An approval there gates nothing, and no ruleset stops a merge; it's still the signal that a pull
request is ready. The approver's narrow token still
can't merge, but an authoring bot's token can. Until the org moves to GitHub Team, a private repo
relies on its workflows never calling merge.

### Phases

1. **Bots approve, people merge.** The dependency scope's reviewer and the approver go live; neither
   merges. A person, or an agent acting for them, merges approved pull requests, which can be one
   step over all of them ([#112](https://github.com/swimblocks/.github/issues/112)).
2. **More scopes.** Each is a reviewer job, a `review-scopes.yml` entry and CODEOWNERS lines, in a
   design of its own if it needs one.
3. **Bots merge in their scope.** Once a scope's approvals have been merged unchanged for a while,
   the approver merges what it approves there. That needs CI as a required check
   ([#43](https://github.com/swimblocks/.github/issues/43)), the approver's bypass on
   `swimblocks-merge` limited to those pull requests, and an answer to the private-repo gap.

### The first slice: Dependabot

The dependency reviewer runs on every Dependabot pull request:

- It reads the update type with `dependabot/fetch-metadata`.
- A patch or minor update passes `review / dependencies`.
- A major update, or a minor one whose release notes mention breaking changes or a migration, gets
  a thread saying what changes for this repo, and fails the check until a person resolves the
  thread or merges by hand.

The approver then approves when the rules above hold, and labels the pull request `ready-to-merge`.
It's piloted in semotion-sync (private) and deck-eval-gen (public, with the ruleset), then rolled
out to every repo under [#16](https://github.com/swimblocks/.github/issues/16). Each update stays its
own pull request: small, frequent pull requests are wanted, now that a person no longer reads each
one.

### Cost

**Nothing.** One free machine account, and on GitHub Free org members are free. Reviewers are
Actions jobs.

Money comes in only by choice:

| Choice | Cost | Buys |
|---|---|---|
| An account per reviewer | GitHub Pro, about $4 a month each, past the free one | Each reviewer approves under its own name, and scopes live in CODEOWNERS teams rather than `review-scopes.yml` |
| GitHub Team | About $4 a user a month, machine users included | Rulesets and code owners in private repos, closing the private-repo gap |

The account brings upkeep either way: a token to rotate, and 2FA held by a person.

## Rollout

1. The person creates `swimblocks-approver`, adds it to the org and to `@swimblocks/approvers`, and
   stores its token in the `approver` environment on this repo, limited to `main`. The maintainers join `@swimblocks/maintainers`.
2. `settings.yml` adds `swimblocks-merge` and turns on `require_last_push_approval`. The reconciler's
   ruleset check compares rules, not just names
   ([#45](https://github.com/swimblocks/.github/issues/45)), so a rule GitHub drops doesn't read as OK.
3. `verify_codeowners` lands in the reconciler first, then the dependency reviewer, the approver's
   workflow and their callers, with `review-scopes.yml` and the new CODEOWNERS in the two pilot
   repos. The approver's token goes into the environment only once `verify_codeowners` passes on
   both.
4. After a few weeks of pilot, rollout under #16.

## Verification

- In deck-eval-gen, a green patch update passes `review / dependencies`, gets the approver's
  approval, satisfies the ruleset, and shows as mergeable by an admin.
- A major update fails `review / dependencies` with a thread, and gets no approval until the thread
  is resolved.
- A pull request that changes a file in no scope gets no approval.
- A pull request that changes `review-scopes.yml`, or anything under `.github/`, gets no approval.
- A workflow pushed on a branch other than `main` here, or in another repo, can't read the token.
- A pull request whose last check passes is approved within ten minutes.
- The approver's token is refused on the merge endpoint and on a push.
- A non-admin account with write access can't merge into `main` in a public repo.
- The reconciler fails a repo whose CODEOWNERS and `review-scopes.yml` disagree.

## Open items

- **0008's grouping.** [0008](0008-dependabot-standard.md) proposes one weekly group for minor and
  patch updates, to cut how many a person reads. Once the approver handles them, single updates are
  wanted instead, so a failure names its update. 0008 changes before its rollout.
- **Org-wide scope defaults.** Every repo's `review-scopes.yml` may end up the same; if so, the
  reconciler could supply it, as it does the review callers.
- **The private-repo gap,** decided before phase 3: GitHub Team, or accepting that private repos
  rely on workflows.
