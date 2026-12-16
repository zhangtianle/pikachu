"""Generate synthetic measurements without reading any user image or using a network."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont


def build(folder, font, face=0):
    folder.mkdir(parents=True, exist_ok=True)
    im = Image.new("L", (456, 144), 255)
    pen = ImageDraw.Draw(im)
    ft = ImageFont.truetype(str(font), 46, index=face)
    lines = ["周六下午去图书馆", "记得带上借阅证"]
    rows = []
    for i, text in enumerate(lines):
        y = i * 72
        rows.append(dict(box=[12, y, 444, y + 72], x=21, baseline=y + 54, size=46, step=52))
        for j, c in enumerate(text):
            pen.text((21 + j*52, y + 54), c, font=ft, anchor="ls", fill=24)
    a = np.asarray(im)
    blocks = a[::12, ::12].repeat(12, 0).repeat(12, 1)
    blocks[40:60, 18:67] = a[40:60, 18:67]
    Image.fromarray(blocks).save(folder / "sample.png")
    layout = dict(grid=[12, 0, 0], sample="corner", reveal=[[18, 40, 67, 60]], rows=rows,
                  candidates={"周日": ["周日下午去图书馆", lines[1]], "周六": lines,
                              "地点不同": ["周六下午去体育馆", lines[1]]})
    glyph = {**layout, "rows": [{**rows[0], "box": [12, 0, 72, 72]}]}
    del glyph["candidates"]
    for key, data in (("layout", layout), ("glyph", glyph)):
        (folder / (key + ".json")).write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    cli.add_argument("--font", required=True)
    cli.add_argument("--face", default=0, type=int)
    args = cli.parse_args()
    if args.folder.exists() and any(args.folder.iterdir()):
        cli.error("choose an empty or new folder")
    build(args.folder, args.font, args.face)
