#!/usr/bin/env python3
"""Generate deterministic benchmark fixtures (same seed => same bytes).

  repo/     a 10,000-file source tree (TS / Python / Rust / Blood, nested)
  big.log   a 100 MB log file
"""
import argparse
import pathlib
import random

NEEDLE = "BLOODCODE_NEEDLE"  # planted in exactly NEEDLE_FILES repo files, for find-in-files
NEEDLE_FILES = 25

TEMPLATES = {
    "ts": "export function fn_{i}(a: number, b: string): string {{\n  // step {i}\n  return `${{a}}:${{b}}:{w}`;\n}}\n\n",
    "py": "def fn_{i}(a, b):\n    \"\"\"step {i}\"\"\"\n    return f\"{{a}}:{{b}}:{w}\"\n\n\n",
    "rs": "pub fn fn_{i}(a: u64, b: &str) -> String {{\n    // step {i}\n    format!(\"{{a}}:{{b}}:{w}\")\n}}\n\n",
    "blood": "fn fn_{i}(a: u64) -> u64 {{\n    // {w}\n    a + {i}\n}}\n\n",
}
WORDS = "parse token buffer rope render glyph layout fetch commit branch index queue".split()
LEVELS = ["DEBUG", "INFO", "INFO", "INFO", "WARN", "ERROR"]


def make_repo(root: pathlib.Path, files: int, seed: int = 1) -> None:
    rng = random.Random(seed)
    exts = list(TEMPLATES)
    needles = set(rng.sample(range(files), min(NEEDLE_FILES, files)))
    for n in range(files):
        ext = exts[n % len(exts)]
        d = root / f"pkg_{n // 500:02d}" / f"mod_{n // 25 % 20:02d}"
        if n % 25 == 0:
            d.mkdir(parents=True, exist_ok=True)
        body = "".join(
            TEMPLATES[ext].format(i=i, w=rng.choice(WORDS)) for i in range(rng.randint(5, 60))
        )
        if n in needles:
            body += f"// {NEEDLE}\n"
        (d / f"file_{n:05d}.{ext}").write_text(body)


def make_log(path: pathlib.Path, size: int, seed: int = 2) -> None:
    rng = random.Random(seed)
    # A block of varied lines, repeated under a running line number so lines stay unique.
    tails = [
        f" {rng.choice(LEVELS):5} worker-{rng.randint(0, 31):02d} {' '.join(rng.choices(WORDS, k=rng.randint(3, 14)))}\n"
        for _ in range(4096)
    ]
    written = n = 0
    with path.open("w") as f:
        while written < size:
            chunk = "".join(f"{n + i:010d}{t}" for i, t in enumerate(tails))
            chunk = chunk[: size - written]
            f.write(chunk)
            written += len(chunk)
            n += len(tails)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("out", type=pathlib.Path)
    ap.add_argument("--files", type=int, default=10_000)
    ap.add_argument("--log-mb", type=int, default=100)
    a = ap.parse_args()
    if a.out.exists() and any(a.out.iterdir()):
        ap.error(f"{a.out} is not empty")
    make_repo(a.out / "repo", a.files)
    make_log(a.out / "big.log", a.log_mb * 1_000_000)
    print(f"{a.files} files and a {a.log_mb} MB log in {a.out}")


if __name__ == "__main__":
    main()
