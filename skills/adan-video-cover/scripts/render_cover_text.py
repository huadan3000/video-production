from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont


W, H = 2160, 3840
SAFE = (220, 480, 1940, 3260)
PALE_YELLOW = (255, 245, 137, 255)  # #FFF589
WHITE = (255, 255, 248, 255)


def locate_font(explicit: str | None) -> Path:
    paths = ([Path(explicit)] if explicit else []) + [
        Path(r"C:\Users\Administrator\AppData\Local\JianYingPro\User Data\Resources\Font\新青年体.ttf"),
        Path(r"C:\Windows\Fonts\msyhbd.ttc"),
    ]
    for path in paths:
        if path.exists():
            return path
    raise FileNotFoundError("找不到新青年体或中文粗体")


def fitted_font(path: Path, text: str, target_size: int, max_width: int, spacing: int) -> ImageFont.FreeTypeFont:
    probe = ImageDraw.Draw(Image.new("L", (1, 1)))
    for size in range(target_size, 95, -2):
        font = ImageFont.truetype(str(path), size)
        width = sum(probe.textlength(char, font=font) for char in text) + spacing * (len(text) - 1)
        if width <= max_width:
            return font
    raise ValueError(f"这行文字太长，无法在安全区内排版：{text}")


def title_width(text: str, font: ImageFont.FreeTypeFont) -> float:
    probe = ImageDraw.Draw(Image.new("L", (1, 1)))
    return sum(probe.textlength(char, font=font) for char in text) + 12 * (len(text) - 1)


def choose_title_lines(text: str, font_path: Path, break_index: int | None) -> tuple[str, ...]:
    if break_index is not None:
        if not 0 < break_index < len(text):
            raise ValueError("标题断行位置必须位于文字内部")
        return text[:break_index], text[break_index:]

    display_font = ImageFont.truetype(str(font_path), 220)
    if title_width(text, display_font) <= 1460:
        return (text,)

    protected = ("自媒体", "起号", "个人IP", "视频", "Codex", "AI")
    candidates = []
    for index in range(2, len(text) - 1):
        first, second = text[:index], text[index:]
        first_width = title_width(first, display_font)
        second_width = title_width(second, display_font)
        penalty = 0
        for phrase in protected:
            start = text.find(phrase)
            if start >= 0 and start < index < start + len(phrase):
                penalty += 1000
        if text[index - 1].isascii() and text[index].isascii():
            if text[index - 1].isalnum() and text[index].isalnum():
                penalty += 1000
        score = max(first_width, second_width) + abs(first_width - second_width) * 0.12 + penalty
        candidates.append((score, index))
    if not candidates:
        return (text,)
    best_index = min(candidates)[1]
    return text[:best_index], text[best_index:]


def text_layer(text: str, font: ImageFont.FreeTypeFont, color: tuple[int, ...], designed: bool, spacing: int) -> Image.Image:
    probe = ImageDraw.Draw(Image.new("L", (1, 1)))
    bounds = [probe.textbbox((0, 0), char, font=font, stroke_width=2) for char in text]
    advance = [probe.textlength(char, font=font) for char in text]
    width = round(sum(advance) + spacing * (len(text) - 1))
    top, bottom = min(b[1] for b in bounds), max(b[3] for b in bounds)
    height = bottom - top
    pad = 70 if designed else 40
    mask = Image.new("L", (width + pad * 2, height + pad * 2 + 20))
    d = ImageDraw.Draw(mask)
    cursor = float(pad)
    stagger = (0, -7, 3, -4, 5, -2, 2) if designed else (0, -3, 2, -2, 3)
    for index, (char, step) in enumerate(zip(text, advance)):
        d.text((cursor, pad - top + stagger[index % len(stagger)]), char, font=font, fill=255, stroke_width=2)
        cursor += step + spacing

    shadow = Image.new("RGBA", mask.size)
    if designed:
        # 参考图：先描出深棕硬边，再向右下逐层推出厚度。
        outline = mask.filter(ImageFilter.MaxFilter(15))
        soft = Image.new("RGBA", mask.size, (38, 22, 15, 0))
        soft.putalpha(outline.filter(ImageFilter.GaussianBlur(10)).point(lambda a: int(a * 0.75)))
        shadow.alpha_composite(soft, (32, 28))
        for shift in range(30, -1, -3):
            extrusion = Image.new("RGBA", mask.size, (69, 39, 25, 0))
            extrusion.putalpha(outline)
            shadow.alpha_composite(extrusion, (shift, round(shift * 0.75)))
        border = Image.new("RGBA", mask.size, (60, 32, 21, 0))
        border.putalpha(outline)
        shadow.alpha_composite(border)
    else:
        # 每个字自身投影，不能只依靠半透明底色块承托白字/黄字。
        contour = mask.filter(ImageFilter.MaxFilter(7))
        soft = Image.new("RGBA", mask.size, (16, 12, 13, 0))
        soft.putalpha(contour.filter(ImageFilter.GaussianBlur(9)).point(lambda a: int(a * 0.72)))
        shadow.alpha_composite(soft, (13, 14))
        hard = Image.new("RGBA", mask.size, (20, 13, 13, 0))
        hard.putalpha(contour.point(lambda a: int(a * 0.82)))
        shadow.alpha_composite(hard, (6, 7))

    ink = Image.new("RGBA", mask.size, color)
    ink.putalpha(mask)
    shadow.alpha_composite(ink)
    return shadow


def place(canvas: Image.Image, element: Image.Image, x: int, y: int) -> None:
    canvas.alpha_composite(element, (x, y))


def render(
    line1: str,
    line2: str,
    footer: str,
    font_path: Path,
    title_break_index: int | None = None,
) -> Image.Image:
    image = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    title_lines = choose_title_lines(line1, font_path, title_break_index)
    middle_font = fitted_font(font_path, line2, 137, 1390, 22)
    bottom_font = fitted_font(font_path, footer, 170, 1280, 22)

    for index, title_text in enumerate(title_lines):
        title_font = fitted_font(font_path, title_text, 220 if index == 0 else 232, 1460, 12)
        title = text_layer(title_text, title_font, PALE_YELLOW, designed=True, spacing=12)
        y = 520 if len(title_lines) == 2 and index == 0 else (870 if len(title_lines) == 2 else 565)
        x = round((W - title.width) / 2) + (70 if index == 1 else 0)
        place(image, title, x, y)

    # 两条半透明小贴条有轻微角度和错位，避免机械的右对齐。
    for text, font, color, top, opacity, spacing, angle, right in [
        (line2, middle_font, WHITE, 2500, 139, 22, 3, 1750),
        (footer, bottom_font, PALE_YELLOW, 2860, 157, 22, -2, 1860),
    ]:
        glyph = text_layer(text, font, color, designed=False, spacing=spacing)
        label = Image.new("RGBA", (glyph.width + 46, glyph.height + 24))
        label_draw = ImageDraw.Draw(label)
        label_draw.rounded_rectangle(
            (2, 2, label.width - 2, label.height - 2),
            radius=15,
            fill=(35, 26, 25, opacity),
        )
        place(label, glyph, 23, 12)
        tilted = label.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True)
        place(image, tilted, right - tilted.width, top)

    bbox = image.getchannel("A").getbbox()
    if bbox is None:
        raise RuntimeError("没有生成可见文字")
    x1, y1, x2, y2 = bbox
    sx1, sy1, sx2, sy2 = SAFE
    if not (sx1 <= x1 and sy1 <= y1 and x2 <= sx2 and y2 <= sy2):
        raise RuntimeError(f"封面元素越过安全区：{bbox}；允许范围：{SAFE}")
    print(f"size={image.size} mode={image.mode} alpha_bbox={bbox} font={font_path}")
    return image


def main() -> None:
    parser = argparse.ArgumentParser(description="生成阿蛋固定版式透明文字封面")
    parser.add_argument("--line1", required=True)
    parser.add_argument("--line2", required=True)
    parser.add_argument("--footer", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--font")
    parser.add_argument("--title-break-index", type=int, help="可选：指定长标题的语义断行位置；默认按实际字宽自动选择")
    args = parser.parse_args()
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    image = render(args.line1, args.line2, args.footer, locate_font(args.font), args.title_break_index)
    image.save(output)
    print(output)


if __name__ == "__main__":
    main()
