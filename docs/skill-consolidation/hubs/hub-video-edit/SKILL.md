---
name: hub-video-edit
description: Video editing, repacking, course/film cut-downs, showreels, subtitles, TTS, ffmpeg, briefs, audits, and long-to-short workflows. Use for existing footage or a finished video workflow. Not for code-generated motion graphics (hub-video-code).
version: 1.0.0
---

# Video editing, repacking, and showreels

## Use when
The user has footage or a video brief and needs edit, repack, subtitle, voice, or showreel work.

## Do not use for
Generating a new 3D scene or a code-driven motion graphic.

## How to route
Open at most one leaf skill at a time. Resolve vault root in this order: (1) env YH_KB_SKILLS; (2) the path in vault-root.txt next to this SKILL.md (written by the hub installer); (3) if neither exists, ask the user for the AgentSkillsVault path. Read the leaf SKILL.md at <vault-root>/<vault path>. If it is missing, stop and report the missing path instead of guessing.

Leaf count: 17

| Leaf skill | Vault path | Trigger |
|---|---|---|
| <code>bili-talk-repack</code> | <code>SKILL/video/tier0/bili-talk-repack/SKILL.md</code> | 把一支 B 站讲解视频做成中文课件、可播放口播网页和 MP4。用户给 b23.tv、bilibili.com 或 BV 链接，并要求下载、总结、做 PPT、做口播或导出视频时使用。原片可以是英文。不用 |
| <code>bili-talk-showreel</code> | <code>SKILL/video/tier0/bili-talk-showreel/SKILL.md</code> | 把一支已有逐字稿或可转写的 B 站讲解视频做成中文课件、画布口播网页和 1920×1080 MP4。用户给出 b23.tv、bilibili.com 或 BV 链接，并明确要求画布渲染或 motion |
| <code>bili-video-brief</code> | <code>SKILL/video/tier0/bili-video-brief/SKILL.md</code> | 摘要优先：把一支讲解视频做成可核对的中文摘要（每条要点回溯到逐字稿时间戳）和一版能讲的课件，之后再按需交给 motion-showreel 出 HTS 口播片。用户给出 b23.tv、bilibili |
| <code>bili-video-repack</code> | <code>SKILL/video/tier1/bili-video-repack/SKILL.md</code> | 把一支 B 站视频重做成三件套：中文 PPT 课件、可播放的口播动效网页、导出的 MP4。 |
| <code>course-repack</code> | <code>SKILL/video/tier0/course-repack/SKILL.md</code> | 把一整门多集网课（B 站或 Coursera 搬运课，几十到上百节）重做成可交付的中文课程包：分集演讲版 PPTX、口播成片、内嵌字幕与 SRT，并配机器验收闸。Use when 用户给出一个合集链接 |
| <code>deliberate-practice-talk</code> | <code>SKILL/video/tier0/deliberate-practice-talk/SKILL.md</code> | 把一支讲解刻意练习、复盘或变强方法的视频，做成可核对的中文总结、课件和口播成片。Use when 用户给出视频链接，并说“总结这个视频”“做成 PPT”“做口播”或“导出 MP4”。不用于只下载视频、 |
| <code>elevenlabs-tts</code> | <code>SKILL/video/tier2/elevenlabs-tts/SKILL.md</code> | Generate ElevenLabs text-to-speech audio from scripts or inline text using local voice profiles. |
| <code>ffmpeg</code> | <code>SKILL/video/tier2/ffmpeg/SKILL.md</code> | Video and audio processing with FFmpeg. |
| <code>film-repack</code> | <code>SKILL/video/tier0/film-repack/SKILL.md</code> | 适用于把一支 30 分钟以上的纪录片、访谈或长演讲（B 站 b23.tv/BV、YouTube、本地 MP4，含英文等非中文原声）重做成三件套：带原片时间码的逐字稿、可核对的中文压缩总结、带原片静帧的 |
| <code>layered-landscape-motion</code> | <code>SKILL/video/tier0/layered-landscape-motion/SKILL.md</code> | 拆解山水、瀑布或云雾参考片的构图和分层运动，编写可复做的提示词，或从单张山水、雾景静帧制作可编辑的无缝循环动景。适用于风格化环境动效和需抽帧验收的山水循环。 |
| <code>mg-code-to-video</code> | <code>SKILL/video/tier0/mg-code-to-video/SKILL.md</code> | 把一句话或一个主题做成由代码绘制、逐帧渲染的运动图形短片。先锁定 15 种 MG 风格之一的签名特征，再按四段式提示词写分镜与技法，生成可任意时刻重绘的网页，用无头 Chrome 逐帧截图、ffmpe |
| <code>motion-visual-feedback</code> | <code>SKILL/video/tier0/motion-visual-feedback/SKILL.md</code> | 设计或审查以时间变化为主的动效讲解、界面演示和代码动画。适用镜头开场空窗、主体辨认困难、口播动作拥挤、停留不足、截图好看但播放难懂、返工退化。交付可验证的时间定位、最小修订和版本取舍。 |
| <code>one-take-film-audit</code> | <code>SKILL/video/tier0/one-take-film-audit/SKILL.md</code> | 适用于产品宣传片、UI 演示和 OneTake 同题实测的审片与修订。定位「像翻 PPT」的交接，逐帧追踪跨段对象，区分动作承接、刻意硬切和整幕替换。做工具横评时核验素材、计时、重渲轮数等条件，注明作 |
| <code>onetake</code> | <code>SKILL/video/tier0/onetake/SKILL.md</code> | Make short product / skill motion videos (10–30 s, narrated feature demos up to ~60 s) the way high- |
| <code>spatial-cut-continuity</code> | <code>SKILL/video/tier0/spatial-cut-continuity/SKILL.md</code> | Plan, generate, and check a hard cut between independently generated AI video clips in the same scen |
| <code>tygg-ai-film-studio</code> | <code>SKILL/video/tier1/tygg-ai-film-studio/SKILL.md</code> | 制作独立短片或连续剧情片段：恢复项目故事与偏好，详细共创并同轮展示剧本和分镜，准备人物设定板与场景资产，用可弯曲简化人物和圆滑镜头完成 Blender 预演，分阶段确认后交付参考视频与 Seedanc |
| <code>video-use</code> | <code>SKILL/video/tier2/video-use/SKILL.md</code> | Edit any video by conversation. |

## Escalate
If no row matches, return to the user's goal and ask one clarifying question; do not open several sibling leaves hoping one fits.

## Gaps
- None recorded for this hub.
