#!/usr/bin/env python3
"""Inspect pixel grids and compare independently proposed text. Local files only."""
import argparse
import json
from math import log
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps


def load(path):
    with Image.open(path) as src:
        rgba = ImageOps.exif_transpose(src).convert("RGBA")
        bg = Image.new("RGBA", rgba.size, "white")
        return np.asarray(Image.alpha_composite(bg, rgba).convert("L"), dtype=float)


def check_box(box, image):
    x, y, r, b = box
    if not (0 <= x < r <= image.shape[1] and 0 <= y < b <= image.shape[0]):
        raise ValueError(f"invalid image rectangle {box}")
    return x, y, r, b


def runs(image, start, contrast, length):
    diff = np.diff(image, axis=1)
    coords = []
    for col in np.flatnonzero(np.max(np.abs(diff), axis=0) >= contrast):
        for sign in (1, -1):
            ok = sign * diff[:, col] >= contrast
            ends = np.flatnonzero(np.diff(np.r_[False, ok, False])).reshape(-1, 2)
            coords.extend([int(start + col + 1)] * int(np.sum(ends[:, 1] - ends[:, 0] >= length)))
    return np.array(coords, dtype=int)


def periods(edges, limit):
    if not len(edges):
        return []
    out = []
    for p in range(4, limit + 1):
        bins = np.bincount(edges % p, minlength=p)
        ph = int(bins.argmax())
        aligned = edges[edges % p == ph]
        unique = len(np.unique(aligned))
        if unique >= 3:
            support = len(aligned) / len(edges)
            # Compare the edge coincidence rate with chance (Bernoulli KL in nats).
            score = support * log(support * p)
            if support < 1:
                score += (1-support) * log((1-support)/(1-1/p))
            out.append(dict(period=p, phase=ph, runs=len(aligned), positions=unique,
                            share=round(support, 4), score=round(score, 5)))
    return sorted(out, key=lambda o: (o["score"], o["positions"], o["period"]), reverse=True)


def inspect(image, box=None, contrast=16, length=8, limit=80):
    x, y, r, b = check_box(box or [0, 0, image.shape[1], image.shape[0]], image)
    area = image[y:b, x:r]
    result = {}
    axes = []
    for label, arr, start in [("x", area, x), ("y", area.T, y)]:
        e = runs(arr, start, contrast, length)
        res = periods(e, limit)
        axes.append({r["period"]: r for r in res})
        outside = e
        if res:
            p, phase = res[0]["period"], res[0]["phase"]
            outside = e[e % p != phase]
        result[label] = dict(total=len(e), peaks=res[:3], off_grid=len(outside),
                             off_grid_peaks=periods(outside, limit)[:3])
    # Balance independent support on both axes. Retain alternative divisors above.
    common = axes[0].keys() & axes[1].keys()
    if common:
        p = max(common, key=lambda k: (sum(ax[k]["score"] for ax in axes), k))
        result["square"] = dict(grid=[p] + [ax[p]["phase"] for ax in axes],
                                support=[ax[p]["share"] for ax in axes])
    else:
        result["square"] = None
    return result


def observations(image, config):
    """Return fully included blocks and separately marked exposed pixels."""
    p, ox, oy = config["grid"]
    if not (isinstance(p, int) and p >= 2 and 0 <= ox < p and 0 <= oy < p):
        raise ValueError("grid must be [period, x_phase, y_phase] with phases in [0, period)")
    ignore = np.zeros(image.shape, bool)
    exposed = np.zeros_like(ignore)
    for key, mask in [("skip", ignore), ("reveal", exposed)]:
        for rect in config.get(key, []):
            x, y, r, b = check_box(rect, image)
            mask[y:b, x:r] = True
    exposed &= ~ignore
    cells = {}
    for row in config["rows"]:
        l, t, r, b = check_box(row["box"], image)
        for y in range(t + (oy - t) % p, b - p + 1, p):
            for x in range(l + (ox - l) % p, r - p + 1, p):
                region = np.s_[y:y+p, x:x+p]
                valid = ~(ignore[region] | exposed[region])
                if valid.sum() >= p*p/2:
                    cells[x, y] = np.median(image[region][valid])
    fg, bg = config.get("ink", 24), config.get("paper", 255)
    if fg == bg:
        raise ValueError("ink and paper must differ")
    if not cells and not exposed.any():
        raise ValueError("no measurements: expand boxes to include full cells or mark visible strokes")
    xy = np.array(list(cells), dtype=int).reshape(-1, 2)
    values = np.clip((np.array(list(cells.values())) - bg) / (fg - bg), 0, 1)
    ey, ex = np.nonzero(exposed)
    raw = np.clip((image[ey, ex] - bg) / (fg - bg), 0, 1)
    return xy, values, ex, ey, raw


def face(path, index, size):
    return ImageFont.truetype(path, size, index=index)


def render(rows, fonts, texts, ink=24, paper=255):
    if len(rows) != len(texts):
        raise ValueError("each candidate must provide exactly one string per row")
    result = []
    for row, ft, text in zip(rows, fonts, texts):
        if not isinstance(text, str) or not text:
            raise ValueError("candidate lines must be nonempty strings")
        left, top, right, bot = row["box"]
        pad = row["size"] + 4
        im = Image.new("L", (right-left+2*pad, bot-top+2*pad), paper)
        pen = ImageDraw.Draw(im)
        x0 = row["x"]
        positions = row.get("positions")
        if positions is not None and len(positions) != len(text):
            raise ValueError("positions must have one x-coordinate per character")
        for i, ch in enumerate(text):
            if positions is not None:
                x = positions[i]
            elif "step" in row:
                x = x0 + i * row["step"]
            else:
                x = x0 + ft.getlength(text[:i])
            pen.text((x-left+pad, row["baseline"]-top+pad), ch, font=ft, fill=ink, anchor="ls")
        intensity = (np.asarray(im, dtype=float) - paper) * (255. / (ink - paper))
        result.append((intensity, left-pad, top-pad))
    return result


def pixel(layers, x, y):
    val = np.zeros_like(x, dtype=float)
    for layer, left, top in layers:
        u, v = x-left, y-top
        good = (u >= 0) & (v >= 0) & (u < layer.shape[1]) & (v < layer.shape[0])
        val[good] = np.maximum(val[good], layer[v[good], u[good]] / 255.)
    return val


def predict(layers, xy, p, method, dx, dy):
    x, y = xy.T - np.array([[dx], [dy]])
    if method == "mean":
        result = np.zeros(len(x))
        for layer, left, top in layers:
            for i, (u, v) in enumerate(zip(x-left, y-top)):
                block = layer[max(0, v):max(0, v+p), max(0, u):max(0, u+p)]
                result[i] += block.sum() / (255*p*p)
        return np.clip(result, 0, 1)
    if method == "corner":
        method = [0, 0]
    elif method == "center":
        method = [p//2, p//2]
    if not isinstance(method, list) or len(method) != 2 or not all(isinstance(k,int) and 0 <= k < p for k in method):
        raise ValueError("sample must be corner, center, mean, or [dx, dy]")
    return pixel(layers, x+method[0], y+method[1])


def corr(a, b):
    if len(a) < 3 or min(np.std(a), np.std(b)) < 1e-7:
        return None
    return round(float(np.corrcoef(a, b)[0, 1]), 4)


def compare(image, config, font_path, index, choices, shift=1, top=8):
    rows = config["rows"]
    fonts = [face(font_path, index, row["size"]) for row in rows]
    xy, values, ex, ey, raw = observations(image, config)
    p = config["grid"][0]
    # Freeze the split before comparing candidates. Exposed fragments are fit data only.
    hold = np.zeros(len(xy), dtype=bool)
    if len(xy) >= 15:
        hold[np.random.default_rng(42).permutation(len(xy))[:len(xy)//3]] = True
    wt = float(config.get("reveal_weight", 0.5))
    if not 0 <= wt <= 1:
        raise ValueError("reveal_weight must be in [0,1]")
    if not len(values):
        wt = 1.
    elif not len(raw):
        wt = 0.
    ranked = []
    for key, texts in choices.items():
        layers = render(rows, fonts, texts, config.get("ink",24), config.get("paper",255))
        best = None
        for dx in range(-shift, shift+1):
            for dy in range(-shift, shift+1):
                pr = predict(layers, xy, p, config.get("sample","corner"), dx, dy)
                diff = np.abs(pr-values)
                cell_err = float(diff[~hold].mean()) if len(diff) else 0.
                vis_err = float(np.abs(pixel(layers, ex-dx, ey-dy)-raw).mean()) if len(raw) else 0.
                err = (1-wt)*cell_err + wt*vis_err
                order = (err, dx*dx+dy*dy)
                if best is None or order < best[0]:
                    best = (order, dx, dy, pr, cell_err, vis_err)
        order, dx, dy, pr, cell_err, vis_err = best
        ranked.append(dict(label=key, fit_mae=round(order[0], 6), offset=[dx,dy],
                           cells_mae=round(cell_err,6) if len(values) else None,
                           visible_mae=round(vis_err,6) if len(raw) else None,
                           check_mae=round(float(np.abs(pr[hold]-values[hold]).mean()),6) if hold.any() else None,
                           check_corr=corr(values[hold],pr[hold]), full_corr=corr(values,pr)))
    if not ranked:
        raise ValueError("empty candidate set")
    ranked.sort(key=lambda r:r["fit_mae"])
    return dict(blocks=len(xy), check_blocks=int(hold.sum()), visible_pixels=len(raw),
                candidates=len(ranked), tied_best=sum(r["fit_mae"]==ranked[0]["fit_mae"] for r in ranked),
                ranked=ranked[:top])


def gb2312():
    return "".join(bytes((i, j)).decode("gb2312", "ignore")
                   for i in range(176, 248) for j in range(161, 255))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="task", required=True)
    grid = sub.add_parser("grid")
    grid.add_argument("image")
    grid.add_argument("--box", nargs=4, type=int)
    grid.add_argument("--contrast", type=int, default=16)
    grid.add_argument("--length", type=int, default=8)
    grid.add_argument("--limit", type=int, default=80)
    for task in ("rank", "verify"):
        cli = sub.add_parser(task)
        cli.add_argument("image")
        cli.add_argument("layout", type=Path)
        cli.add_argument("--font", required=True)
        cli.add_argument("--face", type=int, default=0)
        cli.add_argument("--shift", type=int, default=1, choices=range(0,6))
        cli.add_argument("--top", type=int, default=8)
        if task == "rank":
            cli.add_argument("--chars", help="default: 6763 GB2312 Han characters")
    args = parser.parse_args()
    try:
        img = load(args.image)
        if args.task == "grid":
            result = inspect(img, args.box, args.contrast, args.length, args.limit)
        else:
            cfg = json.loads(args.layout.read_text(encoding="utf-8"))
            if args.task == "rank":
                if len(cfg["rows"]) != 1:
                    raise ValueError("rank requires exactly one row for a single glyph")
                choices = {c:[c] for c in (args.chars or gb2312())}
            else:
                choices = cfg["candidates"]
            result = compare(img, cfg, args.font, args.face, choices, args.shift, args.top)
    except (KeyError, ValueError, TypeError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
