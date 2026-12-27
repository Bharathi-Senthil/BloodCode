# Benchmarks

Linux only. Needs Python 3.10+ and `Xvfb`; the tests also need `cc` and `libx11-dev`.

    python3 bench/fixtures.py fixtures                 # 10,000-file repo and 100 MB log, about 140 MB
    VSCODE_DIR=/path/to/VSCode-linux-x64 python3 bench/measure.py vscode fixtures --out vscode.json
    BLOODCODE_BIN=/path/to/bloodcode python3 bench/measure.py bloodcode fixtures
    python3 -m unittest discover bench                 # checks the harness against a known program

A run takes about 80 seconds. `--drop-caches` (root) gives true cold starts; without it, starts are warm.

## What is measured

- **Memory** is PSS summed over the whole process tree, read 5 s after the UI appears. PSS splits
  shared pages between the processes that share them. Summing RSS, as many comparisons do, counts them
  repeatedly and flatters whichever app has fewer processes.
- **Startup** is the time until the screen shows real content, not just until a window exists.
- **Install size** is the size of all installed files.

## Baseline: VS Code 1.151.1, 27 December 2026

Fresh profile, no added extensions, 4-core cloud container without a GPU, warm start, median of 3 runs
(`baseline-vscode.json`).

| | Memory (PSS) | Until the UI is drawn |
|---|---|---|
| No folder | 1,176 MB | 1.3 s |
| 10,000-file folder | 1,312 MB | 1.6 s |
| 100 MB log | 1,215 MB | 1.3 s |

Installed size: 1,000 MB. With `--disable-gpu`, no folder: 1,077 MB.

## BloodCode, 27 December 2026

Same machine and settings (`bloodcode-linux-nogpu.json`).

| | Memory (PSS) | Until the UI is drawn |
|---|---|---|
| No large folder | 152 MB | 0.17 s |
| 10,000-file folder | 152 MB | 0.17 s |
| 100 MB log | 250 MB | 0.27 s |

Installed size: 12.5 MB (3.2 MB for the program and 9.3 MB for wgpu-native; Blood, Clang and the system
libraries are not counted).

Where the 152 MB is, from one run's `/proc/PID/smaps`: LLVM, which the software driver compiles shaders with,
59 MB; heap 27 MB (the driver's share is unknown); the driver's image memory 23 MB; Vulkan drivers 16 MB or more;
wgpu-native 6 MB; the program 3 MB. Loading only the software driver
(`VK_ICD_FILENAMES=/usr/share/vulkan/icd.d/lvp_icd.json`) saves about 15 MB.

## Before publishing a comparison

- Run on a real desktop with a GPU. In a container both apps draw in software, which adds memory and time.
- Compare like with like: VS Code runs an extension host, a file watcher and a TypeScript server.
  BloodCode has none of these yet, so part of any gap is missing features, not the language.
- State the versions, the machine, cold or warm start, and the number of runs.
