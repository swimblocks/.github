# 0009 — TypeScript as an org language

Status: proposed

Tracking issue: [#107](https://github.com/swimblocks/.github/issues/107).

## Context

SwimBlocks standardises Python ([0004](0004-uv-standard.md)) and Go
([0005](0005-go-standard.md)): each has a style guide, an org lint set, a reusable CI workflow,
a devcontainer snippet and a line in `create-repo.sh`. Some code can only be JavaScript, or is
best written in it: anything that runs in a browser, and platforms whose runtime is JavaScript.
The org already has two such repos (`rems-sync-apps-script`, `tinyurl-plugin`), and each sets
itself up its own way, with no lint set, no shared CI and nothing for the readability review to
hold it to.

TypeScript is how that code is usually written now, and the same reasoning as 0005 applies: if
it isn't admitted as a first-class option, each repo that needs it invents its own toolchain.
This record makes it a first-class option, standardised to the same level as Python and Go.

Neither Python nor Go is being replaced.

## Design

### When to choose it

- **TypeScript** for code that runs in a browser or on a JavaScript runtime: web front ends,
  browser extensions, and platforms that only run JavaScript.
- **Go** for services and long-running backends, and **Python** where its libraries are the
  reason ([0005](0005-go-standard.md#when-to-choose-which)).
- A service is written in Go even when its front end is TypeScript. Neither is a rule; the
  repo's design says which it uses and why.

Plain JavaScript isn't a separate option. A new repo writes TypeScript; existing JavaScript
repos move to it under their own issues, or not at all where the platform makes it not worth
it.

### Style

The [Google TypeScript Style Guide](https://google.github.io/styleguide/tsguide.html), with the
points that take judgement in [`docs/styleguide/typescript.md`](../styleguide/typescript.md).
The readability review applies it to `.ts`, `.tsx`, `.mts` and `.cts` changes.

### Toolchain

The common setup among TypeScript practitioners, with nothing exotic:

| Job | Tool |
|---|---|
| Runtime | Node.js, the current LTS release |
| Packages | npm, which ships with Node |
| Type checking | `tsc --noEmit`, `strict` |
| Lint | ESLint with [typescript-eslint](https://typescript-eslint.io/)'s type-checked rules |
| Format | Prettier |
| Tests | Vitest |

- **Node version:** the current LTS release. As in 0005, the standard names no version number,
  so it never needs updating. In a repo, `package.json`'s `engines.node` is the single source of
  truth; CI reads it (`actions/setup-node` with `node-version-file: package.json`), and nobody
  repeats the version elsewhere. Node releases one LTS line a year from 27 on, so a repo moves
  once a year, when a new line enters LTS in October.
- **npm, not pnpm or Yarn.** It's already installed wherever Node is, and Dependabot's `npm`
  ecosystem handles it. pnpm's stricter dependency layout and default refusal to run install
  scripts are real gains, but not enough to put a second package manager on every machine. Its
  current default age gate also fails Dependabot pull requests whenever a transitive dependency
  is newer than a day (see Dependencies). Revisit pnpm if an install script ever causes a
  problem.
- **TypeScript version:** the newest release typescript-eslint supports. Today that is 6.x:
  TypeScript 7, the native compiler, doesn't yet expose the API typescript-eslint needs
  ([typescript-eslint#10940](https://github.com/typescript-eslint/typescript-eslint/issues/10940)).
  Repos move to 7 once a typescript-eslint release supports it. Until then, running two
  compilers side by side isn't worth the speed for repos our size.
- **Tool versions live in the repo.** TypeScript, ESLint, Prettier and Vitest are
  `devDependencies`, so `package-lock.json` pins them and CI runs the same versions a
  developer does. Unlike golangci-lint, nothing is pinned in the workflow.
- **Commands**, identical locally and in CI:

  ```bash
  npm ci
  npx tsc --noEmit
  npx eslint .
  npx prettier --check .
  npx vitest run
  ```

### Compiler settings

Every repo's `tsconfig.json` sets `"strict": true` and `"noUncheckedIndexedAccess": true`, so
an index into an array or record may be `undefined` until checked. Further options
(`target`, `module`, `lib`) depend on where the code runs, and are the repo's choice.

### Lint and format

ESLint's flat configuration, in a committed `eslint.config.js`. Every TypeScript repo carries
the same one, unchanged, as Go repos do `.golangci.yml`:

```js
import comments from "@eslint-community/eslint-plugin-eslint-comments/configs";
import js from "@eslint/js";
import prettier from "eslint-config-prettier/flat";
import { defineConfig } from "eslint/config";
import tseslint from "typescript-eslint";

export default defineConfig(
  { ignores: ["dist/", "coverage/"] },
  js.configs.recommended,
  tseslint.configs.strictTypeChecked,
  tseslint.configs.stylisticTypeChecked,
  comments.recommended,
  {
    languageOptions: { parserOptions: { projectService: true } },
    linterOptions: { reportUnusedDisableDirectives: "error" },
    rules: {
      "@eslint-community/eslint-comments/require-description": "error",
    },
  },
  prettier,
);
```

- **`strictTypeChecked`, not `recommendedTypeChecked`,** for the reason 0007 turned on every Go
  linter: findings are cheap to fix or suppress with a reason, and the calibration report shows
  which rules earn their place. It adds, among others, `no-non-null-assertion` and
  `use-unknown-in-catch-callback-variable`, both points the Google guide makes.
- **Every suppression says why,** `// eslint-disable-next-line <rule> -- <reason>`, as a
  `//nolint` does in Go. `require-description` enforces it, and a suppression that no longer
  suppresses anything is an error.
- **Prettier owns formatting,** with its defaults and no configuration file.
  `eslint-config-prettier` turns off the lint rules that would argue with it. The Google guide's
  formatting rules come from Google's own formatter; Prettier is ours.

The configuration is written out once, in `CONTRIBUTING.md`, and each repo copies it. To turn a
rule on or off, change it there, and every repo takes the change; no repo edits its own copy.

Biome would do lint and format in one fast tool with no type-aware setup, but its rules don't
yet cover the type-checked ones (`no-floating-promises`, the `no-unsafe-*` family) that catch
the bugs TypeScript code most often has. The tools run in CI either way, so how many there are
costs little.

### Layout

- Source in `src/`, tests beside the code as `<file>.test.ts`, fixtures in a `testdata/`
  directory beside the tests that use them.
- Built output in `dist/`, gitignored. A repo that runs TypeScript directly, or whose platform
  builds it, has no `dist/`.

### Naming

The [naming guideline](../../CONTRIBUTING.md#naming-files-and-directories) applies. Source files
are `kebab-case`, as the Google guide's examples and most TypeScript projects are:
`web-bot-auth.ts`, `web-bot-auth.test.ts`.

### Tests

Vitest, with its own `expect`. The Faker rule for fixtures holds: TypeScript repos use
[`@faker-js/faker`](https://fakerjs.dev/) with the `en_CA` locale, seeded. Tests never touch
live sites.

### Reusable CI

A new `reusable-typescript-ci.yml` beside the Python and Go ones. A repo's `ci.yml` is a thin
caller:

```yaml
jobs:
  ci:
    uses: swimblocks/.github/.github/workflows/reusable-typescript-ci.yml@main
```

It runs `actions/setup-node` with `node-version-file: package.json` and npm's cache, then
`npm ci` (fails when `package.json` and `package-lock.json` disagree, the counterpart of
`uv sync --locked`), then the type check, lint, format check and tests above, each its own
step so a failure says which gate failed.

### Dependencies

- **Commit `package-lock.json`.** Change dependencies with `npm install` and `npm uninstall`.
- **Wait 7 days for new versions**, as [0008](0008-dependabot-standard.md#cooldown) has every
  ecosystem do. Dependabot's `npm` entry sets the cooldown; the repo's `.npmrc` sets
  `min-release-age=7` (npm 11.10 or later), so a developer's `npm install` waits too. Whether
  npm's age gate holds back a Dependabot security update is 0008's open question for uv's,
  and the same test answers it.

### Dependabot

TypeScript repos use the `npm` ecosystem alongside `github-actions`, as
[0008](0008-dependabot-standard.md)'s table already says.

### Devcontainers

The devcontainer for a TypeScript repo uses the official Node feature at the LTS release and
runs `npm ci` via `postCreateCommand`. The snippet lives in `CONTRIBUTING.md`, as Go's does.

## Rollout

All under [#107](https://github.com/swimblocks/.github/issues/107), one pull request each:

1. This design, the [TypeScript style guide](../styleguide/typescript.md) and the readability
   review's TypeScript wiring.
2. `reusable-typescript-ci.yml`, checked with `actionlint`.
3. `CONTRIBUTING.md` gains TypeScript under Quality gates, Dependencies and Environments, with
   the `eslint.config.js` and devcontainer snippets; `AGENTS.md` under Quality gates;
   `docs/development.md` lists Node as a prerequisite for TypeScript repos;
   `scripts/create-repo.sh` prints the TypeScript CI caller.
4. The calibration report reads `eslint-disable` suppressions alongside `//nolint`.

The first new TypeScript repo is the first real exercise of the reusable workflow. Moving
`rems-sync-apps-script` and `tinyurl-plugin` is up to each repo, under its own issue.

## Verification

- **Pending:** `actionlint` passes on `reusable-typescript-ci.yml`.
- **Pending:** the workflow runs green on a real runner, the first time a repo's `ci.yml` calls
  it.
- **Pending:** the readability review picks `typescript.md` on a pull request that changes a
  `.ts` file.

## Open items

- **TypeScript 7.** Move when typescript-eslint supports it; the change is a `devDependencies`
  bump in each repo and a line here.
- **Install scripts.** npm runs dependencies' install scripts, which is how several npm worms
  spread. `ignore-scripts=true` breaks packages that need them, and npm can't allow just a few.
  If that becomes a problem, it is the case for pnpm.
