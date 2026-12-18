# TypeScript style guide

TypeScript code follows the [Google TypeScript Style Guide](https://google.github.io/styleguide/tsguide.html).
Its ID here is `typescript/google`.

The org's ESLint set ([design 0009](../design/0009-typescript-standard.md#lint-and-format))
enforces the parts a machine can check: no `any`, no non-null assertions, no floating promises,
no `@ts-ignore`, throwing only `Error`s, and a strict type check under it. Prettier owns the
formatting. Beyond the [general points](README.md), these are the ones that take judgement and
that SwimBlocks TypeScript code is most often held to.

## Modules

Exports are named; there are no default exports, so a thing has one name wherever it's
imported. Code is organised in ES modules, not `namespace`s.

## Types

Data from outside the program (`JSON.parse`, a `fetch` response, a file) is `unknown` until it's
checked, and it's checked where it comes in, so the rest of the code can trust its type.

A type assertion (`x as Foo`) only silences the compiler. Write the runtime check instead; where
the code guarantees the type and a check would be noise, keep the assertion and say in a comment
what guarantees it.

## Errors

A subclass of `Error` earns its place when a caller tells it apart; otherwise throw `Error` with
a message that says what went wrong. Handle an error once: don't log it and also rethrow it.

## Async

Work that can run together runs together (`Promise.all`) rather than awaiting each in turn.

## Lint findings

A suppression names its rule and says why the finding doesn't apply here, in terms a reader can
check: `// eslint-disable-next-line @typescript-eslint/no-unsafe-assignment -- the schema check
above proves the shape`. Suppress one line, not a file.
