---
name: broll-punch-in-jumpcut
description: 口播跳切推近——在重点句第一个字处把 A-roll 片段切开，后半段直接放大 12–18%（并补偿位置让脸保持在原处），制造“镜头推近”的跳切节奏。剪映原生片段缩放，可随时改。
---
# 口播跳切推近（模块5）

## 什么时候用
- 每个重点句的第一个字（和重点字压字同帧最好）；也可以放在本来就有切点的句首（切点处直接给更紧的景别）。
- 全片 5–8 处；两次推近之间至少隔一个正常景别的句子，否则就变成一直在动（用户明确不要“一直在转场”）。
- 不要在：需要保持与旧版完全一致的段落底下（如 v4 聊天截图 Feedback 段）；有人物抠像/人后大字的段（那里用关键帧推近，见 broll-person-behind-text）。

## 参数
| 项 | 值 |
|---|---|
| 放大倍数 | 1.10–1.25（参考 10–25%）；v8 用 1.12 / 1.15 / 1.18（收尾最大） |
| 中心补偿 | 剪映绕画面中心缩放；要让脸（y≈FACE_Y）不动：向下移 `dy = (s-1)*(960-FACE_Y)` px → `transform_y = -dy/960`。v8 FACE_Y=600：1.15 → transform_y=-0.0563 |
| 覆盖检查 | 放大后上沿 `960 - s*960 + dy ≤ 0`、下沿 `960 + s*960 + dy ≥ 1920`，否则露黑边 |
| 持续 | 从切点到该 A-roll 片段结束 / 下一个全屏插入；在被插入画面盖住的地方恢复 1.0 不会被看到 |
| 画质 | 1080p 源放大 15% ≈ 有效 940×1670，略软；>1.2 要在说明里提示 |

## 剪映里怎么做
```python
cuts = sorted({x for z in PUNCH for x in (z['start'], z['end'])})
for c in clips:                                    # 每个 A-roll 片段在推近点切开
    pts = [c['start']] + [x for x in cuts if c['start'] < x < c['end']] + [c['end']]
    for a, b in zip(pts, pts[1:]):
        seg = p.add_clip(c['source'], source_start=us(c['source_start']) + us(a - c['start']), duration=us(b - a), target_start=us(a), track_name='01_口播主视频')
        z = next((z for z in PUNCH if z['start'] <= a < z['end']), None)
        if z: seg.clip_settings = d.ClipSettings(scale_x=z['s'], scale_y=z['s'], transform_y=-(z['s']-1)*(960-FACE_Y)/960)
```
- 时间全部对齐到帧（`round(t*30)/30`），源起点 = 原 source_start + 偏移，保证切开后声音画面连续（同一源，无跳帧）。
- 口播音量在每个子片段上都要设（v8：+15dB → volume = 10**(15/20)）。

## QA 清单
- [ ] 切点前后同源连续（读回 draft：相邻子片段 source_start 差 = 时间差）
- [ ] 没有黑边；脸的位置前后基本不跳（抽切点前后各 1 帧对比）
- [ ] 推近次数不过密；与压字同帧
- [ ] 读回 `clip.scale` / `clip.transform.y` 与设计一致（v8 verify_v8_project.py）

## 调用的现有 skill
- `jianying-editor`；`cinematic-camera`（景别节奏，可选）
