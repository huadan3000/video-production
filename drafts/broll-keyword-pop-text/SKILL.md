---
name: broll-keyword-pop-text
description: 口播视频的“重点字压字”——亮黄手写感粗字+黑描边+投影，4 帧弹入，放在头顶/手边，句首出现、切镜消失。用于给每个重点句打一个 2–6 字的视觉锚点。做剪映原生文字，不渲染。
---
# 重点字压字（模块1）

## 什么时候用
- 口播里每个**重点句**（观点、反转、结论、数字）给 1 个 2–6 字关键词；密度约每 3–5 秒一个，全片不超过句子数的 1/3。
- 不用在：已经有全屏 B-roll/动画盖住人的时段（除非是“替换原标签”的同一句）；和人后大字、对比金句同时段。
- 关键词必须是**她说出口的词**或其直接概括（“学得慢”“纯输入”），不能编造数字。

## 视觉规格（v8 实测参数）
| 项 | 值 |
|---|---|
| 字体 | 剪映内置「黄油体」(站酷庆科黄油体, OFL)；预览用 `ZCOOLQingKeHuangYou-Regular.ttf`。备选：庞门正道标题体 / 快乐体 |
| 颜色 | #F8EA0F（亮黄） |
| 描边 | #1A0B06，剪映描边宽度 40（≈ 字号像素的 6%，约字形高 8%） |
| 投影 | 黑，alpha .95，扩散 12，距离 5，角度 -45 |
| 字号 | 126 px = 剪映 21（字形高 ≈ 4.5%H；参考范围 3.5–4.7%H，数字可到 6%H） |
| 位置 | 头顶上方 y≈235（10–20%H），x 在 520–560 之间交替；或放手边 |
| 倾角 | -5…+5°，相邻两条正负交替（v8：-4,3,-3,3,-3,-4,3,-4,3,-3,3） |
| 入场 | 4 帧：scale 0.6 →(2帧) 1.08 →(4帧) 1.0；alpha 0→1 用 1 帧 |
| 出场 | **没有**；片段结束=下一个切点或句尾，跟镜头一起硬切掉 |
| 音效 | 每次弹入一个短 pop（`ui/pop.mp3`），峰值约 -19 dBFS（比 SFX 基准低 10 dB） |

## 时间规则
- 起点 = 该句第一个字的时间（可提前 0.1–0.5s），对齐到 30fps 帧。
- 终点 = 下一个 A-roll 切点 / 全屏插入开始 / 句尾，三者取最早。
- 和“推近”同帧出现效果最好（见 broll-punch-in-jumpcut）。

## 剪映里怎么做（pyJianYingDraft）
```python
seg = d.TextSegment(txt, d.Timerange(a_us, dur_us), font=d.FontType.黄油体,
      style=d.TextStyle(size=21, color=(248/255,234/255,15/255), align=1, auto_wrapping=False),
      clip_settings=d.ClipSettings(transform_x=(x-540)/540, transform_y=(960-235)/960, rotation=rot),
      border=d.TextBorder(color=(26/255,11/255,6/255), width=40),
      shadow=d.TextShadow(alpha=.95, color=(0,0,0), diffuse=12, distance=5, angle=-45))
for off, v in [(0,.6),(66667,1.08),(133333,1.0)]: seg.add_keyframe(d.KeyframeProperty.uniform_scale, off, v)
seg.add_keyframe(d.KeyframeProperty.alpha, 0, 0.0); seg.add_keyframe(d.KeyframeProperty.alpha, 33333, 1.0)
script.add_segment(seg, '50_M1_重点字压字_原生')   # 所有压字放一条轨，互不重叠
```
- 用内置 FontType 时**不要**在保存后把它的 font 改成本地路径（其它文字才需要 patch 字体路径）。
- 完整函数见 `scripts/pop_text.py`。

## QA 清单
- [ ] 每条都落在真实说出的词上（对照 ASR 字级时间，误差 ≤ 0.5s 提前、0 滞后）
- [ ] 不压脸：抽帧看头顶空间，推近后头顶会上移，必要时 y 再往上 20–40px
- [ ] 两条之间不重叠；切点处没有残留 1 帧
- [ ] 与主字幕（y≈1296）不撞，和人后大字/金句不同时
- [ ] 在剪映里打开确认「黄油体」已下载、描边宽度视觉 ≈ 字形高 8%（预览里描边换算只是估算）

## 调用的现有 skill
- `jianying-editor`（JyProject / pyJianYingDraft vendor）
- `adan-broll`（触发词、密度、不重复规则）
