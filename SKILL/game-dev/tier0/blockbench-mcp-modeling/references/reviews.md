# 独立评审记录

两次独立评审，都是全新上下文、只给文件、不给对话历史。

## 评审 A：Cindy Orca worker（deepseek-v4-pro，claude-code）

- 第一轮：8.0 / MID。指出 6 处：工具地图缺 `get_average_fps`、`trigger_action` 的 Undo 断言无出处、`place_cube` 的 `texture` 字段不存在、147 个工具从未枚举、check_env 的 project 行无效、`max_size` 1280/1400 不一致。
- 第二轮：8.3 / MID。确认 7 项修复落地，3 项未落（工具数、trigger_action、子集声明）。
- 第三轮：8.4 / MID。指出上一轮修改把 3 张表的表头/分隔行删掉了（去重脚本误删）。
- **终轮：8.6 / HIGH。** 逐项核对文件后确认全部修复；残留两条低危：Pillow 未声明、`get_capabilities.project` 未在验证记录里说明（两条都已补）。

## 评审 B：原生 subagent（fresh context）

- 第一轮：6.6 / LOW，11 条缺陷。其中 6 条是真问题并被采纳：
  1. PowerShell 会剥掉命令里 JSON 的内层双引号 → 加了 `--json-file` / `--stdin`。
  2. `bb_build` 往当前项目里写、`create_project` 会顶掉未保存工程 → 加 `--force` / `--into` 校验。
  3. `apply_texture` / `get_cube_uv` 用 `id` 不是 `element`。
  4. `export_model` 用 `codec_id`、path 必须绝对路径、overwrite 默认 false。
  5. `shot` 不建目录、没有 app 兜底、不检查黑图。
  6. `place_cube` 的元素 schema 是封闭的，`group`/`texture` 是调用级参数。
- 另外 5 条（工具数、状态列、headless 路径、裸工具名、box UV）也已按建议改掉。

## 结论

- 内容分：8.7/10，HIGH（第五轮独立评审，逐项复核并实跑脚本）。
- 容量分：10.0/10（vault 自带 `score_skills.py`：A 3.0 / B 2.0 / C 2.0 / D 2.0 / E 1.0）。
- 两套分数不是同一把尺子：内容分看"照做会不会失败"，容量分看包的结构完整度。


## 补充：第三到第五轮

- 评审 C（原生 subagent，fresh context）：7.5 / MID，7 条**可执行性**缺陷——`--into` 少了参数值、示例里还留着会被 PowerShell 剥引号的内联 JSON、导出相对路径、`codec_id` 写错的说法与源码相反、`group` 不存在时直接失败、Pillow 缺失时空白检测静默跳过、`install.md` 用 `curl` 而不是 `curl.exe`。全部修掉。
- 评审 D（原生 subagent）：8.2 / MID，只剩文档层：两条内联 JSON、一处 fence 被上轮改动弄坏、一段重复段落、两处重复代码块。全部修掉。
- 容器分：修完后 vault 目录下重跑 `score_skills.py` 仍为 **10.0**，`broken_refs = 0`。
- 评审 E（原生 subagent）：8.7 / HIGH，并实跑 check_env.py（7/7 PASS）与 bb_build --dry-run，确认 quickstart 可以照抄执行；残留 5 条小问题（重复 print、quickstart 顺序、spec 少了 origin、结论段过时、experimental 标注口径），已全部修掉。
