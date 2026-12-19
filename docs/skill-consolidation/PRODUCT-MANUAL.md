# 产品手册：Skill 上下文压缩与聚合路由

日期：2026-12-18
适用对象：YuHang（产品负责人）、skill 维护者、各 Harness 接入者

## 一句话结论

**不是要删掉 200 多个 skill，而是把「常驻在模型眼前的目录」从 300+ 个压缩成 22 个聚合入口（hub）；320 个叶子 skill 继续留在仓库里，按需读取。** 当前主存储 362 个 SKILL.md / 361 个唯一名字的全量描述元数据约 **121,740 字符 ≈ 30.4k–34.8k tokens**（唯一名字去重后 120,993 字符 ≈ 30.2k–34.6k tokens）；22 个 hub 的目录约 **5,752 字符 ≈ 1.44k–1.64k tokens**，目录体积下降约 **95.3%**。

## 你的三个问题，直接回答

### 1）2 万多 token 占得多吗？10 轮就是 20 万吗？

| 口径 | 实测/估算 | 说明 |
|---|---:|---|
| 全量 name+description 元数据（362 files） | 121,740 字符 ≈ 30.4k–34.8k tokens | 含重复 html-ppt 的 1 份嵌套副本 |
| 去重后 361 个唯一名字 | 120,993 字符 ≈ 30.2k–34.6k tokens | 与“200 多个 skill”的直觉对应 |
| 本机 Cindy 当前会话目录（只有 name+path） | 26,284 字符 ≈ 6.6k–7.5k tokens | 388 条，不含 description |
| Claude 1% / 200k 上下文预算 | 7,200 字符（3.6 c/t 下 2,000 tokens） | 当前全量元数据约为预算的 16.9 倍 |
| 10 轮、每轮 20k 且无缓存 | 200,000 input tokens | 每轮重新带上同一份目录 |
| 10 轮、有 prompt cache（示意） | ≈43,000 等效 input tokens | 首轮 1.25x 写入 + 9 轮 0.1x 读取 |
| 按当前实测 34,783 tok/轮、10 轮 | 347,830 uncached；≈74,783 cached equiv | 22 hub 后：16,430 uncached；≈3,533 cached equiv |

结论：
- 如果宿主每轮把完整 description 目录放进系统提示，那么是的，**同一份 2–3.5 万 token 会每轮重复进入上下文**；10 轮就是 200k–348k 的输入处理量。
- 但“200k 全部按原价付费”通常不成立：多数支持 prompt caching 的宿主会把稳定前缀缓存下来，实际账单远低于原价；本机 Cindy 历史日志也能看到大量 cacheRead。不过**缓存只降低费用/延迟，不会腾出上下文窗口，也不能消除长目录带来的选择噪声**。
- 如果宿主像当前 Cindy 这样只注入 name+path，目录约 6.6k–7.5k tokens，压力小一些，但 388 个候选仍远超“约 50 个候选后选择准确率下降”的经验阈值（该阈值来自 2026-10-25 压力报告引用的未评审 arXiv 预印本，这里视为假设而非本地证明）。
- 超过预算后，宿主可能截断或丢掉 description。目录过长不是“多花点钱”，而是**选择接口本身失效**。

### 2）真实使用率是多少？能按 1/10 缩减吗？

- **仓库没有 skill 调用遥测**，所以现在不能给出“每个 skill 真实使用率”的可靠数字；现有 2026-10 压力报告也明确写了没有 usage telemetry。要得到真实使用率，需要在宿主侧记录每轮“选择了哪个 hub / 打开了哪个 leaf”（T14）。
- 替代验证：本次建立 56 条测试（50 条带标签正例，含 6 条中文；6 条无关负例），确定性关键词基线命中 **53/56 = 94.6%**，6 条负例 0 误报；这只是描述层的回归冒烟测试，不等于真实使用率，也不替代模型实测（T13）。
- 能不能缩到 1/10？**可以这样理解目标：常驻入口 22 个 hub，是 320 个 vault 叶子的 6.9%（约 1/14.5），是 361 个已安装唯一名字的 6.1%（约 1/16.4）。** 这符合“20–30 个入口”的目标和 1–2% 上下文预算；它不是经过使用遥测证明的数学最优值，而是当前证据下的保守选择。叶子保留，按需打开。
- 真正重复/重叠的 skill 可以后续合并（例如 `prototype` 在 pstack 中有一份嵌套副本；video 3D 的多个素材型 skill 可合并成参考章节），但这应作为单独的合并评审，不应在目录压缩里顺手删内容。

### 3）为什么 skill 这么多？聚合是否更好？如何让 Agent 更精准命中？

根因是三层叠加：
1. 2026-11-13 的“每类只装最高两档”把 manifest 降到 120 个，但同步脚本的 holdback 政策**从不删除旧安装**；主存储里还留着 84 个 vault holdback。
2. 另有 128 个外部/手工顶层目录（157 个外延 SKILL.md 文件）混在同一个主存储里，使常驻名达到 361 个。
3. 之前只做了“A/B 可见性分层”，没有做**面向模型的聚合路由层**；86 个 A 档仍超过选择预算。

聚合为什么更好：
- **降低常驻 token**：22 个 hub 的描述进入目录，320 个叶子的长篇描述只在被打开时加载（progressive disclosure）。
- **提高命中率**：每个 hub 的 description 前置触发词 + “Not for” 排除项；hub 正文只有一张路由表，要求一次只打开一个 leaf。
- **保留长尾**：不删能力，只换入口。
- **接入安装管线**：`install-scope.json` 支持 `mode=hubs`；切到 hub 模式后 `build-manifest.ps1` 生成 22 条 hub manifest、把 350 个 curated/vendor 名字写入 holdback，`sync-skills.ps1 -FullReinstall -Yes` 可安装 22 hub 并清理旧 vault 叶子；下一步同步不会把它们装回来。

精准命中的操作规则：
1. 用户只描述任务；模型先匹配 hub 的 description。
2. 打开 hub 后，只按路由表选一个 leaf；若没有匹配行，先问一个澄清问题，不连续打开多个兄弟 skill。
3. 每次路由后记录 hub 和 leaf，后续用真实日志迭代 description（而不是凭感觉改）。

## 22 个聚合入口

| Hub | 标题 | 叶子数 | 典型路由 |
|---|---|---:|---|
| hub-video-code | 代码生成视频/动态图形 | 17 | Remotion, Manim, HyperFrames, HTML animation + 外部 mg-code-to-video（若已安装） |
| hub-video-3d | 3D 视频场景与材质 | 16 | Three.js/Blender 3D looks, 3D asset scenes |
| hub-video-edit | 视频剪辑/二创/Showreel | 9 | repack, subtitles, TTS, ffmpeg, showreel |
| hub-game-ue | Unreal Engine / RenderDoc | 8 | UE MCP, UE shaders, RenderDoc, UE colleagues |
| hub-game-h5 | H5/HTML/Phaser 游戏 | 15 | Phaser, single-file HTML game, web game testing |
| hub-game-cg | 游戏 CG/Blender/3D/音频 | 32 | Blender, rigging, VFX, lighting, game audio |
| hub-game-design | 游戏设计/制作/QA/运营 | 15 | GDD, production, QA, live ops, studio lead |
| hub-design-ui | UI/UX 与 Web 界面 | 12 | UIUX, Linear-style, anti-slop, prototypes |
| hub-design-presentation | 幻灯片/Deck/品牌文档 | 13 | HTML PPT, PPTX, pitch deck, brand-* |
| hub-design-visual | 视觉设计/插画/图像方向 | 10 | explainer visuals, brand kit, art direction |
| hub-content-docs | DOCX/PDF/Excel/Office | 4 | docx, pdf, excel hygiene, Feishu docs |
| hub-content-media | AI 图像/视频素材与浏览器采集 | 6 | aigc controls, image assets, browser capture |
| hub-content-writing | 写作/内容改写/内容策略 | 18 | blogs, Chinese style, newsletters, voice |
| hub-software-core | 软件工程：写码/调试/测试/交付 | 24 | debug, review, TDD, implement, verify |
| hub-agents | Agent/技能/多智能体编排 | 17 | guardrails, harness slimming, skill inspect |
| hub-software-planning | 规格/提示词/研究/决策前置 | 20 | specs, prompt-pro, wayfinding, tickets |
| hub-strategy | 商业战略/财务/决策分析 | 31 | DCF, valuation, deal, sector analysis |
| hub-wellbeing | 身心调节/注意力/学习实践 | 6 | anxiety, focus habits, deliberate practice |
| hub-execution | 团队执行/管理/报告 | 23 | weekly report, 1:1, review, process design |
| hub-devops | 可观测性/Grafana/事故响应 | 16 | Prometheus, Loki, Tempo, alerting |
| hub-knowledge | 知识库/研究综合 | 5 | vault notes, graph, research wiki |
| hub-math-data | 数学/证明/数据推理 | 2 | rigorous proof, neural manifold geometry |

游戏大类按你的思路拆成 UE / H5 / CG / 设计制作四个入口。**Go 游戏服务器目前在 vault 中没有专门 skill**，已记录为缺口 `hub-game-server-go`，暂路由到 `hub-software-core`，下一会话应补一个经过评审的 `game-server-go` 叶子。你提到的 `mg-code-to-video` 目前在外部 store 中，不在 vault；hub-video-code 已加一条可选 external route，若选择严格 22-hub 归档外部 skill，应先把 `mg-code-to-video` 迁入 vault 或保留为非扫描参考库。

## 怎么用

1. 预览/验收：`python scripts/build-skill-hubs.py` 生成 22 个 hub 到 `docs/skill-consolidation/hubs/`，预览 store 到 `docs/skill-consolidation/preview-store/`；`verify-skill-hubs.py --preview-store ... --strict` 校验 22/0。
2. 正式切换（需批准）：先归档再清理（sync -FullReinstall 不会替你归档）。推荐运行 `install-skill-hubs.py --apply --archive-mode all --confirm-archive --set-hub-mode`（事务归档 + 安装 22 hub + 切换 install-scope mode=hubs 并重建 manifest）；若走 sync，先手动归档，再 `mode=hubs` → `build-manifest.ps1` → `sync-skills.ps1 -FullReinstall -Yes`。
3. 用户说任务后，模型只会看到 22 个 hub 描述；选一个 hub。
4. 打开 hub 的 SKILL.md，按路由表选**一个**叶子；vault 根按 `YH_KB_SKILLS` → `vault-root.txt` → 询问用户 的顺序解析，再读取 `<vault-root>/SKILL/.../SKILL.md`。
5. 若需要新能力，先更新 hub 路由表或补叶子，再重跑生成与测试。

## 当前完成度与未完成

- 已完成（11/14，79%）：测量、22 hub 生成、388/388 覆盖、预览 store、14 项单元测试、关键词基线 94.6%、真实模型首跳评测（22 hubs 56/56 = 100%；flat name+path 94.6%；flat descriptions 92.9%；tokens ~1.5k vs 10.6k vs 39.7k）、二跳 72/72 有效、8 任务 A/B 基本等效（质量 4.875 vs 5.000，token -42%，见 evidence/live-routing-eval-2026-12-20.md）、安装管线 hub 模式、产品/技术手册、交接文档、角色文件夹、Mermaid 图、HTML 工作台、两轮 council review。
- 待你批准（1 项）：真实 store 的破坏性 cutover（见 rollout.md）；本轮只做了预览和 dry-run。
- 待下一会话（2 项）：T12 Go 游戏服务器叶子、T14 调用遥测；另外需要决定外部 128 个目录的所有权（严格 22 hub 需要一并归档，否则约 150 个可见目录）。
- T13 实测发现两个二跳缺口：T04（three-procedural-scenes 不在 hub-video-3d）与 T21（多叶子任务被“一次一个叶子”限制）——已在 hub-video-3d 增加 related leaves，并把规则改为顺序多叶子；待复测。

被否决的方案：直接删除 200+ 个仓库 skill。原因：会损失长尾能力且无法证明删除后不再需要；先做入口聚合和按需加载更可控。
