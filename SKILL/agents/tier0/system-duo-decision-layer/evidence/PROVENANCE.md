# 随包证据出处

本目录是官方仓库与原片画面的*逐字节快照*，供独立评审在不访问交付项目的情况下核对
`references/source.md`、`references/caveats.md`、`references/dsh.md` 里的官方侧断言。
快照不是本 Skill 的创作内容；除本说明文件外没有任何改写。

- 仓库：`semantic-router/dsh-system-one-plugin`
- commit：`9eaed62e4e8c65c68f19308a0872bd2bd77662f9`
- 抓取日期：2026-11-22
- 原始交付项目：`C:/Git-repo-my/个人成长/system-duo-two-modes/`（evidence/ 与 source/transcript/）

| 文件 | 来源 | 支撑的断言 |
|---|---|---|
| README.md | 仓库 README 原文 | 五反射与两工具、Node>=24.9、guardOnError 默认 allow（FAQ）、privacy 失败时未脱敏进入 System Two 稍后重试（FAQ）、外发数据类别、请求日志用于改进服务与训练模型、免费 key 限研究评估 |
| reference.md | 仓库 docs/reference.md 原文 | 配置项全表与反射行为细节 |
| package.json | 仓库包清单原文 | 版本 0.9.1、engines（node>=24.9，dsh>=0.2.1-rc.5 <0.3.0）、Apache-2.0 |
| cordis.patch.yml | 仓库包内补丁原文 | system-one 注册、vllm-sr/auto 默认路由、apiKeyEnv |
| repo.json | GitHub API 仓库元数据 | 许可证、默认分支、抓取时的仓库状态 |
| facts.json | 交付流水线证据闸门 | 把五条事实钉到 README 行号与画面时间码；file 路径相对本目录同样可解析 |
| visual_transcript.txt | 原片逐帧画面转写 | 原片结构表与三组演示数字的画面出处（原片无可用语音逐字稿） |

关键行号（README.md，commit 同上）：

- L29–32：Node 24.9 or later 与免费 key 的研究评估限定。
- L42–77：Triage / Guard / Shield / Privacy / Done-check 五反射。
- L77–89：system_one 与 system_one_screen 两个按需工具。
- L157–162：外发数据类别（「What leaves my machine?」起头）与「logs requests to improve its services and train models」。
- L169–172：guardOnError 默认 allow；privacy 不可用时未脱敏结果进入 System Two 直到重试成功。

边界：快照只证明「官方在 2026-11-22 的该 commit 这么说」。仓库后续变更不自动反映到这里；
重新取证要整份更新 commit 与行号。本机运行激活证据另见 `references/verified.md`（作者执行，
含 desktop profile 的真实在线测试记录），不混入本目录的官方快照。