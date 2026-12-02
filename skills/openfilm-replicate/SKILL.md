---
name: openfilm-replicate
description: 实际分析用户提供的参考视频，将构图、节奏、运动和场景接力迁移到用户自己的视频；用户说像 OpenFilm 那条或按参考动效做时使用，不擅自复制原片内容。
---

# OpenFilm 本地接入

先看实际参考画面并记录可借鉴机制；按镜头需要继续调用 openfilm-motion-graphics 或配合 adan-web-broll 调用 openfilm-screen-demo。无法查看的部分标为未知。

首次使用读取 [阿蛋调用规则](../adan-broll/references/openfilm-motion-routing.md)（绝对路径 `C:/Users/Administrator/.codex/skills/adan-broll/references/openfilm-motion-routing.md`）。

本地调用规则及用户当次要求优先于下方官方执行器约定。默认迁移到现有 Remotion/剪映链路；仅实际选择 OpenFilm 执行器时才执行其 CLI 与 film.html 约定。保留原文于 [官方 SKILL 原文](references/upstream-SKILL.md)。

# Replicate a video

Remake a video the person admires, as close as they want it: the same film frame for frame, or its form (the parts,
the rhythm, the look, the way things move) carrying their own content. When their words do not say which, ask. Either
way it is made again in OpenFilm, so every part of it can be changed.

## What has to be true

- **The same moments.** Where the reference cuts, a word appears, something moves or a sound hits, the film does too,
  scaled when the lengths differ; for an exact copy, each frame matches the reference's frame at the same time. Compare
  the two at the same times with `npx openfilm look`, and report honestly, in numbers, how close it is.
- **Made again.** The reference stays in `references/` and is never a clip of the film: what the film shows is made
  anew, and the reference's own music, footage or voice go in only when the person asks for them.
- **Their version is theirs**: when they want their own content, every part carries their topic, product, words and
  material, and a part they have nothing for takes a job that fits their film. A template with new words in it is not
  done.
- **It holds up next to the reference**, as well made at every moment. Watch the whole film as a viewer would, and keep
  refining until it does.

## What you have

`references/` sits beside the film but not in it: `assets/` holds only what the film uses. Anything you can make
pictures, motion and sound with: the web platform and any library on it, renderers whose output becomes a clip, the
person's footage and photos, any font whose license allows it, images, video, music and voice from `npx openfilm get`,
your own built-in tools, and services the person has keys for. OpenFilm's own rules still hold: the picture at t
depends on t alone, a page has no sound, and what you render elsewhere enters as a clip under `assets/` with the script
that made it. Ask before downloading anything large onto the person's computer.

## With the person

What they ask for comes before anything here. The reference (a file, or a link you can download), how close they want
it, what their version is about and the material they have (footage, product shots, a logo, their voice), and where it
will be posted. Ask without holding up the work. When done, tell them in a few lines what was kept, what changed and
why, how close it is, and, if they will post it, which parts belong to someone else (footage, music, voice, faces, a
logo, words, typefaces).
