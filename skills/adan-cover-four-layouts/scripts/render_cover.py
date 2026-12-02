#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Compose a 1086×1448 opaque PNG cover in one of four typography layouts.

    python scripts/render_cover.py --image PHOTO.png --layout 四角构图 --title 四角构图 --output out.png
    python scripts/render_cover.py --image PHOTO.png --layout 叠压构图 --title 叠压构图 --subtitle 叠压构图技巧 --output out.png

Also writes a sibling 270px-wide thumbnail and a short 制作记录.md.
Never overwrites existing files; version suffixes are incremented.
Do not beautify or recolor the person; only scale the person bitmap down.
"""
from __future__ import annotations

import argparse
import datetime
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_ROOT = SCRIPT_DIR.parent
sys.path.insert(0, str(SCRIPT_DIR))

import cutout as cutout_mod  # noqa: E402
import extract_hook as hook_mod  # noqa: E402

CANVAS_W, CANVAS_H = 1086, 1448
SAFE_X_RATIO, SAFE_Y_RATIO = 0.08, 0.07
BORDER_PX = 32  # white outline at 1086×1448 (tutorial ~13px / 439)
YELLOW = (254, 221, 0)  # #FEDD00, measured from the tutorial
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
OPAQUE_BG = (18, 18, 20)
POLAROID = (250, 250, 247)
POLAROID_SIDE = 56
POLAROID_BOTTOM = 148

LAYOUT_CANON = {
    "四角构图": "四角构图",
    "四角": "四角构图",
    "sijiao": "四角构图",
    "叠压构图": "叠压构图",
    "叠压": "叠压构图",
    "dieya": "叠压构图",
    "「型构图": "「型构图",
    "「型构图结构法": "「型构图",
    "型构图": "「型构图",
    "L型": "「型构图",
    "结构法": "「型构图",
    "xingxing": "「型构图",
    "左右式排版": "左右式排版",
    "左右式": "左右式排版",
    "左右": "左右式排版",
    "zuoyou": "左右式排版",
}

# Ordered filename / stem probes. First hit among existing files wins.
FONT_PRIORITY = [
    ["UnboundedSans", "无界黑", "unboundedsans", "unbounded-sans"],
    ["YouSheBiaoTiHei", "优设标题黑", "youshebiaotihei"],
    ["NotoSansSC-Black", "NotoSansCJKsc-Black", "SourceHanSansSC-Heavy",
     "SourceHanSansSC-Black", "SourceHanSans-Heavy", "SourceHanSansCN-Heavy"],
    ["SourceHanSansSC-Bold", "思源黑体"],
    ["msyhbd", "msyhbd.ttc"],
    ["XinQingNian", "xinqingnian", "新青年体", "新青年"],
    ["NotoSansSC-Bold", "NotoSansCJK-Bold", "NotoSansCJK"],
    ["DejaVuSans-Bold", "DejaVuSans"],
]


# ---------------------------------------------------------------------------
# Geometry helpers
# ---------------------------------------------------------------------------

@dataclass
class Transform:
    scale: float
    ox: int
    oy: int

    def point(self, x: float, y: float) -> tuple[int, int]:
        return (int(round(x * self.scale + self.ox)), int(round(y * self.scale + self.oy)))

    def box(self, b: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
        x0, y0 = self.point(b[0], b[1])
        x1, y1 = self.point(b[2], b[3])
        return (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))


def rect_size(region: tuple[int, int, int, int]) -> tuple[int, int]:
    return region[2] - region[0], region[3] - region[1]


def safety_rect(region: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
    w, h = rect_size(region)
    dx = int(round(w * SAFE_X_RATIO))
    dy = int(round(h * SAFE_Y_RATIO))
    return (region[0] + dx, region[1] + dy, region[2] - dx, region[3] - dy)


def working_region(polaroid: bool) -> tuple[int, int, int, int]:
    if not polaroid:
        return (0, 0, CANVAS_W, CANVAS_H)
    return (POLAROID_SIDE, POLAROID_SIDE, CANVAS_W - POLAROID_SIDE, CANVAS_H - POLAROID_BOTTOM)


def boxes_overlap(a: tuple[int, int, int, int], b: tuple[int, int, int, int], pad: int = 0) -> bool:
    return not (
        a[2] <= b[0] + pad
        or a[0] >= b[2] - pad
        or a[3] <= b[1] + pad
        or a[1] >= b[3] - pad
    )


def inside(box: tuple[int, int, int, int], region: tuple[int, int, int, int]) -> bool:
    return box[0] >= region[0] and box[1] >= region[1] and box[2] <= region[2] and box[3] <= region[3]


def unique_path(path: Path) -> Path:
    path = Path(path)
    if not path.exists():
        return path
    stem, suffix = path.stem, path.suffix
    m = re.search(r"_v(\d+)$", stem)
    if m:
        prefix = stem[: m.start()]
        n = int(m.group(1))
        while True:
            n += 1
            cand = path.with_name(f"{prefix}_v{n}{suffix}")
            if not cand.exists():
                return cand
    n = 2
    while True:
        cand = path.with_name(f"{stem}_v{n}{suffix}")
        if not cand.exists():
            return cand
        n += 1



def safe_alpha_composite(dst: Image.Image, src: Image.Image, xy: tuple[int, int]) -> None:
    """alpha_composite that accepts negative or overflowing destinations."""
    x, y = int(xy[0]), int(xy[1])
    if x >= 0 and y >= 0 and x + src.width <= dst.width and y + src.height <= dst.height:
        dst.alpha_composite(src, (x, y))
        return
    dx0, dy0 = max(0, x), max(0, y)
    dx1, dy1 = min(dst.width, x + src.width), min(dst.height, y + src.height)
    if dx1 <= dx0 or dy1 <= dy0:
        return
    sx0, sy0 = dx0 - x, dy0 - y
    cropped = src.crop((sx0, sy0, sx0 + (dx1 - dx0), sy0 + (dy1 - dy0)))
    dst.alpha_composite(cropped, (dx0, dy0))


def safe_paste(dst: Image.Image, src: Image.Image, xy: tuple[int, int]) -> None:
    """Paste that accepts negative or overflowing destinations."""
    x, y = int(xy[0]), int(xy[1])
    dx0, dy0 = max(0, x), max(0, y)
    dx1, dy1 = min(dst.width, x + src.width), min(dst.height, y + src.height)
    if dx1 <= dx0 or dy1 <= dy0:
        return
    sx0, sy0 = dx0 - x, dy0 - y
    cropped = src.crop((sx0, sy0, sx0 + (dx1 - dx0), sy0 + (dy1 - dy0)))
    dst.paste(cropped, (dx0, dy0))


def canonical_layout(name: str) -> str:
    key = (name or "").strip()
    if key in LAYOUT_CANON:
        return LAYOUT_CANON[key]
    low = key.lower()
    if low in LAYOUT_CANON:
        return LAYOUT_CANON[low]
    raise ValueError(
        f"Unknown layout {name!r}. Use one of: 四角构图 / 叠压构图 / 「型构图 / 左右式排版 "
        "(aliases: 四角, sijiao, 叠压, dieya, 型构图, L型, 结构法, xingxing, 左右式, 左右, zuoyou)."
    )


# ---------------------------------------------------------------------------
# Fonts
# ---------------------------------------------------------------------------

def _font_roots() -> list[Path]:
    roots: list[Path] = []
    env = os.environ.get("COVER_FONTS_DIR") or os.environ.get("COVER_FONT_DIR")
    if env:
        roots.append(Path(env))
    roots.extend(
        [
            SKILL_ROOT / "fonts",
            Path("/usr/share/fonts"),
            Path("/usr/local/share/fonts"),
            Path.home() / ".fonts",
            Path.home() / ".local/share/fonts",
            Path("/mnt/c/Windows/Fonts"),
            Path("C:/Windows/Fonts"),
        ]
    )
    extra = os.environ.get("COVER_FONT")
    return roots, Path(extra) if extra else None


def _iter_font_files(root: Path):
    if not root.exists():
        return
    if root.is_file():
        yield root
        return
    for ext in ("*.ttf", "*.otf", "*.ttc", "*.TTF", "*.OTF", "*.TTC"):
        yield from root.rglob(ext)


def _name_matches(path: Path, needles: list[str]) -> bool:
    hay = path.name.lower()
    for n in needles:
        if n.lower() in hay or n in path.name:
            return True
    return False


def _ttc_sc_index(path: Path) -> int:
    try:
        from fontTools.ttLib import TTCollection

        col = TTCollection(str(path))
        for i, font in enumerate(col.fonts):
            for rec in font["name"].names:
                try:
                    s = rec.toUnicode()
                except Exception:
                    continue
                if any(tag in s for tag in ("SC", "Simplified", "Hans", "CJK SC")):
                    return i
    except Exception:
        pass
    # Probe a few indices for a CJK glyph.
    for i in range(0, 8):
        try:
            font = ImageFont.truetype(str(path), size=40, index=i)
            if font.getmask("中").size[0] > 0:
                return i
        except Exception:
            continue
    return 0


def discover_font_stack(explicit: Optional[Path] = None) -> list[tuple[Path, int, str]]:
    """Return a priority-ordered list of (path, index, label)."""
    found: list[tuple[Path, int, str]] = []
    seen = set()

    def add(path: Path, label: str):
        path = path.resolve()
        if not path.is_file():
            return
        key = str(path)
        if key in seen:
            return
        seen.add(key)
        index = _ttc_sc_index(path) if path.suffix.lower() == ".ttc" else 0
        found.append((path, index, label))

    if explicit:
        add(Path(explicit), "explicit")
    env_font = os.environ.get("COVER_FONT")
    if env_font:
        add(Path(env_font), "COVER_FONT")

    roots, _ = _font_roots()
    files: list[Path] = []
    for root in roots:
        try:
            files.extend(list(_iter_font_files(root)))
        except PermissionError:
            continue

    for group in FONT_PRIORITY:
        for path in files:
            if _name_matches(path, group):
                # For the broad "思源黑体" / SourceHanSans group, skip thin/light/regular if a black exists later
                name = path.name.lower()
                if any(bad in name for bad in ("light", "thin", "regular", "medium", "extralight")):
                    if not any(k in name for k in ("black", "heavy", "bold")):
                        continue
                add(path, path.name)

    # Always try system DejaVu as the last resort if not already added.
    for fallback in (
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("/home/box/.local/lib/python3.13/site-packages/matplotlib/mpl-data/fonts/ttf/DejaVuSans-Bold.ttf"),
    ):
        add(fallback, fallback.name)

    if not found:
        raise RuntimeError(
            "No fonts found. Place 无界黑 (UnboundedSans) or Noto Sans CJK Black under fonts/, "
            "or set COVER_FONTS_DIR / COVER_FONT."
        )
    return found


class FontStack:
    def __init__(self, entries: list[tuple[Path, int, str]]):
        self.entries = entries
        self.primary = entries[0]
        self._cache: dict[tuple[str, int, int], ImageFont.FreeTypeFont] = {}

    @property
    def label(self) -> str:
        return f"{self.primary[2]} ({self.primary[0]})"

    def _load(self, path: Path, index: int, size: int) -> ImageFont.FreeTypeFont:
        key = (str(path), index, size)
        if key not in self._cache:
            self._cache[key] = ImageFont.truetype(str(path), size=size, index=index)
        return self._cache[key]

    def font_for(self, ch: str, size: int) -> ImageFont.FreeTypeFont:
        for path, index, _label in self.entries:
            font = self._load(path, index, size)
            if _font_has_char(font, ch):
                return font
        return self._load(*self.primary[:2], size)


def _font_has_char(font: ImageFont.FreeTypeFont, ch: str) -> bool:
    try:
        mask = font.getmask(ch)
        if mask.size[0] <= 0 or mask.size[1] <= 0:
            return False
        # Reject a typical .notdef empty box when possible: very small ink for a CJK char.
        if ord(ch) > 127 and mask.size[0] < 4:
            return False
        return True
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Typography
# ---------------------------------------------------------------------------

def stroke_for(size: int, weight: float = 0.10) -> int:
    """Deprecated: tutorial type uses a hard drop shadow, not a stroke.

    Kept so older call sites don't crash; always returns 0.
    """
    return 0


def shadow_offset_for(size: int) -> tuple[int, int]:
    """Hard drop-shadow offset: down-right, ~6.7% of visual glyph height.

    Visual height of YouSheBiaoTiHei hanzi is ~0.70 * font_size, so
    0.067 * 0.70 ≈ 0.047 of font size. No blur, opaque black.
    """
    d = max(2, int(round(size * 0.047)))
    return (d, d)


def shadow_for(size: int) -> tuple[int, int]:
    # Back-compat alias used by a few call sites.
    return shadow_offset_for(size)


def render_glyph(
    ch: str,
    size: int,
    fill: tuple[int, int, int],
    stroke_w: int,
    stroke_fill: tuple[int, int, int],
    stack: FontStack,
    shadow: bool = True,
) -> Image.Image:
    """Render one character as fill + optional hard (unblurred) drop shadow.

    `stroke_w` is ignored. The tutorial has no uniform outline: the top and
    left of the fill sit on the background; black is a translated copy of
    the glyph at a down-right offset.
    """
    font = stack.font_for(ch, size)
    sx, sy = shadow_offset_for(size) if shadow else (0, 0)
    pad = 10 + abs(sx) + abs(sy)
    dim = max(size * 3, 64) + pad * 2
    tmp = Image.new("RGBA", (dim, dim), (0, 0, 0, 0))
    draw = ImageDraw.Draw(tmp)
    origin = (dim // 3, dim // 3)
    fill_rgba = fill + ((255,) if len(fill) == 3 else ())
    if shadow:
        # Opaque hard shadow: same glyph, translated, no blur, no stroke.
        draw.text(
            (origin[0] + sx, origin[1] + sy),
            ch,
            font=font,
            fill=(0, 0, 0, 255),
        )
    draw.text(
        origin,
        ch,
        font=font,
        fill=fill_rgba,
    )
    bbox = tmp.getbbox()
    if not bbox:
        empty = Image.new("RGBA", (max(1, size // 3), size), (0, 0, 0, 0))
        return empty
    return tmp.crop(bbox)


def _vcenter_paste(dst: Image.Image, src: Image.Image, x: int, row_h: int) -> None:
    y = (row_h - src.height) // 2
    dst.alpha_composite(src, (x, max(0, y)))


def compose_horizontal(
    text: str,
    size: int,
    fill: tuple[int, int, int],
    stack: FontStack,
    stroke_w: Optional[int] = None,
    stroke_fill: tuple[int, int, int] = BLACK,
    gap_ratio: float = 0.06,
    shadow: bool = True,
) -> Image.Image:
    if not text:
        return Image.new("RGBA", (1, 1), (0, 0, 0, 0))
    glyphs = [render_glyph(ch, size, fill, 0, stroke_fill, stack, shadow=shadow) for ch in text]
    gap = max(0, int(size * gap_ratio))
    width = sum(g.width for g in glyphs) + gap * (len(glyphs) - 1)
    height = max(g.height for g in glyphs)
    out = Image.new("RGBA", (max(1, width), max(1, height)), (0, 0, 0, 0))
    x = 0
    for i, g in enumerate(glyphs):
        _vcenter_paste(out, g, x, height)
        x += g.width + (gap if i < len(glyphs) - 1 else 0)
    return out


def compose_vertical(
    text: str,
    size: int,
    fill: tuple[int, int, int],
    stack: FontStack,
    stroke_w: Optional[int] = None,
    stroke_fill: tuple[int, int, int] = BLACK,
    gap_ratio: float = 0.10,
    shadow: bool = True,
) -> Image.Image:
    if not text:
        return Image.new("RGBA", (1, 1), (0, 0, 0, 0))
    glyphs = [render_glyph(ch, size, fill, 0, stroke_fill, stack, shadow=shadow) for ch in text]
    gap = max(0, int(size * gap_ratio))
    width = max(g.width for g in glyphs)
    height = sum(g.height for g in glyphs) + gap * (len(glyphs) - 1)
    out = Image.new("RGBA", (max(1, width), max(1, height)), (0, 0, 0, 0))
    y = 0
    for i, g in enumerate(glyphs):
        x = (width - g.width) // 2
        out.alpha_composite(g, (x, y))
        y += g.height + (gap if i < len(glyphs) - 1 else 0)
    return out


def compose_vertical_units(
    text: str,
    size: int,
    fill: tuple[int, int, int],
    stack: FontStack,
    gap_ratio: float = 0.10,
    col_max_w: Optional[int] = None,
    shadow: bool = True,
    fill_height: Optional[int] = None,
) -> Image.Image:
    """Vertical stack that keeps typographic units together.

    A run like "500" stays a horizontal cluster in the column (scaled to
    `col_max_w` if needed) instead of being stacked digit-by-digit.
    If `fill_height` is set and the stack is shorter, leftover space is
    distributed into the gaps so the column is actually filled.
    """
    units = hook_mod.iter_units(text) or ([text] if text else [])
    if not units:
        return Image.new("RGBA", (1, 1), (0, 0, 0, 0))
    glyphs = []
    for u in units:
        if len(u) > 1:
            g = compose_horizontal(u, size, fill, stack, gap_ratio=0.04, shadow=shadow)
            if col_max_w and g.width > col_max_w:
                ns = size
                while g.width > col_max_w and ns > 24:
                    ns -= 4
                    g = compose_horizontal(u, ns, fill, stack, gap_ratio=0.04, shadow=shadow)
            glyphs.append(g)
        else:
            glyphs.append(render_glyph(u, size, fill, 0, BLACK, stack, shadow=shadow))
    gap = max(0, int(size * gap_ratio))
    width = max(g.width for g in glyphs)
    content_h = sum(g.height for g in glyphs)
    n_gaps = max(0, len(glyphs) - 1)
    if fill_height and n_gaps and content_h + gap * n_gaps < fill_height:
        gap = max(gap, int((fill_height - content_h) / n_gaps))
        # Don't let gaps become huge (keep some typographic tightness).
        gap = min(gap, max(int(size * 0.28), 8))
    height = content_h + gap * n_gaps
    out = Image.new("RGBA", (max(1, width), max(1, height)), (0, 0, 0, 0))
    y = 0
    for i, g in enumerate(glyphs):
        x = (width - g.width) // 2
        out.alpha_composite(g, (x, y))
        y += g.height + (gap if i < len(glyphs) - 1 else 0)
    return out


def blit(canvas: Image.Image, layer: Image.Image, xy: tuple[int, int]) -> tuple[int, int, int, int]:
    x, y = int(xy[0]), int(xy[1])
    safe_alpha_composite(canvas, layer, (x, y))
    return (x, y, x + layer.width, y + layer.height)


def fit_layer(
    make,
    start_size: int,
    min_size: int,
    safety: tuple[int, int, int, int],
    place,
    forbidden: list[tuple[int, int, int, int]],
    size_step: int = 6,
) -> tuple[Image.Image, tuple[int, int, int, int], int]:
    """Shrink type until it sits in the safety area and misses forbidden boxes.

    `make(size) -> Image`. `place(layer, size) -> (x, y)` top-left.
    """
    size = start_size
    last = None
    while size >= min_size:
        layer = make(size)
        x, y = place(layer, size)
        box = (x, y, x + layer.width, y + layer.height)
        ok = inside(box, safety) and not any(boxes_overlap(box, f, pad=2) for f in forbidden)
        last = (layer, box, size)
        if ok:
            return last
        size -= size_step
    if last is None:
        layer = make(min_size)
        x, y = place(layer, min_size)
        last = (layer, (x, y, x + layer.width, y + layer.height), min_size)
    return last


# ---------------------------------------------------------------------------
# Photo / person
# ---------------------------------------------------------------------------

def clamp_scale(scale: float) -> float:
    # Never upscale the person bitmap. Allow a 1.5% cover-fit fudge so a
    # 1080-wide photo can fill a 1086-wide canvas without a visible gap.
    if scale <= 1.015:
        return min(scale, 1.015)
    return 1.0


def registered_transform(
    src_size: tuple[int, int],
    region: tuple[int, int, int, int],
    face_src: Optional[tuple[int, int, int, int]],
    face_target_cy: Optional[float] = None,
) -> Transform:
    sw, sh = src_size
    rx0, ry0, rx1, ry1 = region
    rw, rh = rx1 - rx0, ry1 - ry0
    cover_s = max(rw / sw, rh / sh)
    s = clamp_scale(cover_s)
    # Default: center the photo in the region.
    ox = rx0 + int(round((rw - sw * s) / 2))
    oy = ry0 + int(round((rh - sh * s) / 2))
    if face_src is not None and face_target_cy is not None:
        face_cy = (face_src[1] + face_src[3]) / 2
        oy = int(round(face_target_cy - face_cy * s))
        # If the scaled photo is tall enough to cover, clamp so we still fill
        # the region vertically when possible.
        scaled_h = sh * s
        if scaled_h >= rh:
            oy = max(ry1 - int(round(scaled_h)), min(oy, ry0))
        scaled_w = sw * s
        if scaled_w >= rw:
            ox = max(rx1 - int(round(scaled_w)), min(ox, rx0))
        else:
            ox = rx0 + int(round((rw - scaled_w) / 2))
    return Transform(scale=s, ox=ox, oy=oy)


def subject_fit_transform(
    bbox: tuple[int, int, int, int],
    target: tuple[int, int, int, int],
    align: str = "bottom-right",
) -> Transform:
    """Scale the full source so the subject bbox fits in `target`. s <= 1."""
    bw, bh = bbox[2] - bbox[0], bbox[3] - bbox[1]
    tw, th = target[2] - target[0], target[3] - target[1]
    if bw <= 0 or bh <= 0 or tw <= 0 or th <= 0:
        return Transform(1.0, 0, 0)
    s = clamp_scale(min(tw / bw, th / bh, 1.0))
    pb_w, pb_h = bw * s, bh * s
    if "right" in align:
        tx0 = target[2] - pb_w
    elif "left" in align:
        tx0 = target[0]
    else:
        tx0 = target[0] + (tw - pb_w) / 2
    if "bottom" in align:
        ty0 = target[3] - pb_h
    elif "top" in align:
        ty0 = target[1]
    else:
        ty0 = target[1] + (th - pb_h) / 2
    ox = int(round(tx0 - bbox[0] * s))
    oy = int(round(ty0 - bbox[1] * s))
    return Transform(scale=s, ox=ox, oy=oy)


def scale_rgba(im: Image.Image, scale: float) -> Image.Image:
    if abs(scale - 1.0) < 1e-6:
        return im.copy()
    w = max(1, int(round(im.width * scale)))
    h = max(1, int(round(im.height * scale)))
    return im.resize((w, h), Image.Resampling.LANCZOS)


def paint_background(
    canvas_rgba: Image.Image,
    photo: Image.Image,
    t: Transform,
    region: tuple[int, int, int, int],
) -> None:
    rgb = photo.convert("RGB")
    scaled = scale_rgba(rgb.convert("RGBA"), t.scale).convert("RGB")
    # Gap fill: blurred cover of the region, so short edges are not black bars.
    rw, rh = rect_size(region)
    fill = rgb.resize((max(1, rw), max(1, rh)), Image.Resampling.LANCZOS).filter(ImageFilter.GaussianBlur(28))
    fill = ImageEnhance.Brightness(fill).enhance(0.85)
    canvas_rgba.paste(fill.convert("RGBA"), (region[0], region[1]))
    tmp = Image.new("RGBA", canvas_rgba.size, (0, 0, 0, 0))
    # Only the photo pixels (not a full-region black field) go on top of the gap fill.
    safe_paste(tmp, scaled.convert("RGBA"), (t.ox, t.oy))
    # Clip to the working region (inner area when a Polaroid frame is on).
    clip = Image.new("L", canvas_rgba.size, 0)
    ImageDraw.Draw(clip).rectangle(region, fill=255)
    alpha = tmp.getchannel("A")
    tmp.putalpha(ImageChops.multiply(alpha, clip))
    canvas_rgba.alpha_composite(tmp)


def dim_side(
    canvas: Image.Image,
    region: tuple[int, int, int, int],
    mode: str,
    darken: float = 0.40,
    blur: float = 3.5,
    feather: int = 90,
) -> None:
    """Dim + slight blur on the typography side so type stays readable.

    Does not recolor the person sticker (applied before the sticker).
    """
    rx0, ry0, rx1, ry1 = region
    crop = canvas.crop(region).convert("RGB")
    w, h = crop.size
    blurred = crop.filter(ImageFilter.GaussianBlur(blur))
    dark = ImageEnhance.Brightness(blurred).enhance(max(0.15, 1.0 - darken))
    mask = Image.new("L", (w, h), 0)
    draw = ImageDraw.Draw(mask)
    if mode == "left":
        split = int(w * 0.50)
        solid = max(0, split - feather // 2)
        draw.rectangle([0, 0, solid, h], fill=255)
        for i in range(feather):
            x = solid + i
            if 0 <= x < w:
                draw.line([(x, 0), (x, h)], fill=255 - int(255 * i / max(1, feather - 1)))
    elif mode == "l-shape":
        left_w = int(w * 0.36)
        bot_h = int(h * 0.22)
        draw.rectangle([0, 0, left_w, h], fill=255)
        draw.rectangle([0, h - bot_h, w, h], fill=255)
        # Feather the inner edges of the L toward the opening.
        for i in range(feather):
            x = left_w + i
            v = 255 - int(255 * i / max(1, feather - 1))
            if 0 <= x < w:
                draw.line([(x, 0), (x, h - bot_h)], fill=v)
            y = h - bot_h - i
            if 0 <= y < h:
                draw.line([(left_w, y), (w, y)], fill=min(v, 200))
    else:
        return
    mixed = Image.composite(dark, crop, mask)
    canvas.paste(mixed.convert("RGBA"), (rx0, ry0))



def soften_background(
    canvas: Image.Image,
    region: tuple[int, int, int, int],
    blur: float = 24,
    darken: float = 0.22,
) -> None:
    """Blur + slightly darken the whole background photo.

    Used when the person sticker is shifted (「型 / 左右) so a sharp second
    copy of the subject does not sit under the type. The original photo
    remains as a color wash; the person is not recolored (the sticker is
    composited afterwards from the original pixels).
    """
    rx0, ry0, rx1, ry1 = region
    crop = canvas.crop(region).convert("RGB")
    soft = crop.filter(ImageFilter.GaussianBlur(blur))
    soft = ImageEnhance.Brightness(soft).enhance(max(0.15, 1.0 - darken))
    canvas.paste(soft.convert("RGBA"), (rx0, ry0))


def erase_subject_from_background(
    canvas: Image.Image,
    mask: Image.Image,
    t: "Transform",
    region: tuple[int, int, int, int],
    dilate: int = 28,
) -> None:
    """Fill the original (registered) subject in the background so a
    shifted sticker does not leave a second recognizable face.

    The mask is painted with a heavily blurred neighbor wash, then the
    seam is blurred. Person pixels themselves are not recolored — this
    only edits the background layer, before the sticker is composited.
    """
    rx0, ry0, rx1, ry1 = region
    crop = canvas.crop(region).convert("RGB")
    mw, mh = crop.size
    # Scale the source mask into the region with the same transform as the
    # background photo. t.ox/t.oy are in canvas coords.
    m = mask.convert("L")
    ms = scale_rgba(m.convert("RGBA"), t.scale).split()[-1]
    layer = Image.new("L", (mw, mh), 0)
    # Position of the scaled mask relative to the region origin.
    layer.paste(ms, (t.ox - rx0, t.oy - ry0))
    k = dilate * 2 + 1
    if k % 2 == 0:
        k += 1
    # Widen a bit so hair remnants disappear too.
    layer = layer.filter(ImageFilter.MaxFilter(min(k, 51)))
    # Neighbor wash: very strong blur of the current crop.
    wash = crop.filter(ImageFilter.GaussianBlur(48))
    wash = ImageEnhance.Brightness(wash).enhance(0.78)
    filled = Image.composite(wash, crop, layer)
    # Hide the seam.
    filled = Image.composite(
        filled.filter(ImageFilter.GaussianBlur(6)),
        filled,
        layer.filter(ImageFilter.GaussianBlur(8)),
    )
    canvas.paste(filled.convert("RGBA"), (rx0, ry0))


def top_aligned_cover_transform(
    src_size: tuple[int, int],
    region: tuple[int, int, int, int],
) -> Transform:
    """Cover the region, pin the photo's top to the region's top.

    For tight close-ups this keeps the ceiling / wall above the hair
    (headroom for 四角 / 叠压 type) and crops the lower body instead of
    center-cropping the hair off the top of the canvas.
    """
    sw, sh = src_size
    rx0, ry0, rx1, ry1 = region
    rw, rh = rx1 - rx0, ry1 - ry0
    s = clamp_scale(max(rw / sw, rh / sh))
    ox = rx0 + int(round((rw - sw * s) / 2))
    oy = ry0  # top-align
    # If the scaled photo is shorter than the region (shouldn't happen on
    # 9:16 sources into 3:4), fall back to centering vertically.
    if sh * s < rh:
        oy = ry0 + int(round((rh - sh * s) / 2))
    return Transform(scale=s, ox=ox, oy=oy)


def cover_right_transform(
    src_size: tuple[int, int],
    face_src: Optional[tuple[int, int, int, int]],
    region: tuple[int, int, int, int],
    target: tuple[int, int, int, int],
) -> Transform:
    """Place a large (only-shrink) person so they fill `target` (right half
    or 「 opening), with 五官 kept intact and sitting inside `target`.

    Allows cropping the source. The sticker may slightly cross the left
    edge of `target` (the tutorial finger does), but the face center is
    pushed into the target.
    """
    sw, sh = src_size
    tx0, ty0, tx1, ty1 = target
    tw, th = tx1 - tx0, ty1 - ty0
    rx0, ry0, rx1, ry1 = region
    # Prefer a large cover scale of the target (and of the full canvas).
    cover_s = max(tw / sw, th / sh, (rx1 - rx0) / sw, (ry1 - ry0) / sh)
    s = clamp_scale(cover_s)
    # Default: align the photo's right edge to the target/canvas right,
    # and top-align or face-center vertically.
    ox = tx1 - int(round(sw * s))
    if face_src is not None:
        fcx = (face_src[0] + face_src[2]) / 2
        fcy = (face_src[1] + face_src[3]) / 2
        fw = face_src[2] - face_src[0]
        fh = face_src[3] - face_src[1]
        # Put the face center at ~58% into the target (slightly left of
        # the target's center so a bit of hair can overflow left).
        desired_cx = tx0 + tw * 0.55
        desired_cy = ty0 + th * 0.38
        ox = int(round(desired_cx - fcx * s))
        oy = int(round(desired_cy - fcy * s))
        # Keep 五官 inside the target: the inner 60% of the head box
        # (approximate 五官) must stay in target.
        features = (
            face_src[0] + fw * 0.18,
            face_src[1] + fh * 0.22,
            face_src[2] - fw * 0.18,
            face_src[3] - fh * 0.12,
        )
        feat_box_x0 = features[0] * s + ox
        feat_box_x1 = features[2] * s + ox
        feat_box_y0 = features[1] * s + oy
        feat_box_y1 = features[3] * s + oy
        # If 五官 stick out of the target, shift (and if needed shrink)
        # until they fit, but never below a scale that still looks large.
        for _ in range(12):
            shift_x = 0
            shift_y = 0
            if feat_box_x0 < tx0:
                shift_x = tx0 - feat_box_x0
            if feat_box_x1 > tx1:
                shift_x = min(shift_x, 0) + (tx1 - feat_box_x1) if shift_x == 0 else shift_x
                # If both sides overflow, we must shrink.
                if feat_box_x1 - feat_box_x0 > tw:
                    s = clamp_scale(min(s, tw / (features[2] - features[0]) * 0.98))
                    ox = int(round(desired_cx - fcx * s))
                    oy = int(round(desired_cy - fcy * s))
                    feat_box_x0 = features[0] * s + ox
                    feat_box_x1 = features[2] * s + ox
                    feat_box_y0 = features[1] * s + oy
                    feat_box_y1 = features[3] * s + oy
                    continue
            if feat_box_y0 < ty0:
                shift_y = ty0 - feat_box_y0
            if feat_box_y1 > ty1:
                if feat_box_y1 - feat_box_y0 > th:
                    s = clamp_scale(min(s, th / (features[3] - features[1]) * 0.98))
                    ox = int(round(desired_cx - fcx * s))
                    oy = int(round(desired_cy - fcy * s))
                    feat_box_x0 = features[0] * s + ox
                    feat_box_x1 = features[2] * s + ox
                    feat_box_y0 = features[1] * s + oy
                    feat_box_y1 = features[3] * s + oy
                    continue
                shift_y = ty1 - feat_box_y1
            if abs(shift_x) < 1 and abs(shift_y) < 1:
                break
            ox = int(round(ox + shift_x))
            oy = int(round(oy + shift_y))
            feat_box_x0 = features[0] * s + ox
            feat_box_x1 = features[2] * s + ox
            feat_box_y0 = features[1] * s + oy
            feat_box_y1 = features[3] * s + oy
    else:
        oy = ty0 + int(round((th - sh * s) / 2))
    return Transform(scale=s, ox=ox, oy=oy)


def features_box_on_canvas(
    face_box: Optional[tuple[int, int, int, int]],
) -> Optional[tuple[int, int, int, int]]:
    """Tighten a head box to approximate 五官 (leave hair out)."""
    if not face_box:
        return None
    x0, y0, x1, y1 = face_box
    w, h = x1 - x0, y1 - y0
    return (
        int(x0 + w * 0.18),
        int(y0 + h * 0.22),
        int(x1 - w * 0.18),
        int(y1 - h * 0.12),
    )


def make_sticker(person_rgba: Image.Image, border: int = BORDER_PX) -> tuple[Image.Image, tuple[int, int]]:
    """Uniform white outline around the subject. No drop shadow.

    Tutorial measurement: ~13px on a 439-wide cover ≈ 32px on 1086.
    The white is a stroke, not a shadow; outside the ring the background
    meets the white directly.
    """
    w, h = person_rgba.size
    pad = border + 8
    canvas = Image.new("RGBA", (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
    px, py = pad, pad
    alpha = person_rgba.split()[-1]
    full = Image.new("L", canvas.size, 0)
    full.paste(alpha, (px, py))
    hard = full.point(lambda v: 255 if v > 90 else 0)
    k = border * 2 + 1
    if k % 2 == 0:
        k += 1
    # MaxFilter expands the silhouette by ~border px, then a 1px blur
    # only to anti-alias the ring (not a designed soft shadow).
    wb = hard.filter(ImageFilter.MaxFilter(k))
    wb = wb.filter(ImageFilter.GaussianBlur(0.8))
    wb = wb.point(lambda v: 255 if v > 80 else (int(v * 2.2) if v > 20 else 0))
    ring = Image.new("RGBA", canvas.size, WHITE + (0,))
    ring.putalpha(wb)
    canvas.alpha_composite(ring)
    canvas.alpha_composite(person_rgba, (px, py))
    return canvas, (px, py)


def paste_person(
    canvas: Image.Image,
    person_src_rgba: Image.Image,
    t: Transform,
) -> tuple[int, int, int, int]:
    scaled = scale_rgba(person_src_rgba, t.scale)
    sticker, origin = make_sticker(scaled, BORDER_PX)
    pos = (t.ox - origin[0], t.oy - origin[1])
    safe_alpha_composite(canvas, sticker, pos)
    # Subject box on canvas ≈ opaque bounds of the scaled person (not the outline).
    alpha = scaled.split()[-1]
    box = alpha.getbbox() or (0, 0, scaled.width, scaled.height)
    return (t.ox + box[0], t.oy + box[1], t.ox + box[2], t.oy + box[3])


# ---------------------------------------------------------------------------
# Layouts
# ---------------------------------------------------------------------------

@dataclass
class RenderResult:
    image: Image.Image
    text_boxes: list[tuple[str, tuple[int, int, int, int]]] = field(default_factory=list)
    face_box: Optional[tuple[int, int, int, int]] = None
    person_box: Optional[tuple[int, int, int, int]] = None
    person_scale: float = 1.0
    notes: list[str] = field(default_factory=list)
    breaks: dict = field(default_factory=dict)
    font_label: str = ""
    mask_path: Optional[Path] = None
    model_name: str = ""


def _anchor_tl(layer: Image.Image, safety, dx=0, dy=0):
    return (safety[0] + dx, safety[1] + dy)


def compose_sijiao(
    canvas: Image.Image,
    title: str,
    stack: FontStack,
    safety: tuple[int, int, int, int],
    face_box: Optional[tuple[int, int, int, int]],
    start_size: int = 331,
) -> tuple[list, dict, list[str]]:
    units = hook_mod.split_sijiao(title)
    notes = []
    if len(hook_mod.iter_units(title)) == 4 and all(len(hook_mod.iter_units(u)) == 1 for u in units):
        notes.append("四角构图：4 个 unit，一字一角。")
    else:
        notes.append(
            "四角构图：标题不是 4 个 unit，已按规则均分到四角 "
            f"TL/TR/BL/BR = {units}，未改写原文。"
        )
    # Forbidden zone is 五官, not the full hair/head — type may overlap hair.
    forbidden = []
    feat = features_box_on_canvas(face_box)
    if feat:
        forbidden = [feat]
    sw = safety[2] - safety[0]
    sh = safety[3] - safety[1]
    boxes = []
    # Corner cells as % of the full canvas, then clipped to the safety rect.
    cells = {
        "TL": (0.08, 0.07, 0.38, 0.32),
        "TR": (0.62, 0.07, 0.92, 0.32),
        "BL": (0.08, 0.68, 0.42, 0.93),
        "BR": (0.58, 0.68, 0.92, 0.93),
    }

    def cell_rect(corner):
        l, t, r, b = cells[corner]
        return (
            max(safety[0], int(round(CANVAS_W * l))),
            max(safety[1], int(round(CANVAS_H * t))),
            min(safety[2], int(round(CANVAS_W * r))),
            min(safety[3], int(round(CANVAS_H * b))),
        )

    def place_for(corner, cell):
        def _place(layer, _size):
            if corner == "TL":
                return (cell[0], cell[1])
            if corner == "TR":
                return (cell[2] - layer.width, cell[1])
            if corner == "BL":
                return (cell[0], cell[3] - layer.height)
            return (cell[2] - layer.width, cell[3] - layer.height)
        return _place

    names = ["TL", "TR", "BL", "BR"]
    for corner, text in zip(names, units):
        if not text:
            continue
        cell = cell_rect(corner)
        cw, ch = cell[2] - cell[0], cell[3] - cell[1]
        n_units = max(len(hook_mod.iter_units(text)), len(text), 1)

        def make(size, text=text):
            return compose_horizontal(text, size, YELLOW, stack)

        # One-character corners start at the locked 16%H size (~331).
        # Multi-character corners start at the largest size that can
        # theoretically fit the cell.
        if n_units == 1:
            start = start_size
            min_size = 96
        else:
            start = min(start_size, int(cw / max(n_units * 0.86, 1) / 0.9), int(ch / 0.70))
            start = max(start, 96)
            min_size = 56 if n_units >= 5 else 72

        layer, box, used = fit_layer(
            make,
            start_size=start,
            min_size=min_size,
            safety=cell,
            place=place_for(corner, cell),
            forbidden=forbidden,
        )
        size = used
        while (layer.width > cw or layer.height > ch) and size > min_size:
            size -= 6
            layer = make(size)
        x, y = place_for(corner, cell)(layer, size)
        # Final clamp into the cell / safety.
        x = max(cell[0], min(x, cell[2] - layer.width))
        y = max(cell[1], min(y, cell[3] - layer.height))
        box = blit(canvas, layer, (x, y))
        if feat and boxes_overlap(box, feat, pad=2):
            notes.append(f"{corner} 文字仍与五官相交，已尽量避开。")
        boxes.append((f"{corner}:{text}", box))
        forbidden = forbidden + [box]
    return boxes, {"corners": names, "units": units}, notes


def compose_dieya(
    canvas: Image.Image,
    title: str,
    subtitle: Optional[str],
    stack: FontStack,
    safety: tuple[int, int, int, int],
    face_box: Optional[tuple[int, int, int, int]],
    person_box: Optional[tuple[int, int, int, int]],
    stage: str,
    midline: Optional[str] = None,
) -> tuple[list, dict, list[str]]:
    """stage='title' draws the main title; stage='subtitle' draws top-layer type."""
    spec = hook_mod.split_dieya(title, subtitle)
    if midline:
        mid = midline.strip("\n")
        spec = dict(spec)
        spec["midline"] = mid
    else:
        mid = ""
    notes: list[str] = []
    boxes: list = []
    lines = [ln for ln in spec["title_lines"] if ln]
    sub = spec.get("subtitle") or ""
    feat = features_box_on_canvas(face_box)

    if stage == "title":
        def make(size):
            parts = [compose_horizontal(ln, size, YELLOW, stack) for ln in lines]
            gap = max(8, size // 12)
            w = max(p.width for p in parts)
            h = sum(p.height for p in parts) + gap * (len(parts) - 1)
            out = Image.new("RGBA", (max(1, w), max(1, h)), (0, 0, 0, 0))
            y = 0
            for i, p in enumerate(parts):
                out.alpha_composite(p, ((w - p.width) // 2, y))
                y += p.height + (gap if i < len(parts) - 1 else 0)
            return out

        def sticker_top():
            # The white outline sits BORDER_PX above the hair/mask top and
            # will cover the title once the sticker is composited.
            if person_box:
                return person_box[1] - BORDER_PX
            if face_box:
                return face_box[1] - BORDER_PX
            return safety[1] + int(CANVAS_H * 0.12)

        def place(layer, _size):
            x = (safety[0] + safety[2] - layer.width) // 2
            top = sticker_top()
            # At most the lower 28% of the glyphs may tuck behind the outline/hair.
            overlap = int(layer.height * 0.28)
            y = top - layer.height + overlap
            y = max(safety[1], min(y, safety[3] - layer.height))
            x = max(safety[0], min(x, safety[2] - layer.width))
            return (x, y)

        def visible_ratio(layer, xy):
            top = sticker_top()
            hidden = max(0, (xy[1] + layer.height) - top)
            return 1.0 - hidden / max(1, layer.height)

        nchars = sum(len(hook_mod.iter_units(l)) for l in lines)
        start = 327 if nchars <= 4 else (240 if nchars <= 6 else 200)
        layer, box, used = fit_layer(make, start, 72, safety, place, [])
        # Shrink until >= 70% of the title sits above the sticker/hair peak.
        size = used
        xy = place(layer, size)
        while visible_ratio(layer, xy) < 0.70 and size > 72:
            size -= 6
            layer = make(size)
            xy = place(layer, size)
        box = blit(canvas, layer, xy)
        boxes.append(("title:" + "/".join(lines), box))
        vis = visible_ratio(layer, xy)
        notes.append(f"叠压主标题约 {vis:.0%} 露出在发顶/白边之上（可读性下限 70%），下部保留叠压层次。")
        return boxes, spec, notes

    if not sub and not mid:
        notes.append("叠压构图需要副标题；本次未提供，只放了主标题。")
        return boxes, spec, notes

    forbidden = [feat] if feat else []
    # Subtitle sits on the torso, around 76%H in the tutorial. On a close-up
    # keep it below the chin (feat bottom / face bottom) and inside safety.
    chin = feat[3] if feat else (face_box[3] if face_box else safety[1] + int(0.50 * (safety[3] - safety[1])))
    torso_top = chin + 12
    # Preferred tutorial-like position (~76% of canvas).
    preferred_y = int(CANVAS_H * 0.76)

    mid_box = None
    if mid:
        def make_mid(size):
            return compose_horizontal(mid, size, WHITE, stack)

        def place_mid(layer, _size):
            x = (safety[0] + safety[2] - layer.width) // 2
            y = max(torso_top, preferred_y - layer.height - 8)
            y = max(safety[1], min(y, safety[3] - layer.height))
            x = max(safety[0], min(x, safety[2] - layer.width))
            return (x, y)

        mid_start = 96 if len(mid) <= 8 else 80
        layer, box, _used = fit_layer(make_mid, mid_start, 48, safety, place_mid, forbidden)
        mid_box = blit(canvas, layer, (box[0], box[1]))
        if feat and boxes_overlap(mid_box, feat, pad=2):
            notes.append("中行小字仍与五官相交，请检查人物取景。")
        boxes.append((f"midline:{mid}", mid_box))
        forbidden = forbidden + [mid_box]
        notes.append(f"叠压中行小字：「{mid}」，字号小于上层钩子。")

    if sub:
        def make(size):
            fill = YELLOW if mid else WHITE
            return compose_horizontal(sub, size, fill, stack)

        def place(layer, _size):
            x = (safety[0] + safety[2] - layer.width) // 2
            if mid_box is not None:
                y = mid_box[3] + 10
            else:
                y = max(torso_top, preferred_y)
            if feat and y < feat[3] + 8:
                y = feat[3] + 8
            y = max(safety[1], min(y, safety[3] - layer.height))
            x = max(safety[0], min(x, safety[2] - layer.width))
            return (x, y)

        start = 220 if mid else 196
        min_sz = 72 if mid else 64
        layer, box, _used = fit_layer(make, start, min_sz, safety, place, forbidden)
        box = blit(canvas, layer, (box[0], box[1]))
        if feat and boxes_overlap(box, feat, pad=2):
            notes.append("副标题仍与五官相交，请检查人物取景。")
        boxes.append((f"subtitle:{sub}", box))
    return boxes, spec, notes


def compose_xingxing(
    canvas: Image.Image,
    title: str,
    subtitle: Optional[str],
    stack: FontStack,
    safety: tuple[int, int, int, int],
    face_box: Optional[tuple[int, int, int, int]],
    midline: Optional[str] = None,
) -> tuple[list, dict, list[str]]:
    spec = hook_mod.split_xingxing(title, subtitle)
    vertical, bottom = spec["vertical"], spec["bottom"]
    mid = (midline or "").strip()
    if mid:
        spec = dict(spec)
        spec["midline"] = mid
    notes = [f"「型构图折行：竖排「{vertical}」+ 底栏「{bottom}」" + (f"+ 小字「{mid}」" if mid else "") + "。"]
    feat = features_box_on_canvas(face_box)
    forbidden = [feat] if feat else []
    boxes = []
    sw, sh = rect_size(safety)
    col_w = int(CANVAS_W * 0.22)
    col_left = safety[0]

    # Reserve bottom bar + optional midline, then stretch the vertical
    # column so it fills from the top safety edge down to that reserve.
    reserve_h = 0
    if bottom:
        reserve_h += int(sh * 0.20)
    if mid:
        reserve_h += int(sh * 0.10)
    avail_h = sh - reserve_h - 8
    n_v = max(1, len(hook_mod.iter_units(vertical)))
    # Target: n units + (n-1) gaps fill avail_h. Visual h ≈ 0.70 * size,
    # gap ≈ 0.10 * size → avail ≈ n*0.70s + (n-1)*0.10s.
    denom = n_v * 0.70 + max(0, n_v - 1) * 0.10
    start_v = int(avail_h / max(denom, 0.7))
    start_v = max(96, min(330, start_v))

    def make_v(size, col_max=col_w):
        return compose_vertical_units(vertical, size, YELLOW, stack, gap_ratio=0.10, col_max_w=col_max, fill_height=avail_h)

    def place_v(layer, _size):
        return (col_left, safety[1])

    v_layer, v_box, v_size = fit_layer(
        make_v,
        start_size=start_v,
        min_size=72,
        safety=(safety[0], safety[1], min(safety[2], safety[0] + int(sw * 0.42)), safety[3] - reserve_h),
        place=place_v,
        forbidden=forbidden,
    )
    size = v_size
    # If the stack is shorter than the available column, bump the size up
    # so the left column is actually filled (the whole point of the lock).
    while v_layer.height < avail_h * 0.92 and size < 360:
        trial = make_v(size + 8)
        if trial.width > int(sw * 0.42) or trial.height > avail_h:
            break
        size += 8
        v_layer = trial
    while (v_layer.width > int(sw * 0.42) or v_layer.height > avail_h) and size > 72:
        size -= 6
        v_layer = make_v(size)
    v_box = blit(canvas, v_layer, (col_left, safety[1]))
    boxes.append((f"vertical:{vertical}", v_box))
    notes.append(f"「型竖栏字号 {size}，高度占可用竖栏 {v_layer.height / max(1, avail_h):.0%}。")

    mid_box = None
    if bottom:
        def make_b(bsize):
            return compose_horizontal(bottom, bsize, YELLOW, stack)

        def place_b(layer, _size):
            x = col_left
            y = safety[3] - layer.height
            return (x, y)

        # Prefer a size close to the vertical column (locked ~ same visual height).
        b_start = min(330, max(size, int((safety[2] - col_left) / max(len(hook_mod.iter_units(bottom)) * 0.92, 1))))
        b_layer, b_box, _bs = fit_layer(
            make_b,
            start_size=b_start,
            min_size=64,
            safety=safety,
            place=place_b,
            forbidden=forbidden,
        )
        b_box = blit(canvas, b_layer, (b_box[0], b_box[1]))
        if feat and boxes_overlap(b_box, feat, pad=2):
            notes.append("底栏与五官相交，已尽量下移；请检查人物位置。")
        boxes.append((f"bottom:{bottom}", b_box))
        forbidden = forbidden + [b_box]
    else:
        b_box = None

    if mid:
        def make_m(msize):
            return compose_horizontal(mid, msize, WHITE, stack)

        def place_m(layer, _size):
            x = col_left
            if b_box is not None:
                y = b_box[1] - layer.height - 8
            else:
                y = safety[3] - layer.height
            if y < v_box[3] + 4:
                y = min(v_box[3] + 4, safety[3] - layer.height)
            y = max(safety[1], min(y, safety[3] - layer.height))
            x = max(safety[0], min(x, safety[2] - layer.width))
            return (x, y)

        m_start = 90 if len(mid) <= 8 else 72
        m_layer, m_box, _ms = fit_layer(
            make_m,
            start_size=m_start,
            min_size=48,
            safety=safety,
            place=place_m,
            forbidden=forbidden + [v_box],
        )
        mid_box = blit(canvas, m_layer, (m_box[0], m_box[1]))
        if feat and boxes_overlap(mid_box, feat, pad=2):
            notes.append("「型中行小字与五官相交，已尽量避开。")
        boxes.append((f"midline:{mid}", mid_box))
    return boxes, spec, notes


def compose_zuoyou(
    canvas: Image.Image,
    title: str,
    subtitle: Optional[str],
    stack: FontStack,
    safety: tuple[int, int, int, int],
    face_box: Optional[tuple[int, int, int, int]],
    midline: Optional[str] = None,
) -> tuple[list, dict, list[str]]:
    spec = hook_mod.split_zuoyou(title, subtitle)
    main, sub = spec["title"], spec.get("subtitle") or ""
    mid = (midline or "").strip()
    if mid:
        spec = dict(spec)
        spec["midline"] = mid
    notes = [f"左右式排版：左侧竖排「{main}」" + (f" + 旁注「{sub}」" if sub else "") + (f" + 小字「{mid}」" if mid else "") + "。"]
    feat = features_box_on_canvas(face_box)
    forbidden = [feat] if feat else []
    boxes = []
    mid_x = (safety[0] + safety[2]) // 2
    # Keep all type in the left half, plus the 8% left safety.
    left_limit = min(mid_x - 8, safety[2])
    left_safety = (safety[0], safety[1], left_limit, safety[3])

    mid_box = None
    if mid:
        def make_mid(size):
            return compose_horizontal(mid, size, WHITE, stack)

        def place_mid(layer, _size):
            x = left_safety[0]
            y = left_safety[1]
            return (x, y)

        m_start = 90 if len(mid) <= 8 else 72
        m_layer, m_box, _ms = fit_layer(
            make_mid, m_start, 48, left_safety, place_mid, forbidden,
        )
        mid_box = blit(canvas, m_layer, (m_box[0], m_box[1]))
        boxes.append((f"midline:{mid}", mid_box))
        forbidden = forbidden + [mid_box]
        col_safety = (left_safety[0], mid_box[3] + 8, left_limit, left_safety[3])
    else:
        col_safety = left_safety
    col_h = col_safety[3] - col_safety[1]
    col_w = col_safety[2] - col_safety[0]

    n_main = max(1, len(hook_mod.iter_units(main)))
    denom = n_main * 0.70 + max(0, n_main - 1) * 0.10
    start_main = int(col_h / max(denom, 0.7))
    start_main = max(96, min(260, start_main))

    def make_main(size):
        return compose_vertical_units(main, size, YELLOW, stack, gap_ratio=0.10, col_max_w=int(col_w * 0.62), fill_height=col_h)

    def place_main(layer, _size):
        # Fill the remaining left column; top-align (tutorial starts near the top
        # unless a midline is taking the top band).
        y = col_safety[1]
        return (col_safety[0], y)

    layer, box, used = fit_layer(
        make_main,
        start_size=start_main,
        min_size=64,
        safety=col_safety,
        place=place_main,
        forbidden=forbidden,
    )
    # Grow to fill the column height when possible.
    size = used
    while layer.height < col_h * 0.90 and size < 300:
        trial = make_main(size + 8)
        if trial.width > int(col_w * 0.70) or trial.height > col_h:
            break
        size += 8
        layer = trial
    box = blit(canvas, layer, (col_safety[0], col_safety[1]))
    boxes.append((f"title:{main}", box))
    notes.append(f"左右式主标题字号 {size}，竖栏高度占可用 {layer.height / max(1, col_h):.0%}。")

    if sub:
        def make_sub(s):
            return compose_vertical_units(sub, s, WHITE, stack, gap_ratio=0.10, col_max_w=int(col_w * 0.40))

        gap = 16

        def place_sub(s_layer, _size):
            x = box[2] + gap
            # Tutorial: white subtitle sits at mid-lower right of the main title,
            # not top-aligned with the first character.
            y = box[1] + max(0, int(layer.height * 0.35))
            y = min(y, col_safety[3] - s_layer.height)
            y = max(col_safety[1], y)
            return (x, y)

        s_layer, s_box, _s = fit_layer(
            make_sub,
            start_size=max(56, int(size * 0.65)),
            min_size=44,
            safety=col_safety,
            place=place_sub,
            forbidden=forbidden,
        )
        s_box = blit(canvas, s_layer, (s_box[0], s_box[1]))
        boxes.append((f"subtitle:{sub}", s_box))
    return boxes, spec, notes


def write_thumbnail(image: Image.Image, path: Path) -> Path:
    path = unique_path(path)
    w = 270
    h = max(1, round(image.height * w / image.width))
    thumb = image.convert("RGB").resize((w, h), Image.Resampling.LANCZOS)
    path.parent.mkdir(parents=True, exist_ok=True)
    thumb.save(path, "PNG")
    return path


def write_record(path: Path, result: RenderResult, args, output: Path, thumb: Path, now: str) -> Path:
    path = unique_path(path)
    face = result.face_box
    overlaps = []
    if face:
        for name, box in result.text_boxes:
            if name.startswith("title:") and args and canonical_layout(args.layout) == "叠压构图" and "subtitle" not in name:
                # Main title of 叠压 is behind the person; overlap with the face is intended.
                continue
            if boxes_overlap(box, face, pad=0):
                overlaps.append(f"{name} ∩ face")
    lines = [
        f"# 封面制作记录",
        "",
        f"- 时间：{now}（Asia/Shanghai）",
        f"- 布局：{canonical_layout(args.layout)}",
        f"- 源图：{Path(args.image).resolve()}",
        f"- 蒙版：{result.mask_path}（模型 {result.model_name}）",
        f"- 画布：{CANVAS_W}×{CANVAS_H} 不透明 PNG；Polaroid 框：{'开' if args.polaroid else '关（默认）'}",
        f"- 成品：{output}",
        f"- 缩略图：{thumb}（宽 270px）",
        f"- 文案（按原文，只做折行/断字，不改写、不另加字）"
        f"{'；本次未提供文案，使用该布局教程原封面默认字样' if getattr(args, 'used_tutorial_default', False) else ''}：",
        f"  - 标题：{args.title}",
        f"  - 中行小字：{getattr(args, 'midline', None) or '（无）'}",
        f"  - 副标题：{args.subtitle or '（无）'}",
        f"  - 折行：{result.breaks}",
        f"- 字体：{result.font_label}",
        f"- 人物：白边 {BORDER_PX}px 均匀描边（无人物投影）；字效为右下硬阴影、无描边；缩放系数 {result.person_scale:.4f}（只缩不放）；未美颜、未调色、未改亮度。",
        f"- 人物框：{result.person_box}",
        f"- 脸框（发际/头顶–下巴）：{face}",
        f"- 文字框：{result.text_boxes}",
        f"- 与脸重叠（叠压主标题除外）：{overlaps or '无'}",
        f"- 备注：",
    ]
    for n in result.notes:
        lines.append(f"  - {n}")
    if not result.notes:
        lines.append("  - （无）")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def compose(args) -> tuple[Image.Image, RenderResult]:
    layout = canonical_layout(args.layout)
    image_path = Path(args.image)
    work_dir = Path(args.work_dir) if args.work_dir else image_path.parent
    work_dir.mkdir(parents=True, exist_ok=True)

    mask_arg = Path(args.mask) if args.mask else None
    if mask_arg and mask_arg.is_file():
        mask_path, model_name = mask_arg, "provided"
    else:
        mask_path, model_name = cutout_mod.cutout(
            image_path,
            output=mask_arg,
            model=args.model,
            work_dir=work_dir,
            force=bool(args.force_cutout),
        )
    photo = Image.open(image_path)
    mask = Image.open(mask_path).convert("L")
    if mask.size != photo.size:
        mask = mask.resize(photo.size, Image.Resampling.LANCZOS)
    person_rgba = cutout_mod.load_person_rgba(image_path, mask_path)
    face_src = cutout_mod.estimate_face_box(mask)
    person_bbox = cutout_mod.bbox_from_mask(mask) or (0, 0, photo.width, photo.height)

    region = working_region(bool(args.polaroid))
    safety = safety_rect(region)
    stack = FontStack(discover_font_stack(Path(args.font) if args.font else None))

    # Base canvas
    if args.polaroid:
        canvas = Image.new("RGBA", (CANVAS_W, CANVAS_H), POLAROID + (255,))
    else:
        canvas = Image.new("RGBA", (CANVAS_W, CANVAS_H), OPAQUE_BG + (255,))

    notes: list[str] = []
    text_boxes: list = []
    breaks: dict = {}
    face_box = None
    person_box = None
    person_scale = 1.0

    if layout in ("四角构图", "叠压构图"):
        # Cover-fit, top-aligned: keep the ceiling/wall above the hair so
        # large corner / overlay type has room. Background and sticker share
        # one transform (they stay registered on the same subject).
        t = top_aligned_cover_transform(photo.size, region)
        paint_background(canvas, photo, t, region)
        if layout == "叠压构图":
            tmp_face = t.box(face_src) if face_src else None
            tmp_person = t.box(person_bbox)
            b, br, n = compose_dieya(
                canvas, args.title, args.subtitle, stack, safety, tmp_face, tmp_person, stage="title",
                midline=getattr(args, "midline", None),
            )
            text_boxes.extend(b)
            breaks = br
            notes.extend(n)
            person_box = paste_person(canvas, person_rgba, t)
            face_box = t.box(face_src) if face_src else None
            person_scale = t.scale
            b2, _, n2 = compose_dieya(
                canvas, args.title, args.subtitle, stack, safety, face_box, person_box, stage="subtitle",
                midline=getattr(args, "midline", None),
            )
            text_boxes.extend(b2)
            notes.extend(n2)
        else:
            person_box = paste_person(canvas, person_rgba, t)
            face_box = t.box(face_src) if face_src else None
            person_scale = t.scale
            b, br, n = compose_sijiao(canvas, args.title, stack, safety, face_box)
            text_boxes.extend(b)
            breaks = br
            notes.extend(n)
        notes.append(f"人物顶对齐铺满，缩放 {person_scale:.4f}（只缩不放，保留头顶以上墙面）。")
    else:
        # 「型 / 左右: background is the original photo, cleaned of the
        # registered face, then dimmed on the type side. The sticker is
        # moved to fill the right opening / right half, cropped as needed.
        bg_t = top_aligned_cover_transform(photo.size, region)
        paint_background(canvas, photo, bg_t, region)
        erase_subject_from_background(canvas, mask, bg_t, region, dilate=32)
        soften_background(canvas, region, blur=28, darken=0.28)
        dim_side(
            canvas,
            region,
            mode="l-shape" if layout == "「型构图" else "left",
            darken=0.48,
            blur=8.0,
            feather=110,
        )

        if layout == "左右式排版":
            # Right half, with a small overflow allowance toward the left
            # (tutorial finger crosses the midline).
            mid = int((region[0] + region[2]) / 2)
            target = (
                mid - 40,
                region[1],
                region[2],
                region[3],
            )
        else:
            # Opening of the 「: right of the vertical column, above the bottom bar.
            target = (
                int(region[0] + (region[2] - region[0]) * 0.28),
                region[1],
                region[2],
                int(region[3] - (region[3] - region[1]) * 0.22),
            )
        t = cover_right_transform(photo.size, face_src, region, target)
        person_box = paste_person(canvas, person_rgba, t)
        face_box = t.box(face_src) if face_src else None
        person_scale = t.scale
        if layout == "「型构图":
            b, br, n = compose_xingxing(
                canvas, args.title, args.subtitle, stack, safety, face_box,
                midline=getattr(args, "midline", None),
            )
        else:
            b, br, n = compose_zuoyou(
                canvas, args.title, args.subtitle, stack, safety, face_box,
                midline=getattr(args, "midline", None),
            )
        text_boxes.extend(b)
        breaks = br
        notes.extend(n)
        notes.append(f"人物贴满右侧开口/右半边，缩放 {person_scale:.4f}（只缩不放，允许裁切；背景已去掉原位人脸）。")

    # Flatten to opaque RGB (paste onto polaroid / dark base already opaque).
    opaque = Image.new("RGB", (CANVAS_W, CANVAS_H), POLAROID if args.polaroid else OPAQUE_BG)
    opaque.paste(canvas.convert("RGB"), (0, 0))
    # Re-export as RGBA-without-alpha for a consistent PNG.
    out_img = opaque.convert("RGB")

    result = RenderResult(
        image=out_img,
        text_boxes=text_boxes,
        face_box=face_box,
        person_box=person_box,
        person_scale=person_scale,
        notes=notes,
        breaks=breaks,
        font_label=stack.label,
        mask_path=mask_path,
        model_name=model_name,
    )
    return out_img, result


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Render a 3:4 short-video cover in one of four layouts.")
    p.add_argument("--image", required=True, help="Person photo.")
    p.add_argument("--mask", default=None, help="Existing subject mask (skips rembg if the file exists).")
    p.add_argument("--layout", required=True, help="四角构图 / 叠压构图 / 「型构图 / 左右式排版 (or aliases).")
    p.add_argument(
        "--title",
        default=None,
        help="Locked main title; wording is not changed. If omitted, the layout's tutorial-cover text is used.",
    )
    p.add_argument(
        "--subtitle",
        default=None,
        help="Locked subtitle (needed for a full 叠压构图). Filled from the tutorial default only when --title is also omitted.",
    )
    p.add_argument("--midline", default=None, help="Optional smaller locked middle line (kept verbatim, rendered smaller than the hook).")
    p.add_argument("--output", required=True, help="Output PNG path.")
    p.add_argument("--polaroid", action="store_true", help="Optional Polaroid-style white frame. Default: off.")
    p.add_argument("--work-dir", default=None, help="Where to cache the rembg mask.")
    p.add_argument("--model", default=None, help="rembg session name (default: birefnet-portrait, then rembg default).")
    p.add_argument("--font", default=None, help="Override path to the primary title font.")
    p.add_argument("--force-cutout", action="store_true", help="Recompute the rembg mask even if a cache exists.")
    return p


def apply_default_copy(args):
    """Fill missing title/subtitle from the layout's tutorial-cover wording.

    If the caller already passed a title, that wording is used verbatim and
    a missing subtitle is left empty (never invented). Tutorial defaults are
    applied only when no title was given.
    """
    layout = canonical_layout(args.layout)
    defaults = hook_mod.tutorial_copy(layout)
    title = (args.title or "").strip()
    subtitle = (args.subtitle or "").strip() or None
    used_default = False
    if not title:
        args.title = defaults["title"]
        used_default = True
        if not subtitle:
            args.subtitle = defaults["subtitle"]
    else:
        args.title = title
        args.subtitle = subtitle
    args.used_tutorial_default = used_default
    return args


def main(argv: Optional[list[str]] = None) -> int:
    args = apply_default_copy(build_parser().parse_args(argv))
    output = unique_path(Path(args.output))
    output.parent.mkdir(parents=True, exist_ok=True)
    image, result = compose(args)
    image.save(output, "PNG")
    thumb = write_thumbnail(image, output.with_name(output.stem + "_缩略图检查_270px.png"))
    tz = datetime.timezone(datetime.timedelta(hours=8))
    now = datetime.datetime.now(tz).strftime("%Y-%m-%d %H:%M")
    record = write_record(
        output.with_name(output.stem + "_制作记录.md"),
        result,
        args,
        output,
        thumb,
        now,
    )
    print(f"cover\t{output}")
    print(f"thumb\t{thumb}")
    print(f"record\t{record}")
    print(f"layout\t{canonical_layout(args.layout)}")
    print(f"title\t{args.title}")
    print(f"subtitle\t{args.subtitle or ''}")
    if getattr(args, "used_tutorial_default", False):
        print("copy\t教程原封面默认字样")
    print(f"scale\t{result.person_scale:.4f}")
    print(f"font\t{result.font_label}")
    print(f"mask\t{result.mask_path} ({result.model_name})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
