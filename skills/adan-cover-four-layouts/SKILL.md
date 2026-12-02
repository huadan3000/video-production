---
name: adan-cover-four-layouts
description: Use when making a 3:4 short-video cover from a person photo in one of 四角构图, 叠压构图, 「型构图, or 左右式排版, or when a transcript or topic must be turned into cover copy and then composed.
---

# Four cover layouts

从一张人物照片做出竖屏短视频封面（默认 1086×1448、3:4、不透明 PNG）。四种结构是：四角构图、叠压构图、「型构图、左右式排版。有脚本就跑脚本，不要凭眼力摆字。

详细几何、字效和拆字规则见 [references/layouts.md](references/layouts.md) 与 [references/locked-params.md](references/locked-params.md)。钩子写法见 [references/hook-writing.md](references/hook-writing.md)。灰块示意图在 `assets/diagram-*.png`。`examples/` 用合成人物和教程原封面字样做冒烟示例，不用真实照片，也不用调用方自己的文案。

## Inputs

必须：

- 一张人物照片
- 布局关键词：`四角构图` / `四角` / `sijiao`，`叠压构图` / `叠压` / `dieya`，`「型构图` / `型构图` / `L型` / `结构法` / `xingxing`，`左右式排版` / `左右式` / `左右` / `zuoyou`

文案按下面的决策树处理。可选：

- 现成抠图蒙版（`--mask`）
- 视频逐字稿 / 主题备注（用来提取钩子；未指定布局时也可建议一种）
- `--polaroid`（默认关）。发布尺寸仍是 3:4 封面本身，不要在框上写英文手写句，也不要加教程用的红序号或底部红条

## Decision tree

1. **已选定布局，且调用方给了锁定文案** → 一字不改，只允许按 typographic unit 折行或断字。进入第 5 步。
2. **已选定布局，但没有给文案** → 使用该布局教程原封面的默认字样（见下表），不要拿调用方以前的视频文案去顶替。进入第 5 步。
3. **文案未锁定，但有逐字稿或主题** → 运行 `scripts/extract_hook.py`。采用输出里的 `hook` / `subtitle` / `suggested_layout`（若启发式不够好，用同一次输出里的 `llm_prompt` 自己推一遍，不要调用付费 API）。不要编造材料里没有的数字或结果。不要把内容摘要堆上封面。
4. **仍未选定布局** → 用建议布局：4 个 unit 且无副标题走四角；有主副标题对走叠压；更长的句子走「型（或左右式）。
5. **抠图** → 运行 `scripts/cutout.py`（或让 `render_cover.py` 自动调用）。优先 rembg `birefnet-portrait`，不可用时再退回 rembg 默认模型。蒙版缓存在源图旁或 `--work-dir`。
6. **合成** → 运行 `scripts/render_cover.py`，传入照片、布局，以及锁定文案或教程默认字样。省略 `--title` 时，脚本会自动填入该布局的教程原封面字样。
7. **验收** → 打开脚本写出的 270px 宽缩略图，按下面的 QA 清单逐项看。成品、缩略图、制作记录都不要覆盖已有文件；重名时加 `_v2`、`_v3` 这样的后缀。

### 教程原封面默认字样

未提供文案时使用。这些字来自教程四种封面本身，不是调用方的钩子。

| 布局 | 主标题 | 副标题 |
|---|---|---|
| 四角构图 | 四角构图（一字一角：`四` / `角` / `构` / `图`） | （无） |
| 叠压构图 | 叠压构图 | 叠压构图技巧 |
| 「型构图 | 「型构图（左侧竖排） | 结构法（底栏） |
| 左右式排版 | 左右式排版（左侧竖排） | 结构技巧方法（旁注竖排） |

若调用方已锁定文案，必须按锁定原文排版，不要改回上表。

## 抠图

```bash
python scripts/cutout.py --image PHOTO.png
python scripts/cutout.py --image PHOTO.png --output work/mask.png --model birefnet-portrait
```

规则：

- 人物做成贴纸层：在 1086×1448 上用 **32px 均匀白描边**，白边外不加人物投影。
- 不美颜、不涂改五官、不给人物调色或改亮度。只缩小，不放大人物位图（仅允许 1.5% 铺满误差）。
- 四角、叠压：背景是铺满画布的原片，抠图与背景对齐，套在同一个主体上。近景头顶贴顶时，允许把原片+贴纸整体下移，露出源图上方墙面，给标题留出发顶空间。
- 「型、左右式：人物贴满右侧开口 / 右半边，只缩不放，允许裁切。文字一侧的背景可压暗或虚化，并用蒙版去掉背景里的原位人脸，避免出现第二张模糊脸。仍不改人物颜色。

## 四种结构（摘要）

完整规则在 [references/layouts.md](references/layouts.md)，锁定尺寸在 [references/locked-params.md](references/locked-params.md)。

1. **四角构图**：人物拉大居中，四个短单元放在四角。理想是 4 个汉字，一字一角（默认：`四` / `角` / `构` / `图`）。不是 4 个 unit 时均分到 TL / TR / BL / BR，不改写。单字角视觉高度约 16%H。
2. **叠压构图**：背景 → 大号主标题（在人物图层下，字形下部可钻进头/肩后方，但每个字至少约 70% 面积露出）→ 人物贴纸 → 副标题（最上层，横压躯干，不压脸）。需要主标题 + 更短副标题。默认：`叠压构图` + `叠压构图技巧`。
3. **「型构图**：文案排成「 / L 形（左侧竖排 + 底部横栏），人物填满右侧开口。有副标题时，竖排=主标题，底栏=副标题。默认：竖排 `「型构图`，底栏 `结构法`。
4. **左右式排版**：画面 50/50，人物贴满右半边，主标题在左竖排，可选更小的竖排副标题排在主标题中下部右侧、仍在左半。默认：`左右式排版` + `结构技巧方法`。

## 钩子提取

```bash
python scripts/extract_hook.py --transcript talk.txt --topic "主题备注"
python scripts/extract_hook.py --title "四角构图" --layout 四角构图
python scripts/extract_hook.py --layout 叠压构图
python scripts/extract_hook.py --transcript talk.txt --print-prompt
```

只选一个核心钩子，口语、具体。不编造。副标题可空。未提供文案或逐字稿时，输出该布局的教程原封面默认字样。输出 JSON 含 `hook`、`subtitle`、`suggested_layout`、`rationale`，以及四种布局的折行方案。详见 [references/hook-writing.md](references/hook-writing.md)。

## 字体与字形

主标题黄字 **`#FEDD00`**，副标题白字 **`#FFFFFF`**。黄字和白字是同一套字效：

- **纯右下硬阴影，不是一圈均匀描边。** 字形的上边和左边是填充色直接贴背景（只有抗锯齿）；黑色是同一字形复制后向右下平移垫底。
- 阴影色 `#000000`，不透明，**零模糊**。
- 偏移：`ox = oy = max(2, round(font_size * 0.047))`。典型大标题约 15px。
- **禁止**再用 PIL `stroke_width` 给标题做一圈均匀黑描边。

要非常粗的无衬线/标题黑体，按下面顺序找（找到就用，脚本会自动搜 `fonts/` 和常见目录）：

1. 无界黑（Unbounded Sans，本仓库 `fonts/UnboundedSans.ttf` 默认附带，SIL OFL 1.1）
2. 优设标题黑（YouSheBiaoTiHei，仅当调用方本地已有授权副本时）
3. Source Han Sans / Noto Sans CJK Black（如 NotoSansSC-Black）
4. 思源黑体 Black
5. 微软雅黑粗（msyhbd.ttc）
6. 新青年体
7. Noto Sans CJK（Bold / 系统字体）
8. DejaVu（最后兜底，中文会缺字）

也可把其他字体放到 `fonts/`，或设置 `COVER_FONTS_DIR` / `COVER_FONT`。本仓库附带的无界黑按 SIL OFL 1.1 再分发，许可见 `fonts/OFL.txt`。其他商业字体请自行提供已获授权的副本，本 skill 不授予它们的再分发许可。缺字时脚本会向后备字体回退，仍然不得改写文案。

## 安全区与人物

- 安全区：左右 ≥8%，上下 ≥7%。文字（含硬阴影）必须落在区内。
- 不得压脸（发际线到下巴）。叠压的副标题可以压躯干。叠压的主标题在人物后面，被头肩挡住下部是设计，但每个字上部至少约 70% 必须可辨，不算可以遮死。
- 人物缩放系数必须 ≤ 约 1.0（允许 1.5% 以内的铺满误差，避免 1080 宽的图在 1086 画布上留缝）。
- 不要输出教程装饰：红序号、底部红条、Polaroid 英文手写句。

## 合成命令

未给 `--title` 时，使用上表的教程原封面字样。下面的命令把默认字样写出来，方便对照：

```bash
python scripts/render_cover.py --image PHOTO.png --layout 四角构图 --title 四角构图 --output out.png
python scripts/render_cover.py --image PHOTO.png --layout 叠压构图 --title 叠压构图 --subtitle 叠压构图技巧 --output out.png
python scripts/render_cover.py --image PHOTO.png --layout 「型构图 --title 「型构图 --subtitle 结构法 --output out.png
python scripts/render_cover.py --image PHOTO.png --layout 左右式排版 --title 左右式排版 --subtitle 结构技巧方法 --output out.png
```

常用参数：`--subtitle`、`--mask`、`--polaroid`（默认关）、`--work-dir`、`--font`。若调用方已锁定文案，把 `--title` / `--subtitle` 换成那一句原文，不要改字。

每次成功出图还会在成品旁边写下：

- `<stem>_缩略图检查_270px.png`
- `<stem>_制作记录.md`

若目标文件已存在，自动改为 `_v2`、`_v3` 等，不覆盖旧版。不要覆盖调用方视频素材目录里已有的封面文件。

## QA checklist

出图后用 270px 缩略图和全分辨率各看一遍：

- [ ] 缩略图里每个字都能一眼读清
- [ ] 字形与锁定文案（或确认使用的教程默认字样）完全一致，没有多字、少字、改写
- [ ] 字效是右下硬阴影：上边/左边是填充色直接贴背景，不是一圈均匀黑描边；阴影无模糊
- [ ] 黄字为 `#FEDD00`，白字为 `#FFFFFF`
- [ ] 人物白边是约 32px 的均匀白描边，白边外没有软投影
- [ ] 文字在安全区内，没有压脸（叠压副标题只压躯干；叠压主标题至少约 70% 露出）
- [ ] 叠压的图层顺序正确：主标题在人物后面，副标题在最前
- [ ] 四角、「型、左右的结构能一眼看出
- [ ] 人物只缩小、未放大（1.5% 铺满误差以内）；未美颜、未调色
- [ ] 没有教程装饰（红序号、底部红条、Polaroid 英文），没有额外广告语
- [ ] 成品是 1086×1448 不透明 PNG；旧文件仍在

有一项不过，就改参数重出一版（新文件名），不要在成品上手工涂改。
