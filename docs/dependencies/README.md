# SwimBlocks dependency guide

How SwimBlocks repos keep the code they depend on current, and take new versions safely. These
rules apply in every repo, and are how each repo meets the
[security guide](../security/README.md#dependencies)'s `security/dependencies`.

**`settings.yml` and the reconciler enforce this guide.** The reconciler
([`docs/reconciler.md`](../reconciler.md)) turns Dependabot's alerts and security updates on in
every repo, and turns them back on if they're turned off. Nothing checks a repo's
`dependabot.yml` against this guide yet. The reconciler will
([#16](https://github.com/swimblocks/.github/issues/16)).

Each rule has an ID, `dependencies/` and its heading (`dependencies/cooldown`), so a review
comment can say which rule it applies.

The decisions behind these rules are in
[design 0008](../design/0008-dependabot-standard.md).

## Alerts

Dependabot alerts and Dependabot security updates are on in every repo.

- **Alerts** raise a known vulnerability in a dependency on the repo's Security tab.
- **Security updates** propose its fix as a pull request, as soon as there is one.

They're repo settings, not `dependabot.yml` keys. [`settings.yml`](../../.github/settings.yml)
turns both on (`dependabot:`), in private repos as well as public ones. A repo never turns them
off.

## Dependabot

Every repo has a `.github/dependabot.yml` with an entry for each ecosystem it uses, found from
the files in its tree:

| File | Ecosystem | Directory |
|---|---|---|
| `.github/workflows/*.yml` | `github-actions` | `/` (every repo) |
| `uv.lock` | `uv` | its directory |
| `requirements*.txt` or `pyproject.toml`, with no `uv.lock` beside it | `pip` | its directory |
| `go.mod` | `gomod` | its directory |
| `package.json` | `npm` | its directory |
| `Dockerfile` | `docker` | its directory |
| `*.tf` | `terraform` | its directory |
| `.devcontainer/devcontainer.json` | `devcontainers` | `/` |

An ecosystem in more than one directory has `directories:` listing them, or a glob that matches
them.

Each entry:

- **Runs weekly** (`schedule.interval: weekly`), on Dependabot's default day, Monday.
- **Waits the [cooldown](#cooldown)**, or longer.
- **Groups minor and patch updates.** Each week, an ecosystem's minor and patch updates arrive
  together as one pull request, and each major update as its own. That's one CI run and one
  review per ecosystem a week, not one per dependency. Majors carry the breaking changes, so
  each stays alone and a person merges it. The group doesn't touch security updates, which
  still arrive one fix at a time, straight away.

```yaml
version: 2
updates:
  - package-ecosystem: uv
    directory: /
    schedule:
      interval: weekly
    cooldown:
      default-days: 7
    groups:
      minor-and-patch:
        update-types: [minor, patch]
```

**When a grouped pull request fails,** it doesn't say which update broke it, so find the one in
the CI log. `@dependabot ignore <dependency>` takes that update out of the group until it's
fixed.

**A repo adds what it needs beyond that:** more directories, `ignore` rules, labels.
`open-pull-requests-limit` stays at Dependabot's default of five; security updates have their
own fixed limit of ten.

**Exceptions.** A directory that shouldn't get version updates, such as a prototype, keeps its
entry with `open-pull-requests-limit: 0`. That turns its version updates off and keeps its
security updates. The exception is in the repo's own file, made in a pull request so it's
reviewed.

## Cooldown

Every entry waits **7 days** after a version is published before proposing it
(`cooldown: default-days: 7`), in every ecosystem, and for patch, minor and major updates alike.
A repo may wait longer, never shorter, and a `semver-*-days` override is no shorter either.

A compromised release is usually found and pulled within hours, but some have stayed up for
days. Seven days gives the people who find them that time before a SwimBlocks repo takes the
version. Compromised releases are mostly patch bumps, so patches wait as long as anything else.

Cooldown never delays a security update: a fix for a known vulnerability is proposed as soon as
it's published.
