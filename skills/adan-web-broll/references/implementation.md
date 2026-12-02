# 制作入口与已确认基准

已确认样片：`F:/个人IP号素材库/动效测试/20261020_网页重点透视_v2/out/网页右侧透视圈重点_v2.mp4`。用户在看过后明确要求以后采用，重点未知先询问。

`assets/approved-focus-v2.tsx` 保存当时实际渲染的参考实现，仅供校准动作感；其中 764×768、特定圈路径、右侧第2条内容与帧号属于该样片，不是通用坐标。局限和已做检查见 [当次独立审查](approved-review.md)。这是对本次试样的技术检查，不能代替新素材质检。

## 创建可重渲染工程

在重点已确认并已看过图后运行：

```text
python <skill>/scripts/create_project.py --image <真实截图> --out <新工程目录> --target 438 210 268 57 --near-side right --node-modules <现有Remotion工程/node_modules>
```

`--target` 是实际源图像素的 x y width height。示例值只对应已确认样片。源图尺寸由脚本读取，不能把示例坐标套到新图片。脚本需要 Pillow；Remotion 工程需要 Node、React、React DOM 和同版本的 Remotion CLI。可通过桌面 `load_workspace_dependencies` 查 Python/Node 运行时，优先复用已安装依赖；脚本不隐式联网安装。

脚本会复制素材和模板、生成 `src/scene.json` 与 `src/workbench.ts`，可选创建依赖目录链接；不覆盖已有目录，不动剪映。Windows 使用目录 junction，不使用需要额外权限的 symlink。依赖路径不存在或不包含 Remotion CLI 会直接报错。

```text
node <工程>/node_modules/@remotion/cli/remotion-cli.js render <工程>/src/index.tsx WebBroll <工程>/out/网页重点动效.mp4 --public-dir <工程>/public --gl=angle --concurrency=2 --crf=17
```

先渲关键帧调整 `scene.json`：重点位置、透视角度、靠近侧、终点倍率、阅读停留和配色。模板的倍率有保守的宽高适配，仍必须检查实际透视后的目标是否安全。模板默认 8 秒、1080×1920、30fps，按当条口播改，不要求用户学代码。长网页先选符合语义的可读截图区段并记录原坐标；视频素材应替换为 Remotion 视频层并核实时间区间，不能用一帧静态图冒充操作演示。

`src/workbench.ts` 可用于已有 video-shotcraft 工作台可视化接入。本机已有工作台在 `F:/个人IP号素材库/动效测试/shotcraft本地工作台/workbench`，含 Windows junction 与路径分隔符适配；切换工程时核对当前用户操作，保留已有项目，不覆盖它。工作台不可用不妨碍直接渲染与交付源码，不把首次配置任务交给用户。

## 关键实现

相机参考已安装 `video-shotcraft/assets/lib/PageCam.tsx` 的 CSS zoom 与焦点旋转枢轴；圈采用 SVG pathLength/strokeDashoffset 连续描画，时机参考 `marker-underline-title` 的落定后标注。这里是组合后的网页重点处理，不声称完整复刻某张 Gallery 卡。

截图与所有标记共用页面父级的变换；蒙版聚焦孔、圈和箭头从同一 target 框派生。相机保持确定性与连续缓动，不随机抖动。需要阅读的末段静止，不用持续旋转迫使观众追字。

## 验收要点

1. 内容：真实页面、真实值、对应口播，重点未知已询问并收到答案。
2. 绑定：圈完后再轻移或旋转，检查圈/箭头与文字相对位置不变。
3. 可读性：按最终视频像素与手机尺寸检查，圈线不碰字，左右上下不裁掉重点；原图低清时重截，不用锐化掩盖。
4. 视频：检查正常速度运动、黑段、闪帧、停留和整段时长；没有实际播放能力就如实记未核验，不能写“已通看”。
5. 接入：新工程按固定轨序放置网页动效，原截图/录屏与主口播独立，源码保留。需要独立终检时按现有动效工具的适用要求执行。
