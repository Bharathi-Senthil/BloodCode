# BloodCode architecture

    main -> shell -> editor -> buffer
         |        |         -> highlight
         |        -> files    (tree, find in files)
         |        -> git
         -> term              (a shell in a pty)
         -> chat -> agent     (AI chat)

`shell` holds what the window shows. `App.update` takes a message and returns `Act`s, the work that needs the
window, the terminal or the chat; `main` carries those out. `draw` only reads. So everything but `main` and the
drawing itself is tested without a window.

One thread runs the window. Each AI reply gets a thread of its own that ends with it. The terminal never waits:
the window wakes when the shell has written something, and reads at most 256 KB before it draws again.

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

**git**: runs `git status --porcelain=v2 --branch -z` and parses it. Runs as soon as a folder is opened, so it
must be safe on folders nobody has vetted: if the repository's own config names a filter program, it fails with
`UnsafeConfig` instead of letting git run it, and git may not fetch or enter submodules.

    parse_status(raw: str) -> GitStatus { branch, commit, upstream, ahead, behind, entries: Vec<GitEntry { path, orig_path, index, worktree }> }
    git_status(root: str) -> GitStatus

**agent**: chat state, request JSON and streaming-response parser for the Claude Messages API. TLS in Blood is
unaudited, so `curl` does the transport and gets the key on stdin, never in argv. The address is a constant: no
setting or project file can send the key elsewhere.

**chat**: runs a reply on its own thread. `ask`, `poll` and `cancel` return at once; `close` ends curl first.

**term**: a shell in a pty, plus the `vt` package as the screen. What programs print is untrusted: requests
to set the clipboard, open links or store images are dropped.

**editor**: tabs, caret, selection, undo/redo, save, and `Tab.view(first, count)`, the visible lines ready to draw.

## Known limits

- A file is read whole, and saving builds its text once more: a 100 MB file costs about 100 MB, and briefly
  twice that on save. Mapping the file (`std.sys.Fs.mmap_ro_os`) and a streaming save would fix both.
- Files that are not UTF-8 are refused. Changes another program makes to an open file are not noticed, and
  saving overwrites them. The file tree shows new files only after its folder is closed and opened again.
- Text far along an extremely long line is not drawn, though it can be edited.
- Search and git status run on the window's thread, so a very large folder can make it pause.
- Search previews show the first 256 bytes of a line, so a hit further along is not visible in them.
- A repository set up with `git lfs install --local` shows no git status (see `git` above). Colours in the tree
  need the open folder to be the top of its repository. Changes inside submodules are not shown.
- JSX text with apostrophes and Python f-strings are highlighted approximately.
- The terminal has no text selection, and the wheel does nothing in full-screen programs such as `less`.
- If BloodCode is killed (SIGKILL) during a silent AI reply, its curl process lives on for up to 5 minutes.

## Next

1. Measure on a machine with a GPU. That decides whether 50 MB is reachable with the `ui` package or needs a
   window drawn without a graphics driver.
2. Notice changes on disk, then memory-map large files.
3. Language servers, started only when a file of that language is opened.
