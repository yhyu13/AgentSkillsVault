# 来源与画面证据

## 原片

- 标题：《System Duo：两种思维》
- BV：BV1B94Y6bEcW；短链：https://b23.tv/zMFuxqc
- UP：vllm_project；简介署名视频作者 Xunzhuo Liu。
- 本次下载：852×480，86 秒。
- 原片没有生成可用语音逐字稿：large-v3 检测异常，输出为空；空稿已保留为
  `source/transcript/transcript_clean.asr-empty.txt`。

因此本次没有编造「讲者说」。改用逐帧阅读形成画面转写，并在交付流水线中把它作为 `transcript_clean.txt`。
每条都有画面时间码，英文界面文案按中文概括。随包副本在 `evidence/visual_transcript.txt`，
原件在交付项目 `source/transcript/visual_transcript.txt`。

## 原片结构

| 时间 | 画面信息 | 在 Skill 中的用途 |
|---|---|---|
| 00:00–00:15 | System Duo、fast and slow、System One / System Two、一个路由器 | 决策与生成分工，不当成两个互斥 Agent |
| 00:15–00:19 | DSH 三条安装命令 | 安装链来源，版本另查包清单 |
| 00:19–00:29 | 代码请求、快速分流、首次 key | 区分 triage、System Two 与首次运行状态 |
| 00:29–00:41 | Guard、Shield、Privacy、Done-check | 五类反射的钩子与职责 |
| 00:41–01:02 | 政策证据、标题评分、图表、标签、屏幕、工单批量判断 | 按需 batch 与 screen；演示数字不作通用承诺 |
| 01:02–01:15 | 桌面危险操作、异常价格、表单、按钮 | 视觉定位与动作授权分离，完成要前后核验 |
| 01:15–01:26 | instinct and judgment、尾页 | 收束为决策层与生成层协同 |

## 官方仓库快照

- 仓库：`semantic-router/dsh-system-one-plugin`
- commit：`9eaed62e4e8c65c68f19308a0872bd2bd77662f9`
- 抓取日期：2026-11-22
- 许可证：Apache-2.0（仓库元数据与包清单）
- 包版本：0.9.1（该快照，不是永久最新版）

快照已随包保存在本 Skill 的 `evidence/`：README.md、reference.md、package.json、cordis.patch.yml、
repo.json、facts.json、visual_transcript.txt，出处与关键行号见 `evidence/PROVENANCE.md`。
证据闸门 `evidence/facts.json` 固定五个自动反射、两个按需工具、Node 版本与两组画面演示数字，
其 file 路径相对本 Skill 根目录同样可解析。独立评审无需访问交付项目即可核对官方侧断言。
原始交付项目在 `C:/Git-repo-my/个人成长/system-duo-two-modes/`。
仓库后续变更不会自动反映到这份快照；重新取证要整份更新 commit 和行号，不能只挪引用。

## 事实与推断

以下来自原片与官方 README：五类反射的名称和钩子、两个按需工具、默认模型名、Node / DSH 要求、
失败时 guard / privacy 的默认行为、外发数据类别与日志用途。

以下是本 Skill 的设计选择，不是官方宣称：高风险动作失败时 deny / ask、敏感数据出域时 privacy 失败不得放行、
阈值必须带校准材料、done_check 必须有工具或测试等验证类型、把「下载 / 登记 / 激活」分成三个验收状态。

原片中的 `230 tickets / 3 questions / 7.0 s`、`12 subject lines / 3 rubrics / 2.3 s`、`7 of 16 / 19.1 s`
都只是画面里的单次示例，不用于证明你的任务也会得到相同吞吐、准确率或时延。
