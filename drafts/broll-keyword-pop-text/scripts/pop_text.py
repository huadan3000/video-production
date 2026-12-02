# 重点字压字：生成 design 元素 + 写入剪映（pyJianYingDraft）。v8《学习》build_v8_project.py 的精简版。
YEL = (248/255, 234/255, 15/255); INK = (26/255, 11/255, 6/255)
def f30(t): return round(round(t * 30) / 30, 4)
def pop_element(i, start, end, text, x=540, y=235, rot=0.0, px=126):
    t0 = f30(start)
    return dict(id=f'压字{i:02d}_{text}', text=text, start=t0, end=f30(end), x=x, y=y, rot=rot, px=px, size=round(px / 6.0, 2),
                kfs=[('scale', t0, .6), ('scale', t0 + 2/30, 1.08), ('scale', t0 + 4/30, 1.0), ('alpha', t0, 0.0), ('alpha', t0 + 1/30, 1.0)])
def add_to_draft(d, script, e, track):
    a = round(e['start'] * 1e6); b = round(e['end'] * 1e6)
    seg = d.TextSegment(e['text'], d.Timerange(a, b - a), font=d.FontType.黄油体,
        style=d.TextStyle(size=e['size'], color=YEL, align=1, auto_wrapping=False),
        clip_settings=d.ClipSettings(transform_x=(e['x'] - 540) / 540, transform_y=(960 - e['y']) / 960, rotation=e['rot']),
        border=d.TextBorder(color=INK, width=40), shadow=d.TextShadow(alpha=.95, color=(0, 0, 0), diffuse=12, distance=5, angle=-45))
    P = {'scale': d.KeyframeProperty.uniform_scale, 'alpha': d.KeyframeProperty.alpha}
    for prop, t, v in e['kfs']: seg.add_keyframe(P[prop], max(0, round((t - e['start']) * 1e6)), v)
    script.add_segment(seg, track); return seg
