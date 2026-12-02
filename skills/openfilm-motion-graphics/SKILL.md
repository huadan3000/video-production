---
name: openfilm-motion-graphics
description: 为阿蛋制作非实拍说明动效、图标入场、流程与概念转变，借鉴 OpenFilm 官方 MG 方法并接入现有 Remotion/剪映流程；真实软件录屏走 openfilm-screen-demo，有明确参考片时先用 openfilm-replicate。
---

# OpenFilm 本地接入

新增非实拍说明动效默认由 adan-broll 调用本 Skill。按当前语义设计图形、物件转变及口播触发，不把官方短指令当成完整动画模板。

首次使用读取 [阿蛋调用规则](../adan-broll/references/openfilm-motion-routing.md)（绝对路径 `C:/Users/Administrator/.codex/skills/adan-broll/references/openfilm-motion-routing.md`）。

本地调用规则及用户当次要求优先于下方官方执行器约定。默认迁移到现有 Remotion/剪映链路；仅实际选择 OpenFilm 执行器时才执行其 CLI 与 film.html 约定。保留原文于 [官方 SKILL 原文](references/upstream-SKILL.md)。

# Motion graphics

Make the piece a top motion studio would put in its reel: an idea for this subject, designed and moved with intent,
that makes people understand it or want it. Surprise us; the expected version is not the goal.

## What has to be true

- **It belongs to this subject.** The idea, the pictures and the motion come from what it is about; nothing in it could
  be moved into another company's film.
- **The person's facts and brand.** Every number, name, quote and claim as they gave it, none made up; a chart's shapes
  match its values, with units and where the data comes from; when there is a voice, the picture shows what it says as
  it says it. Their logo, colors and type are used as given, never redrawn.
- **It holds up next to the best motion work you know.** Watch the whole film as a viewer would, and keep refining until
  it does.
- **It stays editable**: the person can change any word or number later.

## What you have

Anything you can make pictures and motion with: the web platform and any library on it, Blender or any renderer whose
output becomes a clip, the person's footage, photos and data, any font whose license allows it, images, video, music and
sound from `npx openfilm get`, your own built-in tools, and services the person has keys for. OpenFilm's own rules
still hold: the picture at t depends on t alone, a page has no sound, and what you render elsewhere enters as a clip
under `assets/` with the script that made it. Ask before downloading anything large onto the person's computer.

## With the person

What they ask for comes before anything here. What it is about, who it is for, where it will be shown, and their
material: a logo, colors, product shots, data, a script. Ask without holding up the work. When done, tell them in a few
lines the idea and why it fits, where every number came from, and what of theirs would make it better.
