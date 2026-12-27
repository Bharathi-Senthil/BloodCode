# BloodCode

A low-memory code editor written in [Blood](https://blood-lang.org), a pre-alpha systems language with no
garbage collector. The aim is a VS Code-style editor without Chromium, with published, reproducible numbers.

**Status: the editor core works in tests. There is no window and no binary yet.**

| Part | State |
|---|---|
| Text buffer, highlighting (TypeScript, Python, Rust, Blood), file tree, find in files | written, tested |
| Tabs, caret, selection, undo/redo, save | written, tested |
| Git status | written; tested on recorded git output, never run against a live `git` from Blood |
| AI chat panel (Claude Messages API) | written; tested with a fake transport, never run against the live API |
| Native window, integrated terminal, language servers | not started |

Everything is checked with an unofficial WebAssembly build of the Blood compiler, which cannot produce
native binaries. So BloodCode has no memory, speed or size figures yet, only targets:

| | Target |
|---|---|
| Memory, idle | under 50 MB |
| Memory, 10,000-file folder open | under 150 MB |
| Cold start to a drawn window | under 0.5 s |
| Binary | under 20 MB |
| 100 MB log file | opens without freezing |

## Develop

    npm ci --ignore-scripts --prefix tools
    node tools/blood.mjs            # check and test every module, about 2 minutes
    npm test --prefix tools         # test the runner
    python3 -m unittest discover bench

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): modules, contracts, limits and what comes next
- [bench/README.md](bench/README.md): how memory and startup are measured
- [.claude/skills/blood/SKILL.md](.claude/skills/blood/SKILL.md): Blood facts verified with the compiler
