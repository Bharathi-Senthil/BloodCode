# BloodCode architecture

The editor core is plain Blood with no UI dependency: state plus functions, tested without a window.
The native shell (window, text drawing, input) sits on top and only draws what `editor` exposes.

    shell (not built yet) -> editor -> buffer
                                    -> highlight
                                    -> files       (tree, find in files)
                                    -> git
                                    -> agent       (AI chat panel)

## Module contracts

One file each in `src/`. Public names are unique across modules.

**buffer**: text storage. The loaded file is immutable (so it can later be a read-only mmap) and edits
go to an append-only store; a balanced tree of pieces maps between them. Offsets are bytes. Lines are 0-based.

    Buffer.from_text(move text: str) -> Buffer
    Buffer.len / line_count(b: Buffer) -> u64           // "" has 1 line; "a\n" has 2
    Buffer.line(b: Buffer, n: u64) -> str               // without its "\n"
    Buffer.line_start(b: Buffer, n: u64) -> u64
    Buffer.line_at(b: Buffer, offset: u64) -> u64
    Buffer.slice(b: Buffer, start: u64, end: u64) -> str
    Buffer.insert(mut b: Buffer, at: u64, text: str)
    Buffer.delete(mut b: Buffer, start: u64, end: u64)

**highlight**: one line at a time, carrying a small state across lines, so only visible lines are kept.

    enum Lang { Plain, TypeScript, Python, Rust, Blood }
    enum TokenKind { Text, Keyword, Type, String, Number, Comment, Function, Operator }
    struct Span { start: u64, end: u64, kind: TokenKind }     // byte range in the line; gaps are Text
    LexState.start() -> LexState                              // before the first line of a file
    lang_for_path(path: str) -> Lang
    highlight_line(lang: Lang, state: LexState, line: str) -> LineSpans { spans: Vec<Span>, state: LexState }

**files**: a tree that reads a directory only when it is opened, and search that holds one file at a time.

    Tree.open(root: str) -> Tree;  Tree.toggle(mut t, row: u64);  Tree.row_count(t) -> u64
    Tree.rows(t, first: u64, count: u64) -> Vec<TreeRow { name, path, depth, is_dir, is_open }>
    find_in_files(root: str, needle: str, limit: u64) -> SearchResult { hits: Vec<Hit { path, line, col, text }>, truncated, skipped }

**git**: runs `git status --porcelain=v2 --branch -z` and parses it. Not for untrusted folders yet: a
repository's own config can name a clean filter that git runs (`core.fsmonitor` is already switched off).

    parse_status(raw: str) -> GitStatus { branch, commit, upstream, ahead, behind, entries: Vec<GitEntry { path, orig_path, index, worktree }> }
    git_status(root: str) -> GitStatus

**agent**: chat state, request JSON and streaming-response parser for the Claude Messages API. Transport is
injected; TLS in Blood is unaudited, so the live transport runs `curl` and passes the key on stdin, never in argv.

**editor**: tabs, caret, selection, undo/redo, save, and `Tab.view(first, count)`, the visible lines ready to draw.

## Known limits

- Opening a file reads it all into memory, and saving builds the whole text once more. A 100 MB file
  therefore costs about 100 MB, and briefly 200 MB on save. `std.os.mmap_ro` exists for the first; a
  streaming atomic write is needed for the second.
- Files that are not UTF-8 are refused. Changes made to an open file by another program are not noticed.
- Search previews show the first 256 bytes of a line, so a hit further along is not visible in them.
- `Chat.ask` blocks until the reply ends, so the shell must run it in a task. There is no cancel yet.
- The process-spawning code in `git` and `agent` has only been type-checked and run against fakes.

## Next: a native build

1. Install the native toolchain and run `blood test` on `src/`.
2. Run `git_status` and the curl transport for real, and measure a 100 MB open.
3. Settle the UI layer before writing the shell. The first-party `ui` package needs Clang 19, Vulkan and
   wgpu-native, and a review of 0.0.22 reports that standalone Linux apps using it fail to link:
   https://www.bitdoze.com/blood-programming-language/. Measure an empty `ui` window first: if the
   graphics driver alone passes 50 MB, the idle target needs a software-drawn window instead.
4. Before writing a terminal, look at the first-party `vt` and `terminal` packages, and at `syntax`
   before extending `highlight`.
