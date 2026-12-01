"""
Put our home page and the official one side by side, to see what still differs.

Step 4 of Runbook 12: our home page is rebuilt to look like vnit.ac.in's, and
the only honest way to judge "looks like" is to look at both together. This
takes our page from the running chatbot server (default port 8010, /site/) at
the same three sizes as the reference screenshots in checks/reference/ and
writes one image per pair to checks/compare/: official on the left, ours on the
right, each labelled.

    python tools/compare_home.py [round name] [--port 8010]
"""
import argparse
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent.parent
REFERENCE = HERE / "checks" / "reference"
COMPARE = HERE / "checks" / "compare"
SIZES = [("desktop-top", 1366, 900, False, "official-1366x900.png"),
         ("desktop-full", 1366, 900, True, "official-full-1366.png"),
         ("phone", 390, 844, False, "official-390x844.png")]


def ours(url, name, width, height, full):
    out = COMPARE / f"_ours-{name}.png"
    args = [sys.executable, str(HERE / "tools" / "shot.py"), url, str(out), str(width), str(height), "--wait-ms", "2500"]
    if full:
        args.append("--full")
    subprocess.run(args, check=True)
    return out


def side_by_side(left, right, out):
    a, b = Image.open(left).convert("RGB"), Image.open(right).convert("RGB")
    label = 34
    sheet = Image.new("RGB", (a.width + b.width + 20, max(a.height, b.height) + label), "white")
    sheet.paste(a, (0, label))
    sheet.paste(b, (a.width + 20, label))
    draw = ImageDraw.Draw(sheet)
    draw.text((8, 8), "OFFICIAL vnit.ac.in", fill="black")
    draw.text((a.width + 28, 8), "OURS (demo)", fill="black")
    sheet.save(out)
    print(f"saved {out.relative_to(HERE)}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("round", nargs="?", default="final")
    ap.add_argument("--port", type=int, default=8010)
    a = ap.parse_args()
    COMPARE.mkdir(parents=True, exist_ok=True)
    url = f"http://127.0.0.1:{a.port}/site/"
    for name, width, height, full, reference in SIZES:
        mine = ours(url, name, width, height, full)
        side_by_side(REFERENCE / reference, mine, COMPARE / f"{a.round}-{name}.png")


if __name__ == "__main__":
    main()
