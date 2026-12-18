# TypeScript style guide

TypeScript code follows the [Google TypeScript Style Guide](https://google.github.io/styleguide/tsguide.html).
Its ID here is `typescript/google`.

Beyond the [general points](README.md), these are the ones that take judgement and that
SwimBlocks TypeScript code is most often held to.

## Modules

Exports are named; there are no default exports, so a thing has one name wherever it's
imported. Code is organised in ES modules, not `namespace`s.

## Types

No `any`. A value whose type isn't known yet is `unknown`, and is narrowed with a check before
it's used. Data from outside the program (`JSON.parse`, a `fetch` response, a file) is checked
where it comes in, so the rest of the code can trust its type.

A type assertion (`x as Foo`) or a non-null assertion (`y!`) only silences the compiler. Write
the runtime check instead; where the code guarantees the type and a check would be noise, keep
the assertion and say in a comment what guarantees it. `@ts-ignore`, `@ts-expect-error` and
`@ts-nocheck` aren't used outside tests.

## Errors

Throw `new Error(...)` or a subclass of `Error`, never a string or a plain object. A `catch`
binds `unknown`: narrow it before reading it. Handle an error once: don't log it and also
rethrow it.

## Async

Every promise is awaited, returned or handled; none is left floating. Work that can run
together runs together (`Promise.all`) rather than awaiting each in turn.
