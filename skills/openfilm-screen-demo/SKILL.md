---
name: openfilm-screen-demo
description: 包装真实软件或网页录屏，让镜头跟随操作、突出重点并留阅读停留；阿蛋视频中与 adan-web-broll 配合使用，保留真实控件，不用假界面冒充操作。
---

# OpenFilm 本地接入

阿蛋网页/软件截图录屏继续由 adan-web-broll 负责重点判断、透视圈注与询问，本 Skill 提供真实操作演示和镜头接管方法。实拍电脑仍属于实拍。

首次使用读取 [阿蛋调用规则](../adan-broll/references/openfilm-motion-routing.md)（绝对路径 `C:/Users/Administrator/.codex/skills/adan-broll/references/openfilm-motion-routing.md`）。

本地调用规则及用户当次要求优先于下方官方执行器约定。默认迁移到现有 Remotion/剪映链路；仅实际选择 OpenFilm 执行器时才执行其 CLI 与 film.html 约定。保留原文于 [官方 SKILL 原文](references/upstream-SKILL.md)。

# Screen demo

Make the demo that shows this product at its best and is effortless to follow: the viewer always knows where to look,
sees each step land, never waits, and could do the same in the product today.

## What has to be true

- **The real product.** Its own screens, actions and results, from the person's recording or captured from the live
  product; never a redrawn interface or a result that did not happen. Where it must be simpler, crop and zoom into the
  real thing.
- **Clear where to look**, at the size it will be watched: the action, its text and its result readable on that
  screen, a phone too when the demo is vertical.
- **Nothing private in any frame**: keys, tokens, passwords, emails, names, customer data, notifications, other tabs
  and bookmarks are hidden, or that part is recorded again.
- **Honest time.** Waiting can go; where speed is what the product sells, the real time stays or the speed-up is shown.
- **It holds up next to the best product demos you know.** Watch the whole film as a viewer would, and keep refining
  until it does.

## What you have

The recording, cut by its in and out points and sped up with `speed`, never re-encoded; a page can also play it,
silent, with its time set from t, so the picture can move over it. OpenFilm's own headless browser captures the live
product with nothing to install: `npx openfilm capture --help`. A voice from `npx openfilm get tts`,
music and sound from `get`, your own built-in tools, services the person has keys for, and anything you can make
pictures and motion with.

## With the person

What they ask for comes before anything here. The recording or the product (its address, and an account to show it
with), who the demo is for, and the one thing it must show. Ask without holding up the work. When done, tell them in a
few lines what it shows, what you sped up or left out, and what you hid.
