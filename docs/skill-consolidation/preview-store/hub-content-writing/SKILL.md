---
name: hub-content-writing
description: Long-form writing, blog-to-social repurposing, Chinese style craft, technical posts, newsletters, content strategy, and personal writing voice. Use for copy or content. Not for formal office documents (hub-content-docs) or decks (hub-design-presentation).
version: 1.0.0
---

# Writing, repurposing, and content strategy

## Use when
The user wants an article, post, rewrite, content system, or writing critique.

## Do not use for
Word/PDF conversion, slide decks, or code changes.

## How to route
MANDATORY TWO-HOP RULE: This hub is a router, never the skill itself — do NOT act from the trigger summary alone; immediately read_file the matched leaf SKILL.md in the same turn (or run `kb skill <keyword>`). Open one leaf skill at a time. If a task genuinely spans two domains (for example DOCX -> PDF plus Excel cleanup), open the matching leaves in sequence, not in parallel. Resolve vault root in this order: (1) env YH_KB_SKILLS; (2) the path in vault-root.txt next to this SKILL.md (written by the hub installer); (3) if neither exists, ask the user for the AgentSkillsVault path. Read the leaf SKILL.md at <vault-root>/<vault path>. If it is missing, stop and report the missing path instead of guessing.

Leaf count: 19

| Leaf skill | Vault path | Trigger |
|---|---|---|
| <code>blog-to-linkedin-post</code> | <code>SKILL/content/tier1/blog-to-linkedin-post/SKILL.md</code> | LinkedIn posts only. |
| <code>blog-to-twitter-post</code> | <code>SKILL/content/tier1/blog-to-twitter-post/SKILL.md</code> | Twitter/X posts only. |
| <code>ceo-diary</code> | <code>SKILL/content/tier0/ceo-diary/SKILL.md</code> | 适用：处理 Steven Bartlett 的《The Diary Of A CEO》正片、B 站双语版或逐字稿。核对原集与时间轴，把嘉宾观点、可核验的外部证据和编辑提出的小实验做成可复用的单集笔记、 |
| <code>content-craft</code> | <code>SKILL/content/tier2/content-craft/SKILL.md</code> | 内容生产总纲。一份 skill 覆盖从"一个念头或一篇源材料"到"可发布内容"的全流程：技术长文、 社媒短帖（LinkedIn/X/公众号/小红书）、知乎专栏、去 AI 味改写。提炼自 gracker |
| <code>creator-odyssey-growth</code> | <code>SKILL/content/tier0/creator-odyssey-growth/SKILL.md</code> | 创作者与公众人物十年奥德赛成长模型：从爆红早熟、自恋膨胀、暗黑崩塌、身心失控，到亲密关系锚定、结构性资本解绑、与过去和解的成年蜕变分析与干预方法论。适用：分析创作者/艺术家/创始人早熟危机与二次破局、 |
| <code>gracker-writing</code> | <code>SKILL/content/tier1/gracker-writing/SKILL.md</code> | 技术文章写作 skill。适用于技术深度文章、工具实战复盘、FAQ/Q&A、方法论、公众号长文等。触发词:写文章、写公众号、写博客、帮我写篇稿、按我的风格写、技术长文写作。不适用于短帖、社媒卡片、小红 |
| <code>html-to-interaction-prompts</code> | <code>SKILL/video/tier2/html-to-interaction-prompts/SKILL.md</code> | Convert a supplied HTML page or generated HTML reference into a screenshot-backed article containing |
| <code>humanizer-zh</code> | <code>SKILL/writing/tier1/humanizer-zh/SKILL.md</code> | 编辑中文文章、评论和文档中的空话、重复及模板化表达，让文字更自然，同时保留事实、确定程度和作者声音。适用于润色已有文本，不用于判断作者身份或保证通过 AI 检测器。 |
| <code>karpathy-explain-better</code> | <code>SKILL/writing/tier1/karpathy-explain-better/SKILL.md</code> | 当用户说"看不懂""再说一遍""简单点",或当前解释又长又抽象仍讲不清时,引导 Agent 换形式交付(简化文字 / 结构图 / 3 页海报 / 讲解视频),并且每个产物都要"一屏一个大数字、零 AI |
| <code>long-blog-to-viral-social-posts</code> | <code>SKILL/content/tier2/long-blog-to-viral-social-posts/SKILL.md</code> | Convert one long-form blog, thought-leadership article, research report, case study, or product guid |
| <code>notes-on-writing</code> | <code>SKILL/content/tier3/notes-on-writing/SKILL.md</code> | Michael Nielsen's working notes on writing well — craft observations on clear purpose, titles, chapt |
| <code>progress-doc-style</code> | <code>SKILL/content/tier3/progress-doc-style/SKILL.md</code> | 「进度跟踪/OKR 跟踪文档」写作风格指南，风格源自《性能跟踪分析平台进度》文档。当用户要求撰写、改写、续写进度跟踪类文档（平台建设进度、项目进展、赛季/版本进度、OKR 落地跟踪等），或明确提到"按 |
| <code>shuorenhua</code> | <code>SKILL/content/tier2/shuorenhua/SKILL.md</code> | 检查和清理中英文文本里的 AI 套路，适用于“去 AI 味”“说人话”“自然一点”“别像模板”“先标问题”这类改写和审稿需求；按场景控制力度，同时保留事实、术语、语域和责任主体。 |
| <code>social-push</code> | <code>SKILL/content/tier3/social-push/SKILL.md</code> | 使用 agent-browser 帮用户将内容发到社交媒体上。当用户需要发布内容、推送文章、上传文章、发帖到社交平台时使用此 skill。 |
| <code>style-cn-platform-tutorial</code> | <code>SKILL/content/tier2/style-cn-platform-tutorial/SKILL.md</code> | 中文"平台载体式教程 + 审美升格"长文的写作语音包。封装 2026 AI 视频生成全攻略(TapNow 视角)提炼出的 10 个语音指纹:平台锚定式开场、"从 X 到 Y"承诺式提纲、T2V/I2V |
| <code>style-cn-tech-deep-dive</code> | <code>SKILL/content/tier2/style-cn-tech-deep-dive/SKILL.md</code> | 中文技术深度长文的写作语音包。封装 iTech 博客园《被曝"偷传代码"后,智谱把 ZCode 开源了》提炼出的 10 个语音指纹:戏剧化钩子开场、第 N 层递进披露、"平心而论"公平论反转、逆向工程 |
| <code>tech-design-to-zhihu</code> | <code>SKILL/content/tier2/tech-design-to-zhihu/SKILL.md</code> | Write a Zhihu 专栏 from a technical design or architecture analysis. |
| <code>truly-anti-ai-flavor</code> | <code>SKILL/writing/tier1/truly-anti-ai-flavor/SKILL.md</code> | Use when editing Chinese long-form copy with repeated claims, formulaic structure, or heading/body m |
| <code>yu-hang-writing-style</code> | <code>SKILL/content/tier3/yu-hang-writing-style/SKILL.md</code> | 按俞航本人的工程笔记文风写中文技术文档（技术规划、排查笔记、进展周报、使用手册、测试说明）。当用户要求按他的文风写、去掉 AI 味、或细化/优化他的技术文档时使用。 |

## Escalate
If no row matches, return to the user's goal and ask one clarifying question; do not open several sibling leaves hoping one fits.

## Gaps
- None recorded for this hub.
