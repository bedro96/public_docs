#!/usr/bin/env python3
"""Detect the large blank rounded boxes in a generated panel PNG and print them as fractions of the image.

    python3 measure_boxes.py images/b02_dev_request_flow.png [--min-area 0.012] [--json]

Output: one line per box, reading order (rows top->bottom, left->right within a row):
    #1  x0=0.113 y0=0.092 x1=0.887 y1=0.276   (w=0.774 h=0.184)
`--json` prints a JS-ready array [[x0,y0,x1,y1],...] for the GEO table of a section file.
Method: pixels that differ from the paper colour by more than a threshold are 'ink'; filled box interiors are large
connected blobs whose bounding box is mostly filled. Thin outlines/arrows/pictograms fall below --min-area.
Check the result against the picture (view the PNG) before trusting it: merged or split boxes are possible when a
connector line touches a box (use --erode to separate).
"""
import argparse, json
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

ap = argparse.ArgumentParser()
ap.add_argument("png"); ap.add_argument("--min-area", type=float, default=0.012)
ap.add_argument("--erode", type=int, default=3); ap.add_argument("--json", action="store_true")
a = ap.parse_args()
im = Image.open(a.png).convert("RGB"); W, H = im.size
arr = np.asarray(im).astype(int)
bg = np.median(np.concatenate([arr[:12].reshape(-1, 3), arr[-12:].reshape(-1, 3)]), axis=0)
diff = np.abs(arr - bg).sum(axis=2)
mask = diff > 40
mask = ndi.binary_opening(mask, iterations=2)
core = ndi.binary_erosion(mask, iterations=a.erode)      # detaches connectors/arrows touching a box
lab, n = ndi.label(core)
boxes = []
for i in range(1, n + 1):
    ys, xs = np.where(lab == i)
    area = len(xs) / (W * H)
    if area < a.min_area: continue
    x0, x1, y0, y1 = xs.min() - a.erode, xs.max() + a.erode, ys.min() - a.erode, ys.max() + a.erode
    fill = len(xs) / max((x1 - x0) * (y1 - y0), 1)
    if fill < 0.55: continue
    boxes.append([max(x0, 0) / W, max(y0, 0) / H, min(x1, W) / W, min(y1, H) / H])
# reading order: group rows by y overlap
boxes.sort(key=lambda b: (round(b[1] * 12), b[0]))
if a.json:
    print(json.dumps([[round(v, 3) for v in b] for b in boxes]))
else:
    for k, b in enumerate(boxes, 1):
        print(f"#{k}  x0={b[0]:.3f} y0={b[1]:.3f} x1={b[2]:.3f} y1={b[3]:.3f}   (w={b[2]-b[0]:.3f} h={b[3]-b[1]:.3f})")
    print(f"{len(boxes)} boxes")
