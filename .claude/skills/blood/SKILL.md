---
name: blood
description: How to write, check and test Blood (.blood) code in this repository. Read before writing or changing any .blood file; the language is newer than most training data and changes every release.
---

# Writing Blood for BloodCode

Blood is pre-alpha (this repo is checked against 0.0.25). Trust the compiler over memory, including over this file.

## Check and test

    npm ci --ignore-scripts --prefix tools   # once
    node tools/blood.mjs                     # check all modules, test all modules
    node tools/blood.mjs buffer              # check and test src/buffer.blood only

This uses the unofficial WebAssembly build of the compiler. It type-checks, checks ownership and
effects, and interprets tests. It does **not** produce native binaries, and interpreted timings say
nothing about native speed, so never quote them.

Rules the runner imposes (see the header of `tools/blood.mjs`):

- One file per module: `src/<module>.blood`, first line `namespace bloodcode.<module>`.
- Refer to another module in full (`bloodcode.buffer.Buffer`); there are no imports.
- Every top-level name, private ones included, is unique across modules. Prefix helpers.
- A test starts with `test "` in column 0 and ends with `}` in column 0.

## Language facts, verified with the checker

- `let` is mutable. Integers never convert implicitly: `n.to_u64()`, not `as`. Overflow traps.
- Lists are `Vec<T>`, written `[]` or `[1, 2]`. There is no `List`, and no `.iter()`: use `for x in xs`.
- `str.len()` is bytes, not characters.
- Methods are `fn Type.name(x: Type, ...)`, called `x.name(...)`.
- Plain parameters borrow; `mut p` and `move p` are repeated at the call: `f(mut a, move b)`.
- Host access is an effect: `needs { std.sys.Fs }`. Failures are typed: `fails { std.sys.IoError }`.
  Handle with `?`, `?? default`, or `try { ... } catch { ... }`. In a test, `?` fails the test.
- Test host code with `provide { std.sys.MemFs } { ... }` and similar in-memory layers.
- Closures that capture cannot be stored or returned; pass them straight to a call.
- `'a'` is an integer (a byte), not a string. `s.byte(i)` reads one.
- Only `//` and `///` comments; there are no `/* */`.
- Strings interpolate `$name` and `${expr}`; a literal `$` before a name or `{` is `$$`. Raw: `r"..."`, `r#"..."#`.
- `str` has no `+`: interpolate or `push`. `match` works on `str`, with `|` patterns.
- Lookups such as `rfind` fail with `std.NotFound` instead of returning an Option: use `?? default`.
- Property tests with parameters, `test "name" (seed: u64, mut random: std.Tape)`, work in the native
  toolchain, but this repository's runner rejects them. In a plain test, loop over
  `let r = std.rand.seeded(seed)` and `r.below(n)`.
- Slicing a `str` inside a character traps; `s.byte(i)` and slicing a `[u8]` do not. A `str` can be
  passed as `[u8]`. `s.floor_char_boundary(i)` finds a safe place to cut.
- A slice is a view. Store it with `.to_owned()`; return it as `-> view str from { param }`.
- Plain parameters cannot be reassigned, integers included: copy with `let` first.
- `try f()` gives a `Result` when `f` has one failure type. With several, write `let x: Option<T> = try f()`.
- `split_once` returns `std.text.Pair { before, after }`, not a tuple. `assert` takes no message.
- `std.sys.Process.run` fails on a nonzero exit; `run_status` returns it. To fake a process in a test,
  write a partial layer: `layer Fake(x: T): std.sys.Process needs { std.sys.Process } { fn op ... .. }`.

## Finding an API

Call it wrongly on purpose and read the diagnostic: it names missing effects, similar methods and
expected types. `x.nope()` on a service lists its methods.

## std.sys.Fs notes

- `Fs.list` is unsorted. `Fs.read_regular_bounded(path, max)` refuses larger files and directories.
- `std.sys.write_text` needs the parent directory: `Fs.make_dir_all` first.
- In `MemFs`, `Fs.stat` describes a symlink itself (`stat(resolve(p)?)` follows it) and mode bits are ignored.
