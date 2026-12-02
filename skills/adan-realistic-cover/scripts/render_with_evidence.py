"""Compose the default realistic cover using the installed four-layout renderer."""
import os
from pathlib import Path
import sys

override = os.environ.get("ADAN_FOUR_COVER_SKILL")
library = Path(override) if override else (
    Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")) / "skills" / "adan-cover-four-layouts"
)
sys.path.insert(0, str(library / "scripts"))
import render_cover as cover
from PIL import Image, ImageOps


def main():
    parser = cover.build_parser()
    parser.set_defaults(layout="叠压构图")
    for action in parser._actions:
        if action.dest == "layout":
            action.required = False
    parser.add_argument("--evidence", type=Path, required=True,
                        help="Actual image, screenshot or transparent frame from the current video")
    args = parser.parse_args()
    if cover.canonical_layout(args.layout) != "叠压构图" or args.polaroid or args.midline:
        parser.error("This renderer uses full-bleed overlap with one subtitle")
    if not args.title or not args.subtitle:
        parser.error("Provide both headline and subtitle for the current video")
    if not args.evidence.is_file():
        parser.error("Evidence image does not exist")

    stack = cover.FontStack(cover.discover_font_stack(Path(args.font) if args.font else None))
    subtitle = args.subtitle
    # Let the upstream renderer position the yellow headline behind the original subject.
    args.subtitle = None
    cover.BORDER_PX = round(cover.CANVAS_W * .009)
    base, result = cover.compose(args)
    img = base.convert("RGBA")
    w, h = img.size
    left, top, right, bottom = cover.safety_rect(cover.working_region(False))
    footer = None
    for size in range(round(w*.138), 41, -2):
        candidate = cover.compose_horizontal(subtitle, size, cover.WHITE, stack)
        if candidate.width <= right-left and candidate.height <= round(h*.094):
            footer = candidate
            break
    if footer is None:
        parser.error("Subtitle needs an intentional line break or shorter copy")
    footer_y = bottom - footer.height
    gap = round(h*.021)
    face_bottom = result.face_box[3] if result.face_box else round(h*.56)
    evidence_top = max(round(h*.57), face_bottom + gap)
    evidence_height = min(round(h*.25), footer_y-gap-evidence_top)
    if evidence_height < round(h*.12):
        parser.error("Choose a wider portrait crop that leaves room below the chin")
    visual = ImageOps.exif_transpose(Image.open(args.evidence)).convert("RGBA")
    alpha = visual.getchannel("A")
    bounds = alpha.getbbox()
    if bounds is None:
        parser.error("The evidence is completely transparent")
    visual = visual.crop(bounds)
    visual = ImageOps.contain(visual, (round(w*.69), evidence_height), Image.Resampling.LANCZOS)
    img.alpha_composite(visual, ((w-visual.width)//2,footer_y-gap-visual.height))
    img.alpha_composite(footer, ((w-footer.width)//2,footer_y))

    target = Path(args.output)
    target.parent.mkdir(parents=True,exist_ok=True)
    if target.exists():
        parser.error("Output exists. Choose a new version filename")
    img.convert("RGB").save(target)
    print(f"{target} | {w}x{h} | face lower edge {face_bottom} | evidence {visual.size}")


if __name__ == "__main__":
    main()

