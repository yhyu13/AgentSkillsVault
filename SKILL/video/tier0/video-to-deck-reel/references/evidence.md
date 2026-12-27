# 外部证据：当原片只有一分钟

一分钟的推介片说的是“这个产品存在、它这么教”。它不会说安装包怎么下、协议是什么、仓库多少星。
如果只允许引用逐字稿，课件就只能写三句感想；如果允许自由补资料，课件就会开始编数字。
这一层给第三种做法：**每条外部事实先钉到一行原文，再进课件与口播**。

## 什么时候需要

| 原片 | 有没有这一层 |
|---|---|
| 8 分钟的技术拆解，作者自己报了版本号、时长、成本 | 不需要。数字都在逐字稿里 |
| 3 分钟的实机演示，没有旁白数字 | 视情况：只用演示里看得见的数字就够 |
| 1 分钟的推介片／新闻快讯／剪辑合集 | 需要。外部数字不进证据层，就别写 |

判据不是片长，而是**你要写的数字在原片里说没说**。说了就归逐字稿管；没说又不肯删，就必须建证据层。

## 三个文件

```text
<project>/
  evidence/
    README.md       从仓库某个 commit 取的文件快照（原文，不改写）
    repo.json       GitHub API 的仓库元数据快照（星标、协议、默认分支）
    facts.json      每一条外部事实：锚点 + 数字 + 出处 URL
```

`facts.json` 的结构：

```json
{
  "repo": { "full_name": "owner/name", "commit": "<sha>", "retrieved": "2026-11-18", "url": "…" },
  "sources": {
    "README.md": { "file": "evidence/README.md", "commit": "<sha>", "url": "…" },
    "repo.json": { "file": "evidence/repo.json", "commit": "<sha>", "url": "…" }
  },
  "facts": [
    { "id": "f01-stars", "claim": "星标快照", "kind": "json", "source": "repo.json",
      "pointer": "stargazers_count", "equals": 9982, "numbers": ["9982"], "url": "…" },
    { "id": "f03-platforms", "claim": "三个桌面平台", "kind": "lines", "source": "README.md",
      "lines": [50, 58], "contains_all": ["macOS (Apple Silicon)", "Windows (x64)", "Linux (x64)"],
      "count_of": ["macOS (Apple Silicon)", "Windows (x64)", "Linux (x64)"], "url": "…" },
    { "id": "v01", "claim": "先摸底", "kind": "video", "t": "00:14-00:20",
      "keywords": ["摸清", "信心"], "url": "…" }
  ]
}
```

三种锚点，各自证明的东西不一样：

| kind | 证明 | 不证明 |
|---|---|---|
| `lines` | 这段文字确实在第 N–M 行；`source.commit` 与 `repo.commit` 一致 | 上游今天还是这么写 |
| `json` | 这个字段今天是这个值；`source.commit` 同样要和 `repo.commit` 一致 | 明天还是 |
| `video` | 时间码落在片长内，窗口内的逐字稿真的提到关键词 | 那句话的意思对不对 |

包里带了一个可以直接跑的微型项目，用来核对这条链路本身（不进渲染）：

```bash
python scripts/check_evidence.py examples/demo/evidence/facts.json     examples/demo/source/source.meta.json     examples/demo/source/transcript/transcript_clean.txt
# PASS facts=5 duration=57s numbers=[3, 4, 9982]
python scripts/check_evidence.py --selftest      # 一正二十二负，期望 SELFTEST PASS
```

`examples/demo/evidence/facts.json` 的行号与 `examples/demo/evidence/README.md` 对得上，
改任意一边都会让第一条命令变红——这就是它存在的意义。

## 数字怎么被“验过”

`check_evidence.py` 先跑，`check_narration.py --evidence` 与 `check_deck.py --evidence` 只认它验过的数字。
一个数字进白名单有三条路，别的都不行：

1. **字面出现**：`numbers: ["9982"]` 必须能在锚点文本里找到。
2. **JSON 取值**：`equals` 等于该字段，`numbers` 里的数字在 `equals` 的字符串形式里。
3. **数出来的**：`count_of` 列出 N 个条目，每一条都真的出现在锚点里，才算 N。
   “三个平台”不是我说三个，是 macOS / Windows / Linux 三个字符串都在 README 第 50–58 行。

`numbers` 里**每一条**都要过这三条中的一条，没有豁免：`count_of` 只新增“数出来的那个数”，
不会顺带放过同一 fact 上的其它数字；`kind: video` 的锚点文本就是那个时间窗的逐字稿，
数字必须真的在窗口里说过。两处都是评审实测出来的绕过口，selftest 各有一条负例
（`number under count_of`、`number on video`）。

白名单只来自**校验通过**的 fact：`verify()` 返回的集合就是下游能用的全部。
数字比较按**数值 token**，不按子串：声明的 `3` 与锚点里的 `3.0` 视为不同（要写就写锚点上的那个写法）：锚点里的 `9982` 不能给声明的 `99` 背书，
时间码 `00:06` 也不能给 `6` 背书（窗口文本先剥掉时间码再比）。演示锚点里的日期
`2026-11-18` 也洗不出一串 `2`/`20`/`06`。

`count_of` 必须是数组，条目去掉首尾空格后互不相同、非空、且彼此**不重叠**：
`["macOS","macOS"]` 只是一项，`[""]` 是零项（空字符串能被任何文本“找到”），
`["mac","OS"]` 不是两个平台（它俩拼起来才是 macOS）。拉丁条目还要落在词边界上，
所以 `mac` 不会命中 `macOS` 里的那三个字母。
`video` 事实必须带 `keywords`，窗口两端都要在片长内，且终点晚于起点。

`--evidence` 在下游会先调 `load_and_verify()` 再取数，所以一份被 `check_evidence.py` 判红的
facts.json 不可能给口播或课件供数——它会当场把那条命令也判红，而不是安静地少几个数。
白名单是「通过校验的 fact」的并集：一条 fact 只要报过任何错误，它的数字就不进集合。

反例（都会 exit 1，`--selftest` 里各有一条）：

- 行号指到别处 → `锚点里没有 'AGPL-3.0'：引用对不上`
- 数字声明得比锚点大 → `声明的数字 10000 在锚点里找不到`
- `count_of` 多列一项 → `count_of 里 Linux 没出现在锚点，数不出 3`
- source 钉的 sha 与 `repo.commit` 不一致 → 换源后引用已经失效
- 时间码超片长 / 关键词不在那个窗口 → `时间码指错了地方`
- `facts` 为空 → `没有证据就不该有外部数字`
- json 锚点的 `source.commit` 与 `repo.commit` 不一致 → 换源后引用失效（json 与 lines 一样要钉 commit）
- 时间码超出 `source.meta.json` 的时长 → `时间码 02:00-02:06 超出原片 57s`
  （时长按 `duration_sec` 与 `duration` 两个键读；只读一个曾让这道子闸门成为死代码）

## 课件里怎么写

`ppt/deck.json` 的每页可以给两种出处，二选一或都给：

```json
{ "type": "steps", "title": "教学被拆成四步", "cite": "README.md#L27-L30 @cb25c8e" }
{ "type": "points", "title": "它靠三样东西判断起点", "source": "00:16-00:20" }
```

- `source`：`mm:ss` 或区间，进备注的“原片 …”。
- `cite`：`<source 名>#L<a>-L<b> @<sha7>`，进备注的“仓库 …”，页脚也显示。
  没传 `--evidence` 或 sha 与 `repo.commit` 不符，`check_deck.py` 直接报错。

脚注的三条纪律：

1. 同一页既讲原片又讲仓库时，两个都写，让读者知道哪一句换过来源。
2. `caveat` 里不要塞数字——它和正文一样过数字闸门，塞一个没锚点的数字就会红。
3. “未验证”的结论（效果、隐私、性能）不放进 `body` 当事实，放进 `caveat` 或最后一页单列。

## 口播里怎么写

```bash
python scripts/check_narration.py reel/narration.json \
    source/transcript/transcript_clean.txt --evidence evidence/facts.json
```

口播稿里出现的外部数字必须能在 `facts.json` 找到对应条目。经验：一个 12 段的稿子，
外部数字控制在 4 个以内，每个都要在句子里带上归属（“仓库快照是 …”“协议是 …”），
不要用外部数字去支撑一个原片没说的判断。

## 代价

- 多一次网页取证：取 README + 仓库元数据，写 10–13 条 facts，约 10 分钟。
- 多一次核对：锚点错了会在 `evidence` 阶段停下，比事后被读者指出便宜。
- 多一个失败面：仓库改了、行号漂了，证据就失效。所以 `retrieved` 与 `commit` 是必填，
  重新取证时整份覆盖，不要局部改行号。
