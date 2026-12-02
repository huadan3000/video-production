"""Create a new screenshot-focus project after the target has been identified.

No network, overwrite, rendering, or Jianying mutations. Requires Pillow to read dimensions.
"""
import argparse
import json
import math
import os
from pathlib import Path
import shutil
import subprocess


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--image',required=True,type=Path)
    p.add_argument('--out',required=True,type=Path)
    p.add_argument('--target',required=True,type=float,nargs=4,metavar=('X','Y','WIDTH','HEIGHT'))
    p.add_argument('--near-side',choices=['auto','left','right','center'],default='auto')
    p.add_argument('--node-modules',type=Path)
    p.add_argument('--width',type=int,default=1080)
    p.add_argument('--height',type=int,default=1920)
    p.add_argument('--fps',type=int,default=30)
    p.add_argument('--seconds',type=float,default=8)
    p.add_argument('--label',default='网页透视圈重点')
    a=p.parse_args()
    if a.out.exists():
        p.error('Output already exists; choose a new project directory.')
    if a.image.suffix.lower() not in ('.png','.jpg','.jpeg','.webp') or not a.image.is_file():
        p.error('Use an existing PNG/JPEG/WebP screenshot.')
    from PIL import Image
    with Image.open(a.image) as im:
        sw,sh=im.size
    x,y,bw,bh=a.target
    if not all(math.isfinite(v) for v in a.target):
        p.error('Target coordinates must be finite.')
    if x<0 or y<0 or bw<=0 or bh<=0 or x+bw>sw or y+bh>sh:
        p.error(f'Target must stay inside the source image ({sw}x{sh}).')
    if a.width<=0 or a.height<=0 or a.fps<=0 or not math.isfinite(a.seconds) or a.seconds<2:
        p.error('Use positive canvas/FPS and at least 2 seconds; review the reading time.')
    mods=a.node_modules.resolve() if a.node_modules else None
    if mods and not (mods/'@remotion/cli/remotion-cli.js').is_file():
        p.error('node-modules does not contain the Remotion CLI.')
    side=a.near_side
    if side=='auto':
        center=(x+bw/2)/sw
        side='right' if center>.6 else 'left' if center<.4 else 'center'
    dest=a.out.resolve()
    template=Path(__file__).resolve().parents[1]/'assets/template'
    dest.parent.mkdir(parents=True,exist_ok=True)
    shutil.copytree(template,dest)
    (dest/'public').mkdir()
    (dest/'out').mkdir()
    name='page'+a.image.suffix.lower()
    shutil.copy2(a.image,dest/'public'/name)
    scene=dict(image=name,sourceWidth=sw,sourceHeight=sh,width=a.width,height=a.height,
        fps=a.fps,seconds=a.seconds,label=a.label,target=dict(x=x,y=y,width=bw,height=bh),
        nearSide=side,angle=25,zoomMultiplier=2.02,dimOpacity=.48,background='#f1e4cc',markColor='#b63022',arrow=True)
    (dest/'src/scene.json').write_text(json.dumps(scene,ensure_ascii=False,indent=2),encoding='utf-8')
    provenance=dict(source=str(a.image.resolve()),source_dimensions=[sw,sh],target=a.target,
        source_note='Verify target against narration/user answer; crop coordinates refer to this screenshot.')
    (dest/'source.json').write_text(json.dumps(provenance,ensure_ascii=False,indent=2),encoding='utf-8')
    deps={}
    for pkg in ['@remotion/cli','remotion','react','react-dom']:
        info=mods/pkg/'package.json' if mods else None
        deps[pkg]=json.loads(info.read_text(encoding='utf-8'))['version'] if info and info.is_file() else ('18.3.1' if pkg.startswith('react') else '4.0.529')
    package=dict(name='adan-web-broll-project',private=True,type='module',dependencies=deps,
        scripts=dict(render='remotion render src/index.tsx WebBroll out/page-focus.mp4 --gl=angle --concurrency=2 --crf=17',studio='remotion studio src/index.tsx'))
    (dest/'package.json').write_text(json.dumps(package,indent=2),encoding='utf-8')
    if mods:
        if os.name=='nt':
            # Native PowerShell argument array avoids shell-built mklink commands.
            # Use a script file so paths remain literal arguments on Windows.
            script=dest/'link-dependencies.ps1'
            script.write_text('param([string]$Link,[string]$Target)\nNew-Item -ItemType Junction -Path $Link -Target $Target | Out-Null\n',encoding='utf-8')
            shell=shutil.which('pwsh') or shutil.which('powershell')
            if not shell:
                raise RuntimeError('PowerShell unavailable; link dependencies manually with a native directory junction.')
            subprocess.run([shell,'-NoProfile','-File',str(script),'-Link',str(dest/'node_modules'),'-Target',str(mods)],check=True)
        else:
            (dest/'node_modules').symlink_to(mods,target_is_directory=True)
    print(json.dumps(dict(project=str(dest),source_size=[sw,sh],target=scene['target'],near_side=side),ensure_ascii=False))


if __name__=='__main__':
    main()
