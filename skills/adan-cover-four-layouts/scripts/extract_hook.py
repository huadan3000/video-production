#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Propose cover copy and a layout from a transcript / topic notes.

This script does NOT call paid APIs. It prints a deterministic heuristic
result as JSON, plus (optionally) a filled LLM prompt the agent should run
itself when a better reading of the material is needed.

If the user already locked the cover text, pass it as --title / --subtitle.
The wording is copied verbatim; only line/character breaks are proposed.

    python scripts/extract_hook.py --transcript talk.txt --topic "封面该怎么排"
    python scripts/extract_hook.py --title "四角构图" --layout 四角构图
    python scripts/extract_hook.py --layout 叠压构图
    python scripts/extract_hook.py --transcript talk.txt --print-prompt
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Optional

# Layout aliases — keep in sync with render_cover.py / references/layouts.md
LAYOUT_ALIASES = {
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

# Tutorial-cover default typography. Use only when the caller did not pass copy.
# If the caller passes locked copy, use that wording verbatim.
DEFAULT_COPY = {
    "四角构图": {"title": "四角构图", "subtitle": None},
    "叠压构图": {"title": "叠压构图", "subtitle": "叠压构图技巧"},
    "「型构图": {"title": "「型构图", "subtitle": "结构法"},
    "左右式排版": {"title": "左右式排版", "subtitle": "结构技巧方法"},
}

SENTENCE_SPLIT = re.compile(r"(?<=[。！？!?\n])")
WHITESPACE = re.compile(r"[\s\u3000]+")
# A run of ASCII letters/digits counts as one typographic unit (e.g. "500").
UNIT_RE = re.compile(r"[A-Za-z0-9]+|[^A-Za-z0-9\s\u3000]")

HOOK_HINTS = (
    "其实", "不用", "不要", "别", "记住", "只", "就是", "才", "原来",
    "到底", "怎么", "为什么", "千万", "一定", "先问", "问自己", "够了",
    "就够", "别让", "真相", "误区", "一句", "三个", "3个", "一步",
)


def normalize_layout(name: Optional[str]) -> Optional[str]:
    if not name:
        return None
    key = name.strip()
    return LAYOUT_ALIASES.get(key, LAYOUT_ALIASES.get(key.lower(), key))


def tutorial_copy(layout: Optional[str] = None) -> dict:
    """Return the tutorial-cover wording for a layout.

    These are the default example strings, taken from the original tutorial
    covers — not a caller's locked hook. Callers that already locked copy
    must pass that copy and must not use this default.
    """
    key = normalize_layout(layout) or "四角构图"
    if key not in DEFAULT_COPY:
        key = "四角构图"
    data = DEFAULT_COPY[key]
    return {"layout": key, "title": data["title"], "subtitle": data["subtitle"]}


def iter_units(text: str) -> list[str]:
    """Split locked wording into typographic units without changing glyphs.

    Whitespace is treated as a break only and is dropped. A run of ASCII
    letters or digits stays one unit so "2024年" → ["2024", "年"]. Every other
    character (CJK, punctuation) is its own unit.
    """
    if text is None:
        return []
    return UNIT_RE.findall(text)


def _join_units(units: list[str]) -> str:
    # Re-join so ASCII units don't collide with CJK, but don't invent spaces
    # inside CJK runs. "2024"+"年" → "2024年"; "叠"+"压" → "叠压".
    out = []
    for unit in units:
        if not out:
            out.append(unit)
            continue
        prev = out[-1]
        if unit.isascii() and unit.isalnum() and prev and prev[-1].isascii() and prev[-1].isalnum():
            out.append(" " + unit)
        else:
            out.append(unit)
    return "".join(out)


def split_sijiao(title: str) -> list[str]:
    """Distribute units into four corner slots: TL, TR, BL, BR.

    Prefer 4 units (one character/unit per corner). If the locked title is
    not 4 units, split as evenly as possible; leftover units go to earlier
    corners. Empty corners are allowed when there are fewer than 4 units.
    No wording is invented or dropped.

    If the title already contains explicit breaks (newline / ｜ / ／ / | / /)
    that yield 1–4 parts, those parts are used as the corner slots in
    TL / TR / BL / BR order. Separator characters are breaks only and are
    not printed.
    """
    raw = title or ""
    for sep in ("\n", "｜", "／", "|", "/"):
        if sep in raw:
            parts = [p.strip() for p in raw.split(sep) if p.strip()]
            if 1 <= len(parts) <= 4:
                slots = ["", "", "", ""]
                for i, part in enumerate(parts):
                    slots[i] = part
                return slots
            break
    units = iter_units(title)
    n = len(units)
    slots = ["", "", "", ""]
    if n == 0:
        return slots
    base, rem = divmod(n, 4)
    sizes = [base + (1 if i < rem else 0) for i in range(4)]
    idx = 0
    for i, size in enumerate(sizes):
        slots[i] = _join_units(units[idx : idx + size])
        idx += size
    return slots


def split_xingxing(title: str, subtitle: Optional[str] = None) -> dict:
    """L / 「 split: short vertical stack + remaining words as the bottom bar.

    Rules (locked wording, breaks only):
      1. If a subtitle is provided, vertical = title, bottom = subtitle.
      2. Else if the title contains a newline or / or ｜ or ／, split there
         (first part vertical, remainder bottom).
      3. Else auto-split by units:
         - n <= 3: all vertical, bottom empty
         - n == 4: 2 vertical + 2 bottom
         - n == 5: 3 vertical + 2 bottom
         - n == 6: 3 vertical + 3 bottom
         - n >= 7: first 4 units vertical, remainder bottom
    """
    if subtitle:
        return {"vertical": title.strip("\n"), "bottom": subtitle.strip("\n")}
    raw = title or ""
    for sep in ("\n", "｜", "／", "|", "/"):
        if sep in raw:
            left, right = raw.split(sep, 1)
            return {"vertical": left.strip(), "bottom": right.strip()}
    units = iter_units(raw)
    n = len(units)
    if n <= 3:
        return {"vertical": _join_units(units), "bottom": ""}
    if n == 4:
        cut = 2
    elif n in (5, 6):
        cut = 3
    else:
        cut = 4
    return {
        "vertical": _join_units(units[:cut]),
        "bottom": _join_units(units[cut:]),
    }


def split_dieya(title: str, subtitle: Optional[str] = None) -> dict:
    """Main title (may wrap at a natural break) + subtitle (or empty)."""
    main = (title or "").strip("\n")
    sub = (subtitle or "").strip("\n") if subtitle else ""
    lines = [ln for ln in re.split(r"[\n｜／|/]", main) if ln != ""]
    if len(lines) >= 2 and not sub:
        return {"title_lines": lines, "subtitle": ""}
    return {"title_lines": lines or [main], "subtitle": sub}


def split_zuoyou(title: str, subtitle: Optional[str] = None) -> dict:
    """Vertical main title; optional smaller vertical subtitle beside it."""
    main = (title or "").strip("\n")
    sub = (subtitle or "").strip("\n") if subtitle else ""
    if not sub:
        for sep in ("\n", "｜", "／", "|", "/"):
            if sep in main:
                left, right = main.split(sep, 1)
                return {"title": left.strip(), "subtitle": right.strip()}
    return {"title": main, "subtitle": sub}


def breaks_for_all(title: str, subtitle: Optional[str] = None) -> dict:
    return {
        "四角构图": {"corners": ["TL", "TR", "BL", "BR"], "units": split_sijiao(title)},
        "叠压构图": split_dieya(title, subtitle),
        "「型构图": split_xingxing(title, subtitle),
        "左右式排版": split_zuoyou(title, subtitle),
    }


def _read_maybe(value: Optional[str]) -> str:
    if not value:
        return ""
    path = Path(value)
    if value != "-" and path.is_file():
        return path.read_text(encoding="utf-8")
    if value == "-":
        return sys.stdin.read()
    return value


def _sentences(text: str) -> list[str]:
    if not text:
        return []
    parts = [WHITESPACE.sub("", p).strip(" \t\r\n　-—…") for p in SENTENCE_SPLIT.split(text)]
    return [p for p in parts if p]


def _char_len(text: str) -> int:
    return len(iter_units(text))


def _looks_like_summary(text: str) -> bool:
    # Long sentences that dump several points are a poor cover hook.
    return _char_len(text) > 18 or text.count("，") + text.count(",") >= 3


def _has_invented_number(text: str, source: str) -> bool:
    src_nums = set(re.findall(r"\d+", source))
    for num in re.findall(r"\d+", text):
        if num not in src_nums:
            return True
    return False


def _score_candidate(text: str, source: str) -> float:
    n = _char_len(text)
    score = 0.0
    if 4 <= n <= 12:
        score += 6
    elif 3 <= n <= 16:
        score += 3
    elif n < 3 or n > 22:
        score -= 4
    if text.endswith(("？", "?")):
        score += 3
    if any(h in text for h in HOOK_HINTS):
        score += 2
    if _looks_like_summary(text):
        score -= 5
    if _has_invented_number(text, source):
        score -= 10
    # Prefer spoken, specific wording already in the source
    if text and text in source:
        score += 1
    return score


def heuristic_extract(
    transcript: str = "",
    topic: str = "",
    locked_title: Optional[str] = None,
    locked_subtitle: Optional[str] = None,
    chosen_layout: Optional[str] = None,
) -> dict:
    layout = normalize_layout(chosen_layout)
    source = "\n".join(s for s in (topic, transcript) if s)

    if not (locked_title or "").strip() and not (transcript or "").strip() and not (topic or "").strip():
        defaults = tutorial_copy(layout)
        title = defaults["title"]
        subtitle = defaults["subtitle"]
        suggested, rationale = _suggest_layout(title, subtitle, layout or defaults["layout"])
        return {
            "hook": title,
            "subtitle": subtitle,
            "suggested_layout": suggested,
            "layout_locked": layout,
            "rationale": (
                "未提供文案或逐字稿，使用该布局教程原封面字样作为默认示例。"
                "若调用方已锁定文案，应一字不改使用锁定文案，只做折行/断字。"
                + ((" " + rationale) if rationale else "")
            ),
            "locked": False,
            "used_tutorial_default": True,
            "breaks": breaks_for_all(title, subtitle),
        }

    if locked_title is not None and locked_title != "":
        title = locked_title
        subtitle = locked_subtitle if locked_subtitle else None
        suggested, rationale = _suggest_layout(title, subtitle, layout)
        return {
            "hook": title,
            "subtitle": subtitle,
            "suggested_layout": suggested,
            "layout_locked": layout,
            "rationale": (
                "用户已锁定封面文案，按原文使用，只做折行/断字，不改写。"
                + ((" " + rationale) if rationale else "")
            ),
            "locked": True,
            "breaks": breaks_for_all(title, subtitle),
        }

    candidates: list[str] = []
    for sent in _sentences(transcript):
        candidates.append(sent)
        # Also consider a short clause before the first comma if the sentence is long
        for comma in ("，", ",", "、"):
            if comma in sent:
                head = sent.split(comma, 1)[0]
                if 3 <= _char_len(head) <= 14:
                    candidates.append(head)
                break
    if topic:
        candidates.append(WHITESPACE.sub("", topic).strip())
        candidates.extend(_sentences(topic))

    # Deduplicate while keeping order
    seen = set()
    uniq = []
    for c in candidates:
        key = c.strip()
        if key and key not in seen:
            seen.add(key)
            uniq.append(key)

    if not uniq:
        hook = topic.strip() or ""
        subtitle = None
        suggested, rationale = _suggest_layout(hook, subtitle, layout)
        return {
            "hook": hook,
            "subtitle": subtitle,
            "suggested_layout": suggested,
            "layout_locked": layout,
            "rationale": "材料里没有可切分的句子，退回主题原句。" + ((" " + rationale) if rationale else ""),
            "locked": False,
            "breaks": breaks_for_all(hook, subtitle),
        }

    ranked = sorted(uniq, key=lambda t: _score_candidate(t, source), reverse=True)
    hook = ranked[0]
    # A subtitle is only proposed when a shorter, distinct supporting phrase
    # already exists in the source — never a content summary.
    subtitle = None
    weak_endings = tuple("前候后时中的地得")
    for cand in ranked[1:]:
        if cand in hook or hook in cand:
            continue
        n = _char_len(cand)
        if not (4 <= n <= 10) or _looks_like_summary(cand):
            continue
        # Skip mid-sentence fragments such as "开会前".
        if n <= 5 and cand.endswith(weak_endings) and not cand.endswith(("？", "?", "！", "!")):
            continue
        subtitle = cand
        break

    suggested, rationale = _suggest_layout(hook, subtitle, layout)
    # 叠压 really wants a subtitle; if we didn't find one, say so rather than inventing.
    if suggested == "叠压构图" and not subtitle:
        rationale += " 叠压构图需要副标题，但材料里没有找到更短的第二句，请向用户确认或只用主标题出图。"

    return {
        "hook": hook,
        "subtitle": subtitle,
        "suggested_layout": suggested,
        "layout_locked": layout,
        "rationale": rationale,
        "locked": False,
        "breaks": breaks_for_all(hook, subtitle),
        "candidates": ranked[:6],
    }


def _suggest_layout(
    hook: str,
    subtitle: Optional[str],
    locked_layout: Optional[str],
) -> tuple[str, str]:
    if locked_layout:
        return locked_layout, f"布局已指定为{locked_layout}。"
    n = _char_len(hook)
    if n == 4 and not subtitle:
        return "四角构图", "主钩子正好是 4 个 typographic units，适合四角构图（四字四角、冲击力强）。"
    if subtitle and n <= 8:
        return "叠压构图", "已有主标题+更短副标题，适合叠压构图（主标题在人物下方，副标题压在躯干上）。"
    if n >= 6:
        # Longer structured phrases fit 「型 or 左右; prefer 「型 as the IP default.
        return "「型构图", "钩子偏长，按「型拆成左侧竖排+底部横条，人物放在「的开口里；左右式排版也合适。"
    if n <= 8 and not subtitle:
        return "左右式排版", "中等长度的单行钩子，适合左右式：左侧竖排主标题，人物在右半边。"
    return "「型构图", "个人 IP 封面的稳健默认结构是「型构图。"


LLM_PROMPT_TEMPLATE = """你在为一条竖屏短视频写封面文案。只输出一个 JSON 对象，不要解释。

任务：从给定材料里选出一句真正适合印在封面上的钩子，并建议一种排版结构。

硬性规则：
1. 只选一个核心钩子，口语、具体。不要把内容摘要堆到封面上。
2. 不得编造材料里没有出现的数字、结果、身份或承诺。
3. 优先短主标题。只有在排版需要时才给副标题：叠压构图必须有副标题；「型构图和左右式排版可以有，但不是必须。
4. 如果材料本身能自然收成 4 个字/4 个 typographic units（连续英文或数字算 1 个 unit，例如 500），指出四角构图很合适。
5. 如果有一对清楚的主标题+更短副标题，指出叠压构图很合适。
6. 更长、可拆成「竖排+底栏」或「左竖右人」的句子，适合「型构图或左右式排版。
7. 若用户已经锁定封面文案，必须一字不改地使用，只允许折行或断字。
8. typographic unit 规则：空白只作为断行；连续 ASCII 字母或数字算 1 个 unit；其余每个字符（汉字、标点）算 1 个 unit。

四种布局：
- 四角构图：四个短单元放在四角（理想是 4 个汉字，一字一角）。
- 叠压构图：大主标题在人物图层下，短副标题在最上层压过躯干（不能压脸）。
- 「型构图：文案排成「/L 形（左侧竖排 + 底部横条），人物在右侧开口里。
- 左右式排版：画面对半，人物在右，主标题竖排在左，可选更小的竖排副标题。

请按这个 schema 输出：
{{
  "hook": "主标题原文",
  "subtitle": "副标题原文或 null",
  "suggested_layout": "四角构图 | 叠压构图 | 「型构图 | 左右式排版",
  "rationale": "一两句中文理由",
  "breaks": {{
    "四角构图": {{"units": ["左上", "右上", "左下", "右下"]}},
    "叠压构图": {{"title_lines": ["..."], "subtitle": "...或空"}},
    "「型构图": {{"vertical": "...", "bottom": "..."}},
    "左右式排版": {{"title": "...", "subtitle": "...或空"}}
  }}
}}

用户是否已锁定文案：{locked}
已锁定主标题：{locked_title}
已锁定副标题：{locked_subtitle}
用户已选布局（可空）：{layout}

主题/备注：
{topic}

逐字稿或相关信息：
{transcript}
"""


def build_prompt(
    transcript: str = "",
    topic: str = "",
    locked_title: Optional[str] = None,
    locked_subtitle: Optional[str] = None,
    chosen_layout: Optional[str] = None,
) -> str:
    return LLM_PROMPT_TEMPLATE.format(
        locked="是" if locked_title else "否",
        locked_title=locked_title or "（无）",
        locked_subtitle=locked_subtitle or "（无）",
        layout=chosen_layout or "（无）",
        topic=topic or "（无）",
        transcript=transcript or "（无）",
    )


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Extract cover hook copy from a transcript or format a locked title."
    )
    parser.add_argument("--transcript", default="", help="Verbatim transcript file or literal text. Use - for stdin.")
    parser.add_argument("--topic", default="", help="Topic notes, file path, or literal text.")
    parser.add_argument("--title", default=None, help="Locked cover title (use verbatim).")
    parser.add_argument("--subtitle", default=None, help="Locked cover subtitle (use verbatim).")
    parser.add_argument("--layout", default=None, help="Already-chosen layout keyword.")
    parser.add_argument("--output", default=None, help="Write JSON to this path instead of stdout.")
    parser.add_argument(
        "--print-prompt",
        action="store_true",
        help="Also print the LLM prompt the agent can run (no paid API is called).",
    )
    parser.add_argument(
        "--prompt-only",
        action="store_true",
        help="Print only the filled LLM prompt.",
    )
    args = parser.parse_args(argv)

    transcript = _read_maybe(args.transcript)
    topic = _read_maybe(args.topic)
    result = heuristic_extract(
        transcript=transcript,
        topic=topic,
        locked_title=args.title,
        locked_subtitle=args.subtitle,
        chosen_layout=args.layout,
    )
    result["llm_prompt_note"] = (
        "Do not call paid APIs from this script. If the heuristic is weak, "
        "run the prompt in llm_prompt (or --print-prompt) with the agent itself."
    )

    if args.prompt_only:
        sys.stdout.write(build_prompt(transcript, topic, args.title, args.subtitle, args.layout))
        return 0

    result["llm_prompt"] = build_prompt(transcript, topic, args.title, args.subtitle, args.layout)
    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        path = Path(args.output)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text + "\n", encoding="utf-8")
        print(path)
    else:
        sys.stdout.write(text + "\n")
    if args.print_prompt and args.output:
        sys.stdout.write("\n----- LLM PROMPT -----\n")
        sys.stdout.write(result["llm_prompt"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
