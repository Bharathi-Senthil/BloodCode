# BloodCode

A low-memory code editor written in [Blood](https://blood-lang.org), a pre-alpha systems language with no
garbage collector. The aim is a VS Code-style editor without Chromium, with published, reproducible numbers.

![BloodCode editing its own source, with the terminal open](docs/screenshot.png)

**Status: an early version that runs on Linux.** It edits and saves real files, but keep them in git.

| Works | Notes |
|---|---|
| File tree, tabs, editing, undo/redo, save | asks before dropping unsaved changes |
| Highlighting | TypeScript, Python, Rust, Blood |
| Find in files | jumps to the match |
| Terminal | runs your shell; no text selection in it yet |
| Git | branch and changed files; no commit or diff view |
| AI chat | Claude, about the open file or the selection. Tested against a fake server only, never the live API |

Not there yet: language servers, find and replace in a file, settings, extensions, macOS and Windows builds.

## Numbers

Linux container with 4 cores and **no GPU**, warm start, median of 3 runs. VS Code 1.151.1 was measured on
the same machine with the same script.

| | Target | BloodCode | VS Code |
|---|---|---|---|
| Memory, no large folder | under 50 MB | **152 MB (missed)** | 1,176 MB |
| Memory, 10,000-file folder | under 150 MB | **152 MB (missed)** | 1,312 MB |
| Memory, 100 MB log | none | 250 MB | 1,215 MB |
| Start to a drawn window | under 500 ms | 171 ms | 1,306 ms |
| 100 MB log, start to drawn | no freeze | 269 ms | 1,342 ms |
| Installed size | under 20 MB | 12.5 MB | 1,000 MB |

VS Code does far more, so part of the gap is missing features. Without a GPU, the graphics driver draws in
software inside BloodCode's process: about 100 MB of the 152 MB is that driver. A machine with a GPU has not
been measured, so there is no claim yet that the 50 MB target can be met. See [bench/README.md](bench/README.md).

## Build and run (Linux)

On Debian or Ubuntu, with a Vulkan driver (`mesa-vulkan-drivers` has a software one):

    sudo apt install clang-19 lld-19 pkg-config mesa-vulkan-drivers libwayland-dev libxkbcommon-dev \
        libxcb1-dev libxcb-randr0-dev libfreetype-dev libharfbuzz-dev libfontconfig-dev

Install Blood 0.0.25 as described on [its site](https://blood-lang.org). Then unpack
[wgpu-native v29](https://github.com/gfx-rs/wgpu-native/releases) (`linux-x86_64-release`) so that its headers
are in `/usr/local/include/webgpu` and `libwgpu_native.so` is in `/usr/local/lib`, and run `sudo ldconfig`.

    BLOOD_CC=clang-19 blood build -o bloodcode
    ./bloodcode path/to/folder

For the chat, set `ANTHROPIC_API_KEY` first. Each question sends the open file, or only the selection, to the
Claude API; at most 400 KB.

| Keys | |
|---|---|
| Ctrl+S, Ctrl+W, Ctrl+Tab, Ctrl+Q | save, close tab, next tab, quit |
| Ctrl+Z, Ctrl+Y | undo, redo |
| Ctrl+Shift+F, Ctrl+Shift+E | search, file tree |
| Ctrl+` or Ctrl+J | terminal (Ctrl+Shift+V pastes) |
| Ctrl+L | AI chat |

## Develop

    blood check && blood test && blood lint
    python3 -m unittest discover bench

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): modules, limits and what comes next
- [bench/README.md](bench/README.md): how memory and startup are measured
- [.claude/skills/blood/SKILL.md](.claude/skills/blood/SKILL.md): Blood facts verified with the compiler
