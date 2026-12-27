---
name: hub-video-code
description: Code-to-video, motion graphics, explainers, Remotion, Manim, HyperFrames, HTML/CSS animation, prompt-to-video. Use for programmable or generated video. Not for editing existing footage (hub-video-edit) or 3D asset scenes (hub-video-3d).
version: 1.0.0
---

# Code-to-video and motion graphics

## Use when
The user wants an explainer video, animated charts, or video generated from Remotion, code, HTML, prompts, or slides.

## Do not use for
Editing existing footage, repacking long videos, or building 3D asset scenes.

## How to route
MANDATORY TWO-HOP RULE: This hub is a router, never the skill itself — do NOT act from the trigger summary alone; immediately read_file the matched leaf SKILL.md in the same turn (or run `kb skill <keyword>`). Open one leaf skill at a time. If a task genuinely spans two domains (for example DOCX -> PDF plus Excel cleanup), open the matching leaves in sequence, not in parallel. Resolve vault root in this order: (1) env YH_KB_SKILLS; (2) the path in vault-root.txt next to this SKILL.md (written by the hub installer); (3) if neither exists, ask the user for the AgentSkillsVault path. Read the leaf SKILL.md at <vault-root>/<vault path>. If it is missing, stop and report the missing path instead of guessing.

Leaf count: 16

| Leaf skill | Vault path | Trigger |
|---|---|---|
| <code>ai-video-production</code> | <code>SKILL/video/tier2/ai-video-production/SKILL.md</code> | 什么时候调：要"做视频/短片/宣传片/教程视频/动效片"，或要给 AI 视频生成模型写提示词、 要选程序化视频技术路线（Remotion / HyperFrames / 纯 Canvas-WebGL |
| <code>anidoodle</code> | <code>SKILL/video/tier1/anidoodle/SKILL.md</code> | Code-drawn stills, drawing timelapses, films, explainers and interactive web animations in 32 styles |
| <code>guizang-product-video-skill</code> | <code>SKILL/video/tier1/guizang-product-video-skill/SKILL.md</code> | 制作代码驱动的软件产品宣传片和版本更新片（product promo、release notes video、changelog promo）。从真实功能和产品设计出发定方向，用真实组件、GSAP/T |
| <code>h3-seedance-prompt-library</code> | <code>SKILL/video/tier0/h3-seedance-prompt-library/SKILL.md</code> | Modular prompt library for MiniMax H3 (海螺 03 / Hailuo 03) and Seedance 2.5, plus a translator agent |
| <code>hyperframes-video-director</code> | <code>SKILL/video/tier2/hyperframes-video-director/SKILL.md</code> | 用 HyperFrames 做视频时的导演层：先判断项目状态（回答/局部操作/恢复/新建），再选交付物路线与 flow/storyboard/mode，产出 BRIEF.md 与项目卡，并按「每步都有 |
| <code>lemo-opuscar</code> | <code>SKILL/video/tier3/lemo-opuscar/SKILL.md</code> | Direct and produce a short film made entirely in code, in one of the styles of the Lemo-Opuscar libr |
| <code>manim-video</code> | <code>SKILL/video/tier0/manim-video/SKILL.md</code> | Production pipeline for mathematical and technical animations using Manim Community Edition. |
| <code>motion-showreel</code> | <code>SKILL/video/tier0/motion-showreel/SKILL.md</code> | 用代码制作图形、文字或界面动画视频，输出 MP4 和可编辑源码，最长 20 分钟。适用于动效作品集、产品片、UI 动效、动态排版、Logo 片头、生成艺术与讲解视频；支持独立选择 BGM/音效来源、用 |
| <code>optimize-web-animations</code> | <code>SKILL/video/tier1/optimize-web-animations/SKILL.md</code> | Profile, audit, and optimize frontend page performance with emphasis on animation work, memory-leak |
| <code>opus-video-prompts</code> | <code>SKILL/video/tier3/opus-video-prompts/SKILL.md</code> | Ready-made prompts for "code-rendered video" work (Opus 5.5 用代码拍视频) — 18 battle-tested prompts cover |
| <code>remotion-captions</code> | <code>SKILL/video/tier3/remotion-captions/SKILL.md</code> | Transcribing, displaying and animating captions |
| <code>remotion-interactivity</code> | <code>SKILL/video/tier2/remotion-interactivity/SKILL.md</code> | Structure Remotion markup for interactivity |
| <code>remotion-markup</code> | <code>SKILL/video/tier1/remotion-markup/SKILL.md</code> | Content, animation and effects best practices |
| <code>remotion-video-engineering-distilled</code> | <code>SKILL/video/tier3/remotion-video-engineering-distilled/SKILL.md</code> | Remotion 视频工程技能应在使用 React 制作视频、设计帧级动画、处理字幕与音效、接入特效或字体、排查 Studio 与渲染问题、配置编码、嵌入 Player、规划云端分片、集成 AI 生成 |
| <code>video-to-deck-reel</code> | <code>SKILL/video/tier0/video-to-deck-reel/SKILL.md</code> | 把一支中文讲解视频做成中文课件、可播放的画布口播网页和 1920×1080 MP4，一条命令跑完取源、转写、取证、口播、时间轴、逐帧渲染、合成与查错。Use when 用户给 b23.tv / bil |
| <code>video-to-superprompt</code> | <code>SKILL/video/tier2/video-to-superprompt/SKILL.md</code> | Turn a reference video into a super detailed recreation or inspiration prompt. |

### Related leaves (owned by another hub; open only when the task needs them)

| Leaf skill | Vault path | Trigger |
|---|---|---|
| <code>hyperframes</code> | <code>SKILL/content/tier1/hyperframes/SKILL.md</code> | Read first to make, edit, animate or render any video with HyperFrames (HTML rendered to video), inc |

### External routes (optional; present only if installed)

| Leaf skill | Path | Trigger |
|---|---|---|
| <code>mg-code-to-video</code> | <code>~/.agents/skills/mg-code-to-video/SKILL.md</code> | Code-rendered motion-graphics short film; 15 MG styles, exact text/numbers, deterministic re-render. External skill: route only if installed. |

## Escalate
If no row matches, return to the user's goal and ask one clarifying question; do not open several sibling leaves hoping one fits.

## Gaps
- None recorded for this hub.
