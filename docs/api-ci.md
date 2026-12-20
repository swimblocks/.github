# API CI

[`reusable-api-ci.yml`](../.github/workflows/reusable-api-ci.yml) checks a protobuf-first API
definition ([design 0006](design/0006-aep-apis.md)). A repo with an API calls it from its own
`ci.yml`, beside its language workflow.

## What it checks

In the directory holding `buf.yaml`:

| Step | Fails when |
|---|---|
| Generated files are current | Running `generate-command` changes a committed file, or adds one |
| buf lint | The protos break buf's lint rules, as the repo's `buf.yaml` configures them |
| buf format | A proto is not formatted as `buf format` writes it |
| buf breaking | On a pull request, the definition breaks wire or JSON compatibility with the base (the rules in `buf.yaml`'s `breaking`). Skipped when the base has no `buf.yaml` there yet |
| AEP protobuf linter | api-linter finds an AEP violation in `proto-files` |
| AEP OpenAPI linter | Spectral, with the repo's ruleset, finds an error or a warning in `openapi-documents` |

Each lint step runs even when an earlier one fails, so one run shows every finding.

## Calling it

```yaml
jobs:
  api:
    uses: swimblocks/.github/.github/workflows/reusable-api-ci.yml@main
    with:
      working-directory: api            # where buf.yaml is; default .
      proto-root: proto                 # the buf module's directory; default api
      proto-files: swimblocks/almanac/v1/almanac_service.proto
      openapi-documents: gen/openapi/almanac_service.openapi.yaml
      spectral-ruleset: .spectral.yaml  # default
      generate-command: buf generate
```

| Input | Default | What it is |
|---|---|---|
| `working-directory` | `.` | The directory holding `buf.yaml`, relative to the repo root. Every other path is relative to it. |
| `proto-root` | `api` | The buf module's directory, which the proto files' import paths start from |
| `proto-files` | (required) | The proto files api-linter checks, space-separated, relative to `proto-root` |
| `api-linter-config` | `api-linter.yaml` | api-linter's configuration; not passed when the file does not exist |
| `openapi-documents` | empty | The OpenAPI documents Spectral checks, space-separated; empty skips Spectral |
| `spectral-ruleset` | `.spectral.yaml` | The Spectral ruleset |
| `generate-command` | empty | Regenerates every file made from the definition; empty skips the check |
| `tools-ref` | `main` | The ref of this repo whose `tools/api` pins the tools; match the ref the workflow is called at |

The configuration is the repo's own: `buf.yaml` (lint and breaking rules), `buf.lock`,
`api-linter.yaml`, and the Spectral ruleset, which extends the AEP ruleset:

```yaml
extends:
  - "@aep_dev/aep-openapi-linter"
```

Each rule turned off in them carries its reason, and the deviation is in the design.

`generate-command` runs with bash, with the pinned tools on `PATH` (`buf`, `protoc-gen-go`,
`protoc-gen-go-grpc`, `protoc-gen-grpc-gateway`, `protoc-gen-connect-openapi`), so a
`buf.gen.yaml` can name them as `local: protoc-gen-connect-openapi`. A repo that pins its own
code generators, as fetch-service does, uses those instead.

## Tools

[`tools/api/go.mod`](../tools/api/go.mod) pins buf, api-linter and the protoc plugins;
[`tools/api/package.json`](../tools/api/package.json) pins Spectral and the AEP OpenAPI ruleset.
Dependabot proposes updates weekly. api-linter publishes no releases, so its pin is a commit.

## Running the checks locally

From a clone of this repo beside yours, install the tools once:

```bash
GOBIN="$HOME/go/bin" go -C ../.github/tools/api install tool
npm ci --prefix ../.github/tools/api
```

Then, in the directory holding `buf.yaml`:

```bash
buf lint
buf format --diff --exit-code
buf breaking --against "$(git rev-parse --show-toplevel)/.git#branch=main,subdir=<dir>"
buf build -o /tmp/api.binpb
api-linter --config api-linter.yaml --descriptor-set-in /tmp/api.binpb -I <proto-root> \
  --set-exit-status <proto-files>
NODE_PATH=<path to .github>/tools/api/node_modules \
  <path to .github>/tools/api/node_modules/.bin/spectral lint --fail-severity=warn \
  --ruleset .spectral.yaml <openapi-documents>
```

Leave out `subdir` when `buf.yaml` is at the repo root.
