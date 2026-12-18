"""Check Quest briefing and widescreen Ski Resort regression logs."""
import argparse
from pathlib import Path
import re


def check(path, quest):
    text = path.read_text(errors="replace")
    if re.search(r"\[Fatal\]|unmapped |malformed gameplay OT|heap exhausted", text, re.I):
        raise ValueError(f"{path}: runtime fault")
    if quest:
        markers = ["stage 'quest_route' at", "stage 'quest_continue' at",
                   "pulse at stage 'quest_continue' poll 90 ", "stage 'gameplay' at",
                   "stage 'pause_quit' at", "stage 'press_start' at"]
    else:
        markers = ["loaded relocated overlay: SKIRESRT ", "stage 'gameplay' at",
                   "[V8WideObjectFrustum] native=320 wide=427"]
    markers.append("deterministic replay completed at poll ")
    start = 0
    for marker in markers:
        index = text.find(marker, start)
        if index < 0:
            raise ValueError(f"{path}: missing or out of order {marker}")
        start = index + len(marker)
    mode = 0 if quest else 1
    samples = re.findall(rf"\[Soak\] gameplay tick=(\d+) .*?match_mode={mode} .*?pos=(\S+)", text)
    if len({pos for _, pos in samples}) < 2 or max(int(t) for t, _ in samples) < (840 if quest else 3900):
        raise ValueError(f"{path}: insufficient gameplay evidence")
    print(f"{path.parent.name}: last gameplay sample {samples[-1][0]}")
    return any(1152 < int(n) <= 2304 for n in re.findall(
        r"\[Rev1Terrain\] using both banks, (\d+)/2304 G3 packets", text))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quest", type=Path, nargs="+", required=True)
    parser.add_argument("--ski", type=Path, nargs="+", required=True)
    args = parser.parse_args()
    for path in args.quest:
        check(path, True)
    coverage = [check(path, False) for path in args.ski]
    if not any(coverage):
        parser.error("No Ski replay exceeded the original bank. Repeat the driving test.")
