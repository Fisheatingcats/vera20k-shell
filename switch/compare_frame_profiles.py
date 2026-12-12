#!/usr/bin/env python3
"""Compare the frame windows in one or more profile build logs."""

import argparse
from pathlib import Path
import re
from statistics import median

WINDOW = re.compile(
    r"Frame window presents=(\d+) wall_ms=([\d.]+) top_free=(\d+) malloc_fallbacks=(\d+)"
)


def summarize(path):
    windows = WINDOW.findall(path.read_text())
    if not windows:
        raise SystemExit(f"No complete frame windows in {path}")
    rates = [int(frames) * 1000 / float(ms) for frames, ms, _, _ in windows if float(ms) > 0]
    if not rates:
        raise SystemExit(f"No timed samples in {path}")
    minimum = min(int(row[2]) for row in windows) / (1024 * 1024)
    fallbacks = max(int(row[3]) for row in windows)
    print(f"{path.name}  {len(rates)} windows  median {median(rates):.2f} FPS  "
          f"min free heap {minimum:.1f} MiB  {fallbacks} allocation fallbacks")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("logs", type=Path, nargs="+")
    for log in parser.parse_args().logs:
        summarize(log)
