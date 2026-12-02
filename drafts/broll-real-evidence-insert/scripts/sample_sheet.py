# 候选 B-roll 抽帧核查表：每个文件均匀抽 6 帧，拼成一行，标注秒数。用法：python sample_sheet.py out.jpg a.MOV b.MOV ...
import sys, subprocess, json
from PIL import Image, ImageDraw
out, files = sys.argv[1], sys.argv[2:]; rows = []
for f in files:
    dur = float(json.loads(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'json', f], capture_output=True, text=True).stdout)['format']['duration'])
    ims = []
    for i in range(6):
        t = dur * (i + .5) / 6; p = subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(t), '-i', f, '-frames:v', '1', '-vf', 'scale=180:320', '-f', 'image2pipe', '-vcodec', 'png', '-'], capture_output=True).stdout
        im = Image.open(__import__('io').BytesIO(p)).convert('RGB'); ImageDraw.Draw(im).text((4, 4), f'{t:.1f}s', fill=(255, 255, 0)); ims.append(im)
    row = Image.new('RGB', (180 * 6, 340), (20, 20, 20)); [row.paste(im, (180 * i, 20)) for i, im in enumerate(ims)]
    ImageDraw.Draw(row).text((4, 2), f.split('\\')[-1].split('/')[-1] + f'  {dur:.1f}s', fill=(255, 255, 255)); rows.append(row)
sheet = Image.new('RGB', (1080, 340 * len(rows))); [sheet.paste(r, (0, 340 * i)) for i, r in enumerate(rows)]; sheet.save(out, quality=88)
