#!/usr/bin/env python3
"""Measure startup time, memory and install size of a GUI editor on Linux.

The app runs in a private Xvfb display. Every run reports:
  window_ms   first time >= 5% of the screen changed (a window is up, maybe blank)
  content_ms  first time the screen shows >= 16 distinct colours (UI is drawn)
  pss_mb      memory of the WHOLE process tree after settling, shared pages split
              fairly (PSS). This is the number the targets use.
  rss_mb      sum of RSS; double-counts shared pages, kept only for comparison.

Apps are described in apps.json; see bench/README.md.
"""
import argparse
import ctypes
import json
import mmap
import os
import pathlib
import platform
import shutil
import signal
import statistics
import subprocess
import sys
import tempfile
import time

W, H = 1280, 800
SCENARIOS = ("idle", "repo", "biglog")
TARGETS = {  # metric -> (scenario, limit)
    "pss_mb idle": ("idle", "pss_mb", 50),
    "pss_mb repo": ("repo", "pss_mb", 150),
    "content_ms idle": ("idle", "content_ms", 500),
}
SIZE_TARGET_MB = 20


# ---- process tree -----------------------------------------------------------

def become_subreaper() -> None:
    """Orphaned descendants re-parent to us, so daemonising apps are still counted."""
    PR_SET_CHILD_SUBREAPER = 36
    if ctypes.CDLL(None, use_errno=True).prctl(PR_SET_CHILD_SUBREAPER, 1, 0, 0, 0) != 0:
        raise OSError(ctypes.get_errno(), "prctl(PR_SET_CHILD_SUBREAPER)")


def descendants(root: int, exclude: set[int] = frozenset()) -> set[int]:
    children: dict[int, list[int]] = {}
    for p in os.listdir("/proc"):
        if not p.isdigit():
            continue
        try:
            stat = pathlib.Path(f"/proc/{p}/stat").read_text()
        except OSError:
            continue
        ppid = int(stat.rsplit(")", 1)[1].split()[1])
        children.setdefault(ppid, []).append(int(p))
    out, todo = set(), [root]
    while todo:
        for c in children.get(todo.pop(), []):
            if c not in exclude and c not in out:
                out.add(c)
                todo.append(c)
    return out


def memory_mb(pids: set[int]) -> dict[str, float]:
    pss = rss = 0
    for p in pids:
        try:
            for line in pathlib.Path(f"/proc/{p}/smaps_rollup").read_text().splitlines():
                if line.startswith("Pss:"):
                    pss += int(line.split()[1])
                elif line.startswith("Rss:"):
                    rss += int(line.split()[1])
        except OSError:
            continue  # exited, or a zombie with no address space
    return {"pss_mb": pss / 1024, "rss_mb": rss / 1024}


def kill_tree(exclude: set[int]) -> None:
    """Stop every process this harness started, except `exclude`."""
    for sig, wait in ((signal.SIGTERM, 2.0), (signal.SIGKILL, 2.0)):
        for p in descendants(os.getpid(), exclude):
            try:
                os.kill(p, sig)
            except ProcessLookupError:
                pass
        end = time.monotonic() + wait
        while time.monotonic() < end:
            for p in descendants(os.getpid(), exclude):
                try:
                    os.waitpid(p, os.WNOHANG)
                except ChildProcessError:
                    pass  # not our direct child (yet)
            if not descendants(os.getpid(), exclude):
                return
            time.sleep(0.02)
    raise RuntimeError("processes survived SIGKILL")


# ---- display ----------------------------------------------------------------

class Display:
    """Xvfb whose framebuffer is a file we map, so polling costs the app nothing."""

    def __enter__(self):
        self.dir = tempfile.TemporaryDirectory(prefix="bench-fb-")
        r, w = os.pipe()
        self.proc = subprocess.Popen(
            ["Xvfb", "-displayfd", str(w), "-screen", "0", f"{W}x{H}x24",
             "-fbdir", self.dir.name, "-nolisten", "tcp"],
            pass_fds=(w,), stderr=subprocess.DEVNULL)
        os.close(w)
        with os.fdopen(r) as f:
            num = f.readline().strip()
        if not num:
            raise RuntimeError("Xvfb did not start")
        self.name = f":{num}"
        with open(pathlib.Path(self.dir.name) / "Xvfb_screen0", "rb") as f:
            self.map = mmap.mmap(f.fileno(), 0, prot=mmap.PROT_READ)
        return self

    def __exit__(self, *_):
        self.map.close()
        self.proc.terminate()
        self.proc.wait()
        self.dir.cleanup()

    def sample(self) -> list[int]:
        """About 16,000 evenly spread pixels (24-bit colour)."""
        size = W * H * 4
        px = memoryview(self.map[len(self.map) - size:]).cast("I")
        return [v & 0xFFFFFF for v in px[::61]]


# ---- one run ----------------------------------------------------------------

def run_once(cmd: list[str], env: dict, timeout: float, settle: float, drop: bool) -> dict:
    if drop:
        os.sync()
        pathlib.Path("/proc/sys/vm/drop_caches").write_text("3")
    with Display() as d:
        keep = {d.proc.pid}
        before = d.sample()
        r: dict = {"window_ms": None, "content_ms": None}
        start = time.monotonic()
        app = subprocess.Popen(cmd, env={**os.environ, **env, "DISPLAY": d.name},
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL)
        try:
            while time.monotonic() - start < timeout and r["content_ms"] is None:
                now = d.sample()
                ms = (time.monotonic() - start) * 1000
                if r["window_ms"] is None:
                    if sum(a != b for a, b in zip(before, now)) >= len(now) * 0.05:
                        r["window_ms"] = ms
                if r["window_ms"] is not None and len(set(now)) >= 16:
                    r["content_ms"] = ms
                if app.poll() is not None and not descendants(os.getpid(), keep):
                    raise RuntimeError(f"app exited with {app.returncode} before drawing")
                time.sleep(0.005)
            if r["content_ms"] is None:
                raise RuntimeError(f"nothing drawn within {timeout:.0f}s")
            time.sleep(settle)
            pids = descendants(os.getpid(), keep)
            if not pids:
                raise RuntimeError("app exited while settling")
            r.update(memory_mb(pids), processes=len(pids))
        finally:
            kill_tree(keep)
            app.poll()  # already reaped; lets Popen notice
    return r


def disk_mb(paths: list[str]) -> float:
    total = 0
    for p in map(pathlib.Path, paths):
        if not p.exists():
            raise FileNotFoundError(p)
        files = [p] if p.is_file() else [f for f in p.rglob("*") if f.is_file() and not f.is_symlink()]
        total += sum(f.stat().st_size for f in files)
    return total / 1e6


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("app", help="name in the apps file")
    ap.add_argument("fixtures", type=pathlib.Path, help="directory made by fixtures.py")
    ap.add_argument("--apps", type=pathlib.Path, default=pathlib.Path(__file__).with_name("apps.json"))
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--settle", type=float, default=5, help="seconds between first content and the memory reading")
    ap.add_argument("--timeout", type=float, default=30)
    ap.add_argument("--scenario", choices=SCENARIOS, action="append")
    ap.add_argument("--drop-caches", action="store_true", help="true cold start; needs root and slows the whole machine briefly")
    ap.add_argument("--out", type=pathlib.Path)
    a = ap.parse_args()
    if not shutil.which("Xvfb"):
        ap.error("Xvfb is not installed")
    become_subreaper()

    app = json.loads(a.apps.read_text())[a.app]
    fx = a.fixtures.resolve()
    result = {"app": a.app, "kernel": platform.release(), "cold": a.drop_caches,
              "settle_s": a.settle, "scenarios": {}}
    with tempfile.TemporaryDirectory(prefix="bench-profile-") as profile:
        def expand(s: str) -> str:
            return os.path.expandvars(s).replace("{profile}", profile)

        result["install_mb"] = disk_mb([expand(p) for p in app["install"]])
        base = [expand(c) for c in app["cmd"]]
        env = {k: expand(v) for k, v in app.get("env", {}).items()}
        paths = {"idle": [], "repo": [str(fx / "repo")], "biglog": [str(fx / "big.log")]}
        # One discarded run, so first-launch profile creation is not measured.
        run_once(base, env, a.timeout, 1, False)
        for sc in a.scenario or SCENARIOS:
            runs = [run_once(base + paths[sc], env, a.timeout, a.settle, a.drop_caches) for _ in range(a.runs)]
            med = {k: round(statistics.median(r[k] for r in runs), 1) for k in runs[0]}
            result["scenarios"][sc] = {"median": med, "runs": runs}
            print(f"{sc:7} " + "  ".join(f"{k}={v}" for k, v in med.items()), flush=True)

    print(f"install {result['install_mb']:.1f} MB")
    checks = {"install_mb": (result["install_mb"], SIZE_TARGET_MB)}
    for name, (sc, metric, limit) in TARGETS.items():
        if sc in result["scenarios"]:
            checks[name] = (result["scenarios"][sc]["median"][metric], limit)
    result["targets"] = {k: {"value": v, "limit": lim, "met": v < lim} for k, (v, lim) in checks.items()}
    for k, t in result["targets"].items():
        print(f"{'PASS' if t['met'] else 'MISS'}  {k}: {t['value']:.1f} (target < {t['limit']})")
    if a.out:
        a.out.write_text(json.dumps(result, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
