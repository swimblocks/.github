# 0009 — TypeScript as an org language

Status: implemented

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
| Packages | pnpm |
| Type checking | `tsc --noEmit`, `strict` |
| Lint | ESLint with [typescript-eslint](https://typescript-eslint.io/)'s type-checked rules |
| Format | Prettier |
| Tests | Vitest |

- **Node version:** the current LTS release. As in 0005, the standard names no version number,
  so it never needs updating. In a repo, `package.json`'s `engines.node` is the single source of
  truth; CI reads it (`actions/setup-node` with `node-version-file: package.json`), and nobody
  repeats the version elsewhere. Node releases one LTS line a year from 27 on, so a repo moves
  once a year, when a new line enters LTS in October.
- **pnpm, not npm, Yarn or Bun.** pnpm runs no dependency's install script unless the repo
  allows it by name (`allowBuilds` in `pnpm-workspace.yaml`), which closes the route the npm
  worms of 2025 spread by. It waits before installing a newly published version, and its
  `node_modules` lets code import only what it declares. npm runs every install script and
  can't allow just a few. Bun blocks scripts too, but it is a runtime as well, so it would split
  us from Node LTS. Yarn's Plug'n'Play breaks too many tools to be worth it. The cost is one more
  tool, and pnpm's version is pinned in each repo: `package.json`'s `devEngines.packageManager`,
  which `pnpm init` writes.
- **TypeScript version:** the newest release typescript-eslint supports. Today that is 6.x:
  TypeScript 7, the native compiler, doesn't yet expose the API typescript-eslint needs
  ([typescript-eslint#10940](https://github.com/typescript-eslint/typescript-eslint/issues/10940)).
  Repos move to 7 once a typescript-eslint release supports it. Until then, running two
  compilers side by side isn't worth the speed for repos our size.
- **Tool versions live in the repo.** TypeScript, ESLint, Prettier and Vitest are
  `devDependencies`, so `pnpm-lock.yaml` pins them and CI runs the same versions a
  developer does. Unlike golangci-lint, nothing is pinned in the workflow.
- **Commands**, identical locally and in CI:

  ```bash
  pnpm install --frozen-lockfile
  pnpm exec tsc --noEmit
  pnpm exec eslint .
  pnpm exec prettier --check .
  pnpm exec vitest run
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
  // JavaScript files, this one included, sit outside tsconfig.json, so the type-checked
  // rules can't run on them.
  {
    files: ["**/*.{js,mjs,cjs}"],
    extends: [tseslint.configs.disableTypeChecked],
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
  `eslint-config-prettier` turns off the lint rules that would argue with it. Prettier skips
  what `.gitignore` lists, but would reformat `pnpm-lock.yaml`, which pnpm writes; a committed
  `.prettierignore` holding that one line stops it. The Google guide's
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

The [naming guideline](../../CONTRIBUTING.md#naming-files-and-directories) applies unchanged:
source files are `snake_case`, as the Google guide also has them (`web_bot_auth.ts`,
`web_bot_auth.test.ts`). Many open-source TypeScript projects use `kebab-case`, but that is not
a reason to depart from both. Files whose names a tool fixes, such as `eslint.config.js` and
`pnpm-workspace.yaml`, are left alone.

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

It installs pnpm at the version the repo pins (`pnpm/action-setup`), runs
`actions/setup-node` with `node-version-file: package.json` and pnpm's cache, then
`pnpm install --frozen-lockfile` (fails when `package.json` and `pnpm-lock.yaml` disagree, the
counterpart of `uv sync --locked`), then the type check, lint, format check and tests above, each its own
step so a failure says which gate failed.

### Dependencies

- **Commit `pnpm-lock.yaml`.** Change dependencies with `pnpm add` and `pnpm remove`.
- **Allow install scripts by name.** A dependency that needs its install script (a native
  module, `esbuild`) is listed under `allowBuilds` in `pnpm-workspace.yaml`, reviewed like any
  change. pnpm reports any other that wants one, and doesn't run it.
- **Wait 7 days for new versions**, as [0008](0008-dependabot-standard.md#cooldown) has every
  ecosystem do. Dependabot's `npm` entry sets the cooldown, and `pnpm-workspace.yaml` sets
  `minimumReleaseAge: 10080` (minutes), so a developer's `pnpm add` waits too. Dependabot turns
  pnpm's age gate off for security updates. It doesn't for the transitive dependencies of an
  ordinary update. When one of those was published inside the window, the update fails to
  install ([pnpm#11068](https://github.com/pnpm/pnpm/issues/11068)) and goes through on a
  re-run once it's old enough.

### Dependabot

TypeScript repos use the `npm` ecosystem, which covers pnpm, alongside `github-actions`, as
[0008](0008-dependabot-standard.md)'s table already says.

### Devcontainers

The devcontainer for a TypeScript repo uses the official Node feature at the LTS release and
runs `pnpm install` via `postCreateCommand`, with pnpm installed at the version
`package.json` pins. The snippet lives in `CONTRIBUTING.md`, as Go's does.

## Rollout

All under [#107](https://github.com/swimblocks/.github/issues/107), one pull request each:

1. This design, the [TypeScript style guide](../styleguide/typescript.md) and the readability
   review's TypeScript wiring ([#108](https://github.com/swimblocks/.github/pull/108)).
2. `reusable-typescript-ci.yml`, checked with `actionlint`
   ([#109](https://github.com/swimblocks/.github/pull/109)).
3. `CONTRIBUTING.md` gains TypeScript under Quality gates, Dependencies and Environments, with
   the `eslint.config.js` and devcontainer snippets; `AGENTS.md` under Quality gates;
   `docs/development.md` lists Node as a prerequisite for TypeScript repos;
   `scripts/create-repo.sh` prints the TypeScript CI caller
   ([#110](https://github.com/swimblocks/.github/pull/110)).
4. The calibration report reads `eslint-disable` suppressions alongside `//nolint`, in repos
   with a `tsconfig.json`.

The first new TypeScript repo is the first real exercise of the reusable workflow. Moving
`rems-sync-apps-script` and `tinyurl-plugin` is up to each repo, under its own issue.

## Verification

- **Done:** `actionlint` (v1.7.12) passes on `reusable-typescript-ci.yml`.
- **Done:** the commands and `eslint.config.js` above, run on a scratch repo (pnpm 11.29,
  TypeScript 6.0, ESLint 10.16, typescript-eslint 8.75, Prettier 3.10, Vitest 5.1), pass on
  clean code and catch a floating promise, a non-null assertion and a suppression with no
  reason.
- **Pending:** the workflow runs green on a real runner, the first time a repo's `ci.yml` calls
  it.
- **Pending:** the readability review picks `typescript.md` on a pull request that changes a
  `.ts` file.

## Open items

- **TypeScript 7.** Move when typescript-eslint supports it; the change is a `devDependencies`
  bump in each repo and a line here.
- **Dependabot and pnpm's age gate.** If failed updates from new transitive dependencies are
  frequent, pnpm's fallback to an older version that meets the gate
  ([pnpm#11203](https://github.com/pnpm/pnpm/issues/11203)) or Dependabot reading the gate
  ([dependabot-core#13405](https://github.com/dependabot/dependabot-core/issues/13405)) would
  fix it.
