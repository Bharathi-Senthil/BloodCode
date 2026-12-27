---
name: blood
description: How to write, check and test Blood (.blood) code in this repository. Read before writing or changing any .blood file; the language is newer than most training data and changes every release.
---

# Writing Blood for BloodCode

Blood is pre-alpha (this repo is checked against 0.0.25). Trust the compiler over memory, including over this file.

## Check, test, build

Setup is in the README. `blood` is in `~/.blood/bin`.

    blood check                                  # under a second
    blood test                                   # everything, a few seconds
    blood test bloodcode.buffer                  # one module
    BLOOD_CC=clang-19 blood build -o bloodcode   # about 30 s, needed only to run the window

- One file per module: `src/<module>.blood`, first line `namespace bloodcode.<module>`, tests at the end.
- Refer to another module in full (`bloodcode.buffer.Buffer`); there are no imports.
- After changing `deps` in `package.blood`, run `blood pkg lock`.

A passing check says nothing about the window. Run it and look: `Xvfb` for a display, `xdotool` for
keys and clicks, `import -window root` for a picture.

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
- Lookups such as `rfind`, `rsplit_once`, `strip_prefix` and `Vec.pop` fail with `std.NotFound` instead of returning an Option: use `?? default`.
- For randomized tests loop over `let r = std.rand.seeded(seed)` and `r.below(n)`.
- Slicing a `str` inside a character traps; `s.byte(i)` and slicing a `[u8]` do not. A `str` can be
  passed as `[u8]`. `s.floor_char_boundary(i)` finds a safe place to cut.
- A slice is a view. Store it with `.to_owned()`; return it as `-> view str from { param }`.
- Plain parameters cannot be reassigned, integers included: copy with `let` first.
- `try f()` gives a `Result` when `f` has one failure type. With several, write `let x: Option<T> = try f()`.
- `split_once` returns `std.text.Pair { before, after }`, not a tuple. `assert` takes no message.
- `std.sys.Process.run` fails on a nonzero exit; `run_status` returns it. To fake a process in a test,
  write a partial layer: `layer Fake(x: T): std.sys.Process needs { std.sys.Process } { fn op ... .. }`.
- `f(x).field[a..b]`, where `f` returns a view, copies the whole field before slicing it. Bind the view
  first: `let v = f(x)`, then `v.field[a..b]`. This once made a 100 MB file take 10 s to open.
- `@budget(max_heap_allocs: 0)` on a private wrapper makes a test fail on a hidden copy. Strings of a few
  bytes are stored inline and do not count.
- A `linear` value must be consumed on every path. `defer x.close()` does it, and allows `?` while `x` is
  live. Replace a stored one with `std.mem.replace(mut place, new)` and consume the old value.
- A `match` guard must be a pure expression and cannot call `needs` functions or intrinsics.
- An enum is matched by variant (`bloodcode.git.GitError.NotRepository`), never with `Enum { .. }`.
- `Vec`: `a.append_move(move b)` appends another one. A `for` loop only borrows the items.
- `std.sys.Thread.spawn(move arg, { move a => ... })` starts a thread whose closure captures nothing and may
  use only `shareable` services with stateless layers. `Env` is not shareable, so read it before.
- `std.os.args()` leaves out the program's name. `std.sys.Stdio.eprintln` exists, `println` does not.
- Service layers are provided one by one in the body of `main`; helpers ask with `needs`.

## Finding an API

Call it wrongly on purpose and read the diagnostic: it names missing effects, similar methods and
expected types. `x.nope()` on a service lists its methods.

## std.sys.Fs notes

- `Fs.list` is unsorted. `Fs.read_regular_bounded(path, max)` refuses larger files and directories.
- `std.sys.write_text` needs the parent directory: `Fs.make_dir_all` first.
- In `MemFs`, `Fs.stat` describes a symlink itself (`stat(resolve(p)?)` follows it) and mode bits are ignored.

## The `ui` package (0.0.25)

- `draw` gets the state immutably, so compute what it needs in the update step.
- On Linux and Windows the Ctrl key arrives as `Mods.cmd`, on macOS as `Mods.ctrl`. Shortcuts use `cmd`
  everywhere; a terminal has to turn it back into Ctrl.
- In `View.on_input` a plain space is `Key { key: .Space }`, not `Text`. `Move` does not say whether a button is down.
- `View.paint_text` and `paint_rect` draw without creating widgets. Call them before the group's children.
- `Shell.every` runs a timer, `Shell.fd` wakes the window when a descriptor is readable.
- A scroll area cannot be scrolled from code.
- `ui.terminal` pulls in HTTP and TLS. `vt` and `pty` are enough for a terminal.
