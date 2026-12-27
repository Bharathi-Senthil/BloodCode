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

Installed size: 1,000 MB. With `--disable-gpu`, no folder: 1,077 MB. BloodCode has no numbers yet: there is
no native build to measure.

## Before publishing a comparison

- Run on a real desktop with a GPU. In a container both apps draw in software, which adds memory and time.
- Compare like with like: VS Code runs an extension host, a file watcher and a TypeScript server.
  BloodCode has none of these yet, so part of any gap is missing features, not the language.
- State the versions, the machine, cold or warm start, and the number of runs.
