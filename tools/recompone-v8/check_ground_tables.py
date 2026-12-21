"""Validate a single-view Rev 1 Arcade trace with RECOMPONE_TRACE_TERRAIN_TABLES=1."""
import argparse
import re
from pathlib import Path


def check(path, minimum, distance=False):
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
    if distance:
        samples = re.findall(r"\[GroundDistance\] cells=(\d+) packets=(\d+) right=(\d+)", text)
        if len(samples) != len(rows):
            raise ValueError(f"{path}: expected one distance sample per table, got {len(samples)}")
        ranges = []
        peak = 0
        for index, sample in enumerate(samples, 1):
            left, packets, right = map(int, sample)
            if not (80 <= left <= 96 and 80 <= right <= 96 and 0 < packets <= 2304):
                raise ValueError(f"{path}: invalid terrain sample {index} {sample}")
            ranges.append((left + right) / 2)
            peak = max(peak, packets)
        if not ranges or max(ranges) < 96:
            raise ValueError(f"{path}: never reached full extended range")
        print(f"{path.name}: mean target {sum(ranges)/len(ranges):.2f} cells, "
              f"{ranges.count(80)} stock frames, peak {peak}/2304 G3 packets")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path, nargs="+")
    parser.add_argument("--minimum", type=int, default=600)
    parser.add_argument("--distance", action="store_true",
                        help="also validate RECOMPONE_TRACE_DISTANCE=1 samples")
    args = parser.parse_args()
    for log in args.log:
        check(log, args.minimum, args.distance)
