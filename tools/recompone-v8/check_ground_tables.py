"""Validate a single-view Rev 1 Arcade trace with RECOMPONE_TRACE_TERRAIN_TABLES=1."""
import argparse
import re
from pathlib import Path


def check(path, minimum):
    text = path.read_text(errors="replace")
    if re.search(r"\[Fatal\]|malformed gameplay OT|heap exhausted|unmapped ", text, re.I):
        raise ValueError(f"{path}: runtime fault")
    if "[TerrainRecovery]" in text:
        raise ValueError(f"{path}: link recovery triggered")
    rows = re.findall(r"\[TerrainTable\] tick=(\d+) head=([\dA-F]+) buckets=(\d+)", text)
    if len(rows) < minimum or "deterministic replay completed at poll " not in text:
        raise ValueError(f"{path}: incomplete replay ({len(rows)} tables)")
    for expected, (tick, head, buckets) in enumerate(rows, 1):
        if int(tick) != expected or int(buckets) != 4096:
            raise ValueError(f"{path}: expected tick {expected}, got tick {tick} with {buckets} buckets")
        if head not in ("6B64C", "6FA4C") or (expected > 1 and head == rows[expected - 2][1]):
            raise ValueError(f"{path}: unexpected ordering table {head} at {tick}")
    print(f"{path.name}: {len(rows)} consecutive complete terrain tables")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path, nargs="+")
    parser.add_argument("--minimum", type=int, default=600)
    args = parser.parse_args()
    for log in args.log:
        check(log, args.minimum)
