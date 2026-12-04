# 出处、口径与取舍

## 一、来源

| 项 | 值 |
|---|---|
| 中文片 | BV1GEsT66EQV《【原声配音】AI 同事如何工作：Grok Bot 团队的软件工厂与 Agent 协作》59:52，852×480，UP 主「code叔」中文 AI 译制配音 |
| 原片 | Y Combinator · Lightcone ·《The Rise Of AI Coworkers》https://www.youtube.com/watch?v=y1-9yeYLJUo |
| 嘉宾 | Lauren Tan（罗伦）、Roman Ugarte，xAI 软件工程师 / Grok Bot 核心团队 |
| 主持 | Garry Tan（YC） |
| 字幕 | 中文片无官方字幕。逐字稿由本机 Paraformer（VAD + ASR + PUNC）分 60 秒块转写，552 句 / 19,483 字 |
| 转写日期 | 2026-11-17 |

本技能是**对一场公开对话的复盘蒸馏**，不是官方文档，也不是产品说明书。原片发言者的观点属于他们本人。

## 二、哪些是讲者自述，未经独立核实

这些数字出现在技能里只作为**案例规模**，不要当承诺或基准：

- 内部原型到上线 7 周。
- Lauren 一个月提交约四千个 PR。
- 「全世界大概只有 1% 的工程师这样干」。
- 小企业是最活跃的一批用户；内部反馈「两头都爱」。
- 单次审查「数千万 token」，要把 5000 万压到 1000 万，审查方要求 3000 万。
- Electron 渲染线程 16ms / 8ms 的帧预算。

## 三、讲者转述的外部事物

以下按上下文校正了名字，但内容仍是讲者转述，**不要当成被转述方自己的说法**：

- Steve Yegge 的 Gas Town 与「软件工厂」，内层/外层循环。
- Jack Dorsey 关于 Block 组织角色的描述（独立贡献者 / DRI / 球员兼教练）。
- YC 开源的 Quartermaster、YC 内部的 Bookface 论坛。
- Grok Bot、Cursor（含 Projects、云端 agent）、pstack / gstack、pstack 里的 interrogate 技能。

没有回到上述任一原文核对，只按片中上下文校正名称。

## 四、ASR 校正表

| 转写 | 实际 | 依据 |
|---|---|---|
| girl bar / grouk bar / group ball / gw board / groroukbar | Grok Bot | 片名与全片语境 |
| cruiser / quiser / quiesure / cruial / crazer | Cursor | 「启动一个 Cursor 云端 agent」「我多久会回到 Cursor 里」 |
| guas town / gusttown | Gas Town | 「Steve Yegge 发了那篇 Gas Town 的文章」 |
| 罗伦 / 龙人 / loorn | Lauren | 片头介绍 |
| peace stack / p 图 stack / p ace stack | pstack | 「我把 pstack 开源在 Cursor 插件仓库里」 |
| g stack / gace stack | gstack | 主持人的那套，与 pstack 对举 |
| 外西 / Y see | YC | 「YC 内部」「YC 开源的项目」 |
| multbook / motebook / mobbook | Bookface | 「YC 内部的论坛，像内部 Stack Overflow」 |
| quarter master | Quartermaster | 「我们在 YC 开源的一个项目」 |
| amber | Ember | 「当时做应用用的那个 JavaScript 框架」 |
| cap 一 / capy captain | Capy（及其中的 captain 角色） | 「我现在的软件工厂是 Capy」 |
| steve g | Steve Yegge | 上下文 |
| 莫纳什大学 | Monash University | 上下文 |
| CND | CI/CD 流水线中的自动修复环节 | 上下文；名称不确定，技能里改用「自动修复环节」描述行为，不复用缩写 |

## 五、故意没写进技能的东西

| 内容 | 为什么丢 |
|---|---|
| 「AI 同事最终会有脑机接口界面」「未来 agent 按思考速度沟通」 | 主持人的即兴猜想，对可执行方法没有约束力 |
| 「纳维-斯托克斯 / 千禧年难题」「Hugging Face 被入侵」 | 主持人举例，转写不清，无法核实，写进来会变成假权威 |
| 「去拒绝模型（de-refusal）」的安全讨论 | 概念对，但与「搭工厂」的操作无关；技能里只保留「黑箱里被塞了什么上下文」这一条可操作的风险 |
| 产品愿景、公司文化、招聘建议 | 不可迁移到读者自己的组织 |
| Lauren / Roman 的个人经历 | 有价值但属于人物故事，与技能无关；留在交付包的摘要文档里，不放进技能 |

## 六、把对话变成技能时做的判断

- **保留可判定的操作**：四环循环、四级信任阶梯、倒金字塔、三类发布、公开性。这些都是「能写下来、能被检查」的。
- **删掉不可判定的形容词**：「强大的」「震撼的」「革命性的」。
- **把案例换成规则**：片中讲「渲染线程不能做长任务 → 写 lint 规则」，技能里抽象成「每次都要靠审查才能保证的事，就是该被编码的事」，并给出五条压法。
- **把没解决的事情写成没解决**：bot 在讨论串里不知道该听谁的，这一条保留为「失败模式 7」，不假装有完整答案。
- **脚本只检查写下来的说法**，不证明 bot 真会照做。这是刻意的：可机械判定的部分交给脚本，判断部分留给人。
