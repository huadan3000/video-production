# 封面四构（cover-four-layouts）

这是一份可复用的 skill：用一张人物照片，按四种竖屏封面结构自动抠图并排版。若同时提供逐字稿或主题，也可以先抽出封面该放的那一句钩子。未提供文案时，使用各布局教程原封面的默认字样。

四种结构来自公开演示过的封面排版方法。本仓库只保留可复用的规则、示意图和脚本，**不包含、也不再分发源视频或其中的画面、讲师照片**。示例图用合成人物，示例字用教程原封面那几句，不用真实人脸，也不用某一次具体成片的文案。

默认成品是 **1086×1448（3:4）不透明 PNG**，另外会写一张宽 270px 的缩略图检查图，以及旁边一份简短的 `制作记录.md`。已有文件不会被覆盖，只会追加 `_v2`、`_v3` 这样的版本后缀。不要覆盖调用方视频素材目录里已有的封面。

## 四种排版

1. **四角构图** — 人物拉大居中，标题分成四个短单元放在四角。默认字样：`四` / `角` / `构` / `图`。
2. **叠压构图** — 大主标题放在人物图层下面（字形下部可钻进头/肩后方，且每个字至少约 70% 露出），短副标题叠在最上面、压在躯干上。默认字样：`叠压构图` + `叠压构图技巧`。
3. **「型构图** — 文案排成「 / L 形（左边竖排 + 底部横栏），人物填满右侧开口。默认字样：竖排 `「型构图`，底栏 `结构法`。
4. **左右式排版** — 画面 50/50，人物贴满右半边，主标题在左竖排，必要时再加一列较小的竖排副标题。默认字样：`左右式排版` + `结构技巧方法`。

若调用方已锁定文案，按锁定原文排版，一字不改，只按 typographic unit 折行。

灰块示意图见 `assets/`。完整拆字规则、安全区和图层顺序见 `references/layouts.md`。字效、字号和几何锁定值见 `references/locked-params.md`。钩子写法见 `references/hook-writing.md`。助手应按 `SKILL.md` 的流程走，并优先跑脚本，而不是凭眼力摆字。

## 输入

- 必须：人物照片
- 必须：布局关键词（若只有逐字稿/主题，可先由脚本建议一种布局）
- 文案：调用方锁定的标题（一字不改，只折行）；或逐字稿 / 主题（先提取再排版）；或都不给（使用该布局的教程原封面默认字样）

人物不美颜、不调色、不改亮度，位图只缩小不放大（仅允许 1.5% 铺满误差）。发布用的是 3:4 封面本身；可选 Polaroid 白框默认关闭，且不要加教程里的红序号、底部红条或框上的英文手写句。

## 字效（必须按此，不要混用描边）

- 黄字 `#FEDD00`，白字 `#FFFFFF`。
- **纯右下硬阴影，不是一圈均匀黑描边。** 上边和左边是填充色直接贴背景；黑色是同一字形向右下平移垫底。阴影 `#000000`、不透明、零模糊。
- 偏移：`ox = oy = max(2, round(font_size * 0.047))`。
- 禁止再用 PIL `stroke_width` 给标题做均匀描边。
- 人物白边是 **32px 均匀白描边**，不是阴影；白边外不加人物投影。

## 脚本用法

在本目录下运行（需要 Python 3 和 Pillow；抠图需要本机已安装的免费 rembg，优先 `birefnet-portrait`）：

```bash
python scripts/cutout.py --image PHOTO.png

python scripts/extract_hook.py --transcript talk.txt --topic "主题备注"
python scripts/extract_hook.py --title "四角构图" --layout 四角构图
python scripts/extract_hook.py --layout 叠压构图

python scripts/render_cover.py --image PHOTO.png --layout 四角构图 --title 四角构图 --output out.png
python scripts/render_cover.py --image PHOTO.png --layout 叠压构图 --title 叠压构图 --subtitle 叠压构图技巧 --output out.png
python scripts/render_cover.py --image PHOTO.png --layout 「型构图 --title 「型构图 --subtitle 结构法 --output out.png
python scripts/render_cover.py --image PHOTO.png --layout 左右式排版 --title 左右式排版 --subtitle 结构技巧方法 --output out.png
```

省略 `--title` 时，`render_cover.py` 会填入该布局的教程原封面默认字样。若调用方已锁定文案，把 `--title` / `--subtitle` 换成原文。

字体按这个顺序查找：本仓库 `fonts/` 里默认附带的无界黑（Unbounded Sans，SIL OFL 1.1，许可见 `fonts/OFL.txt`）、调用方本地的优设标题黑（若有授权副本）、Source Han Sans / Noto Sans CJK Black、思源黑体 Black、微软雅黑粗、新青年体、系统 Noto Sans CJK、DejaVu。也可以把其他字体放进 `fonts/`，或设置 `COVER_FONTS_DIR` / `COVER_FONT`。

`examples/` 里是几何和字效冒烟测试（合成的剪影人 + 教程原封面字样），用来核对四种结构和硬阴影是否排对。
