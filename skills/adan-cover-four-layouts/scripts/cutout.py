#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Person cutout via rembg, with mask caching and a face-box estimate.

Prefer the birefnet-portrait session when rembg can load it; otherwise fall
back to rembg's default session. The mask is cached next to the source image
or in a work directory so later renders reuse it.

The 32px uniform white person outline (no drop shadow) is applied later by
render_cover.py, not by this script.

This module is imported by render_cover.py and can also be called as a CLI:

    python scripts/cutout.py --image PHOTO.png
    python scripts/cutout.py --image PHOTO.png --output work/mask.png --model birefnet-portrait
"""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path
from typing import Optional

from PIL import Image, ImageFilter

PREFERRED_MODELS = ("birefnet-portrait", "u2net")

# ---------------------------------------------------------------------------
# Sessions
# ---------------------------------------------------------------------------

def _try_session(name: str):
    from rembg import new_session

    return new_session(name)


def open_session(model: Optional[str] = None):
    """Return (session, model_name). Never calls a paid API.

    If `model` is given, only that name is tried. Otherwise try
    birefnet-portrait, then u2net, then rembg's default session.
    """
    try:
        from rembg import new_session
    except ImportError as exc:
        raise RuntimeError(
            "rembg is not installed. Install rembg, or pass an existing --mask "
            "to render_cover.py / cutout.py."
        ) from exc

    names: list[Optional[str]]
    if model:
        names = [model]
    else:
        names = list(PREFERRED_MODELS) + [None]

    last_err: Optional[BaseException] = None
    for name in names:
        try:
            session = new_session(name) if name else new_session()
            resolved = name or getattr(session, "name", lambda: "default")
            if callable(resolved):
                try:
                    resolved = resolved()
                except TypeError:
                    resolved = "default"
            return session, str(resolved)
        except Exception as err:  # model file missing, onnx runtime, etc.
            last_err = err
            continue
    raise RuntimeError(
        f"Could not create a rembg session (tried {names!r}): {last_err}"
    )


# ---------------------------------------------------------------------------
# Cache
# ---------------------------------------------------------------------------

def default_mask_path(image_path: Path, model_name: str, work_dir: Optional[Path] = None) -> Path:
    stem = image_path.stem
    safe_model = "".join(ch if ch.isalnum() or ch in "-_" else "-" for ch in model_name)
    name = f"{stem}_mask_{safe_model}.png"
    folder = work_dir if work_dir is not None else image_path.parent
    folder.mkdir(parents=True, exist_ok=True)
    return folder / name


def _file_fingerprint(path: Path) -> str:
    st = path.stat()
    raw = f"{path.resolve()}|{st.st_size}|{int(st.st_mtime)}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]


# ---------------------------------------------------------------------------
# Cutout
# ---------------------------------------------------------------------------

def mask_from_alpha(image: Image.Image, threshold: int = 12) -> Optional[Image.Image]:
    """If the source already has a useful alpha channel, turn it into a mask."""
    if image.mode not in ("RGBA", "LA") and "A" not in image.mode:
        return None
    alpha = image.getchannel("A")
    extrema = alpha.getextrema()
    if extrema is None:
        return None
    lo, hi = extrema
    # A fully opaque image is not a pre-cut subject.
    if lo >= 250:
        return None
    if hi < threshold:
        return None
    return alpha


def compute_mask(
    image: Image.Image,
    session=None,
    model: Optional[str] = None,
) -> tuple[Image.Image, str]:
    """Return (L-mode mask, model_name). `image` should be RGB or RGBA."""
    existing = mask_from_alpha(image)
    if existing is not None and session is None and model is None:
        return existing.convert("L"), "source-alpha"

    session, model_name = (session, model) if session is not None and model else open_session(model)
    from rembg import remove

    rgb = image.convert("RGB")
    mask = remove(rgb, session=session, only_mask=True)
    if mask.mode != "L":
        mask = mask.convert("L")
    if mask.size != rgb.size:
        mask = mask.resize(rgb.size, Image.Resampling.LANCZOS)
    return mask, model_name


def cutout(
    image_path: Path,
    output: Optional[Path] = None,
    model: Optional[str] = None,
    work_dir: Optional[Path] = None,
    force: bool = False,
) -> tuple[Path, str]:
    """Compute or reuse a subject mask. Returns (mask_path, model_name)."""
    image_path = Path(image_path)
    if not image_path.is_file():
        raise FileNotFoundError(image_path)

    image = Image.open(image_path)
    # If the caller already has a mask path that exists and is not forced, use it.
    # Model name is only needed to pick a cache filename when output is omitted.
    if output is not None and Path(output).is_file() and not force:
        return Path(output), model or "cached"

    # Peek at a preferred model name for the cache filename without loading
    # the session if a cache hit is likely.
    preview_name = model or PREFERRED_MODELS[0]
    cache_path = Path(output) if output is not None else default_mask_path(
        image_path, preview_name, work_dir
    )
    if cache_path.is_file() and not force:
        # When the user didn't specify a model, accept a cache written by any
        # preferred model sitting next to the image.
        return cache_path, preview_name

    # Also accept a previously written cache under the fallback model names.
    if output is None and not force:
        for name in PREFERRED_MODELS + ("default", "source-alpha"):
            candidate = default_mask_path(image_path, name, work_dir)
            if candidate.is_file():
                return candidate, name

    session = None
    model_name: str
    pre_alpha = mask_from_alpha(image)
    if pre_alpha is not None and model is None:
        mask, model_name = pre_alpha.convert("L"), "source-alpha"
    else:
        mask, model_name = compute_mask(image, session=session, model=model)

    if output is None:
        cache_path = default_mask_path(image_path, model_name, work_dir)
    else:
        cache_path = Path(output)
        cache_path.parent.mkdir(parents=True, exist_ok=True)
    mask.save(cache_path)
    return cache_path, model_name


def load_person_rgba(image_path: Path, mask_path: Path) -> Image.Image:
    """RGB photo × L mask → RGBA subject (original colors, no retouch)."""
    photo = Image.open(image_path).convert("RGB")
    mask = Image.open(mask_path).convert("L")
    if mask.size != photo.size:
        mask = mask.resize(photo.size, Image.Resampling.LANCZOS)
    rgba = photo.convert("RGBA")
    rgba.putalpha(mask)
    return rgba


# ---------------------------------------------------------------------------
# Face box (hairline / top of hair → chin) from a mask
# ---------------------------------------------------------------------------

def estimate_face_box(
    mask: Image.Image,
    min_alpha: int = 128,
) -> Optional[tuple[int, int, int, int]]:
    """Return (x0, y0, x1, y1) for the head / face zone, or None.

    y0 is the top of the hair (safe stand-in for the hairline when we cannot
    see the forehead). y1 is an estimate of the chin, just above the
    shoulders when a shoulder flare is visible. Horizontal bounds follow the
    head, not the wider torso.
    """
    try:
        import numpy as np
    except ImportError:
        return _estimate_face_box_pil(mask, min_alpha)

    arr = np.array(mask.convert("L"))
    ys, xs = np.where(arr >= min_alpha)
    if xs.size == 0:
        return None
    x0, x1 = int(xs.min()), int(xs.max()) + 1
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    height = y1 - y0
    if height < 8:
        return (x0, y0, x1, y1)

    # Horizontal head range comes from the *top* of the subject (hair /
    # forehead). A raised hand at chin height must not widen the face box.
    top_end = y0 + max(8, int(height * 0.20))
    top_cols = np.where(arr[y0:top_end] >= min_alpha)[1]
    if top_cols.size:
        hx0_t, hx1_t = int(top_cols.min()), int(top_cols.max()) + 1
    else:
        hx0_t, hx1_t = x0, x1
    head_w = max(8.0, float(hx1_t - hx0_t))
    # Band around the head: ignore disconnected blobs (raised hands) outside it.
    slack = int(max(8, 0.20 * head_w))
    band0 = max(0, hx0_t - slack)
    band1 = min(arr.shape[1], hx1_t + slack)

    row_w = (arr[y0:y1, band0:band1] >= min_alpha).sum(axis=1).astype(float)

    shoulder = None
    lo, hi = int(height * 0.16), int(height * 0.58)
    window = max(4, int(height * 0.035))
    for i in range(lo, min(hi, len(row_w) - 1)):
        if row_w[i] >= 1.65 * head_w:
            nxt = row_w[i : i + window]
            if nxt.size and float(nxt.mean()) >= 1.5 * head_w:
                shoulder = i
                break

    if shoulder is not None:
        chin = y0 + int(shoulder * 0.90)
    else:
        # Head-and-shoulders / tight crop: face occupies more of the bbox.
        chin = y0 + int(height * 0.38)

    chin = max(y0 + 8, min(chin, y1))

    # Final x-range: pixels in [y0, chin] that stay inside the head band.
    head_slice = arr[y0:chin, band0:band1]
    cols = np.where(head_slice >= min_alpha)[1]
    if cols.size:
        hx0, hx1 = band0 + int(cols.min()), band0 + int(cols.max()) + 1
    else:
        hx0, hx1 = hx0_t, hx1_t
    pad = max(4, int(0.06 * (hx1 - hx0)))
    hx0 = max(0, hx0 - pad)
    hx1 = min(arr.shape[1], hx1 + pad)
    return (hx0, y0, hx1, chin)


def _estimate_face_box_pil(mask: Image.Image, min_alpha: int) -> Optional[tuple[int, int, int, int]]:
    """Slower fallback if numpy is unavailable."""
    m = mask.convert("L")
    w, h = m.size
    pix = m.load()
    rows = []
    x_min, x_max = w, 0
    y_min, y_max = h, 0
    found = False
    for y in range(h):
        xs = [x for x in range(w) if pix[x, y] >= min_alpha]
        if xs:
            found = True
            rows.append((y, xs[0], xs[-1] + 1, len(xs)))
            x_min, x_max = min(x_min, xs[0]), max(x_max, xs[-1] + 1)
            y_min, y_max = min(y_min, y), max(y_max, y + 1)
    if not found:
        return None
    height = y_max - y_min
    chin = y_min + int(height * 0.36)
    return (x_min, y_min, x_max, chin)


def bbox_from_mask(mask: Image.Image, min_alpha: int = 12) -> Optional[tuple[int, int, int, int]]:
    """Tight bounding box of the subject, or None if the mask is empty."""
    m = mask.convert("L")
    # getbbox on a thresholded copy
    hard = m.point(lambda v: 255 if v >= min_alpha else 0)
    box = hard.getbbox()
    return box


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Cut out a person with rembg and cache the mask.")
    parser.add_argument("--image", required=True, help="Source photo (RGB or RGBA).")
    parser.add_argument("--output", default=None, help="Mask PNG path. Default: <image>_mask_<model>.png")
    parser.add_argument(
        "--model",
        default=None,
        help="rembg session name. Default: birefnet-portrait, then rembg default.",
    )
    parser.add_argument("--work-dir", default=None, help="Directory for the cached mask.")
    parser.add_argument("--force", action="store_true", help="Recompute even if a cache exists.")
    args = parser.parse_args(argv)

    path, model_name = cutout(
        Path(args.image),
        output=Path(args.output) if args.output else None,
        model=args.model,
        work_dir=Path(args.work_dir) if args.work_dir else None,
        force=args.force,
    )
    mask = Image.open(path)
    box = bbox_from_mask(mask)
    face = estimate_face_box(mask)
    print(f"mask\t{path}")
    print(f"model\t{model_name}")
    print(f"size\t{mask.size[0]}x{mask.size[1]}")
    print(f"bbox\t{box}")
    print(f"face\t{face}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
