---
name: testing-workbench
description: 需要做跨层验收（服务端/API + 浏览器/真机 + 边界用例）并用可复核的单文件 HTML 汇报时使用。要求先写明确通过标准，再采集真机与接口证据，产出脱敏、自包含、离线可打开的测试 Workbench。适用于测试服验收、真机兼容性、语音/上传等链路验证；不适用于只需一句话回答的冒烟检查或无外部环境的纯单元测试。
version: 1.0.0
metadata:
  category: software-development
  created_by: agent
---

# 单文件测试 Workbench

目标：把「测了什么、标准是什么、结果如何、证据在哪、问题根因是什么、修完怎么复测」压进一个离线可打开、可转发的 HTML 文件。不是堆截图，也不是只报一句“测过了”。

## 何时用

- 用户要验收测试服、真机、浏览器、语音、上传、支付等跨层链路，并强调“要有明确测试标准/产物/否则不认”。
- 同一现象可能是部署配置、前端构建、宿主 App、权限、网络或产品代码导致，需要逐层隔离。
- 需要把复现环境、原始 JSON、截图、录屏、修复建议和复测清单一次交付，方便 manager/reviewer 直接复核。

不适用：只需跑一个单元测试即可判定的局部改动；没有稳定可通过标准的一次性探索；涉及真实学生隐私数据且无法脱敏的取样。

## 硬约束

1. 先定验收线，再执行。每条标准有唯一 ID（S1、S2…）、可判定的通过条件和明确状态（PASS / FAIL / BLOCKED / INFRA_FAILED / SKIP）。BLOCKED 绝不能写成 PASS。
2. 区分服务端能力、客户端构建和产品代码。Next.js 的 <code>NEXT_PUBLIC_*</code> 是构建期内联变量：服务端 API 已生效不代表客户端 bundle 已打开开关；必须检查 SSR/HTML/JS chunk/真机 DOM。
3. 不改被测代码。自动化如必须改动页面环境（例如注入 <code>getUserMedia</code>、关闭 AEC），在测试方式里写清楚，并另做真实硬件/默认约束对照。
4. 真机操作优先使用真实触摸事件，不用 JS <code>.click()</code> 代替用户手势。麦克风、<code>AudioContext.resume()</code>、文件选择器都可能依赖用户激活。
5. 证据要原始化：保存 DOM 状态 JSON、HTTP 状态与响应原文、分段请求、原始截图；不要只写“正常”“通过”。
6. 不在报告、脚本、issue 里写密码、token、cookie、API Key。测试账号只写种子账号名或代号；贴图前检查是否露出敏感信息。
7. 单文件 HTML 自包含：CSS 内联，图片/音频/视频转 data URI，不引 CDN、外部字体或外部脚本；手机 320px 宽可读。
8. 不运行会清空数据的命令；不替用户关 issue；不合并 PR，除非用户明确要求。测试产物目录与仓库提交边界按用户指令处理。

## Windows 与中文环境特别提醒

- PowerShell 5.1 的 <code>&gt;</code> 重定向默认写 UTF-16LE，直接喂给 Node/gh 会得到乱码与 NUL 字符。保存二进制或 UTF-8 文本用 Node/Python 写文件，或用 <code>[IO.File]::WriteAllBytes</code>。
- 提交 GitHub 评论/PATCH JSON 后必须读回校验：无 <code>U+0000</code>、无 <code>U+FFFD</code>、开头结尾中文正常；不要用 PowerShell 管道拼接 JSON 后再发。
- 控制台显示乱码不等于文件损坏；用 Node/Python 按 UTF-8 读取并检查码点。
- 截图、HTML、JSON 的相对路径与绝对路径都要在最终交付里可定位。

## 工作流

### 0. 建目录与基线

在独立测试目录保存原始数据与脚本，例如 <code>qa-artifacts/&lt;topic&gt;-&lt;date&gt;/</code>：

- 原始结果 JSON、接口响应、DOM 快照、日志。
- 关键截图与视频（压缩后用于嵌入；原件保留）。
- 可复现脚本（不含密码/令牌）。

### 1. 写测试标准（先于执行）

每条标准写成「ID + 名称 + 通过条件 + 结果 + 实测说明」。示例（PBL 语音验收）：

| ID  | 验收标准               | 通过条件                                   | 结果 |
| --- | ---------------------- | ------------------------------------------ | ---- |
| S1  | 服务端 ASR 路由已配置  | GET 200 且 configured=true                 | PASS |
| S2  | 测试服构建启用云端 ASR | SSR data-asr-engine=volcano                | FAIL |
| S3  | 真实项目页出现语音入口 | 显示 voice-mic-button，不显示输入法提示    | FAIL |
| S4  | Pad 麦克风采集与上传   | getUserMedia ok，真实音频 POST 返回 200    | PASS |
| S5  | 识别准确率             | 3 份真机样本去标点 CER ≤ 10%，关键短语全中 | PASS |

同时列出非目标：本次不验生产、不验长时课堂噪声、不验其他浏览器等。

### 2. 环境与构建探测

- 探测服务端接口、SSR 输出、客户端 JS chunk、构建/环境开关；确认实际运行版本。
- 用测试账号 cookie 直传固定样本，建立服务端对照；再在浏览器/真机上测同样路径。
- 检查部署边界：代码已合并/已部署 ≠ 构建期变量已生效；确认返回的页面标记（如 <code>data-asr-engine</code>）与真机 DOM。
- 记录设备型号、系统版本、浏览器版本、UA、屏幕尺寸、测试账号代号、项目/URL；不记录密码。

### 3. 真机与浏览器自动化

- Android/华为浏览器可通过 <code>adb forward tcp:9225 localabstract:huawei_webview_devtools_remote_&lt;pid&gt;</code> 转发 DevTools socket，再用 CDP 读写 DOM 与记录 Network。
- 点击用 CDP <code>Input.dispatchTouchEvent</code>（或等价真实触摸），并等待真实状态（按钮启用、<code>getUserMedia</code> 已返回、<code>AudioContext</code> state=running），不要只靠固定 sleep。
- 每次关键操作后保存：页面 URL、按钮/输入框状态、可见文本、网络请求状态与响应体、设备截图。
- 截图：Node 调用 <code>adb exec-out screencap -p</code> 并以 <code>writeFileSync</code> 写 PNG；不要用 PowerShell <code>&gt;</code> 写二进制。
- 视频：优先设备 <code>screenrecord</code>；若 ROM 没有该命令（部分 HarmonyOS/华为设备），按固定间隔抓 <code>screencap</code> 帧，再用 ffmpeg 合成为 MP4，并在图注里说明这是截屏序列。
- WebView 内页若 uiautomator 看不到节点，改用 CDP；原生权限弹窗仍用截图/日志确认。

### 4. 确定性输入与硬件对照

- 固定输入：使用固定样本（如 16k 单声道 WAV）与固定期望文本；不要用临时口述当唯一证据。
- 真实环境有干扰（现场英语讲座、环境噪声等）时：
  - 真实麦克风+默认约束单独验证“采得到、能上传、返回 200”，如实记录。
  - 标准样本准确率用确定性注入：在页面内用 <code>AudioContext</code> 播放样本到 <code>MediaStreamDestination</code>，仅覆盖 <code>getUserMedia</code> 返回该流；被测应用代码与 API 路由保持原样，并在报告里明示这是自动化注入。
  - 用 1 kHz 音调回环 + FFT 峰值比证明扬声器到麦克风通路；同时记录音频约束（echoCancellation/noiseSuppression/autoGainControl）与轨道设置。
- 自动化触发录音时要先给真实用户手势，等 <code>getUserMedia</code> 与 <code>AudioContext.resume()</code> 成功后再开始注入/回放。

### 5. 边界用例

至少覆盖与功能直接相关的失败路径：

- 静音/无语音输入：确认错误码与中文提示，回到可重试状态，不卡死。
- 取消：确认立即回 idle，无多余请求。
- 快速停止/重复点击：在启动尚未完成时点停止，检查是否卡在“正在识别/整理文字”。
- 未登录/401、服务不可用/503、超时、权限拒绝：确认 UI 文案与恢复路径。
- 每次记录操作前后的状态与请求数量，而不是只记“试过”。

### 6. 量化、归因与结论

- 用脚本算指标，不手算：CER（去标点后编辑距离 / 期望字数）、延迟、分段请求次数、PASS/FAIL/BLOCKED 数量。
- 区分：
  - 产品代码问题：给出文件、行号、复现步骤、影响范围、修复建议与复测点。
  - 部署/配置问题：给出当前值、期望值、修复命令、验证命令。
  - 未验证项：写 BLOCKED 及阻断原因，不伪装成通过。
- 把关键原始 JSON 用 <code>&lt;details&gt;</code> 收纳在 HTML 中，正文只放结论与关键数字。

### 7. 生成与验收单文件 HTML

1. 复制 <code>examples/workbench.example.json</code> 为你的 manifest，填入标题、徽标、KPI、criteria、methods、tables、evidence、findings、checklist、artifacts。
2. 媒体路径相对 manifest；生成前把截图压到约 1100px 宽的 JPEG（质量约 72）并把视频/音频压小，避免 HTML 膨胀。
3. 运行：

   python scripts/build_workbench.py workbench.json -o workbench.html

4. 用无头浏览器打开本地 HTML 做验收并截图：
   - 无 pageerror / console error；
   - 图片 <code>naturalWidth &gt; 0</code>，视频/音频 readyState ≥ 1；
   - 无未替换占位符；
   - 1440px 与 390px 视口无横向溢出；
   - 生成整页截图，并用肉眼确认首屏和证据区排版正常。
5. 最终交付必须包含：HTML 绝对路径、预览截图路径、关键结论、未验证/跳过项、修复后复测清单。
6. 若把结论同步到 issue 评论，提交后必须读回验证 UTF-8 与内容完整性，禁止只发不验。

## Manifest 字段

| 字段                                                | 作用                                                        |
| --------------------------------------------------- | ----------------------------------------------------------- |
| title / subtitle / eyebrow / sidebar_note           | 页头与侧栏信息                                              |
| badge {text,tone}                                   | 顶部结论徽标；tone=pass/warn/fail                           |
| headline / summary                                  | 首屏一句话结论与说明                                        |
| kpis [{value,label,tone}]                           | 首屏指标卡；tone=ok/bad/空                                  |
| criteria [{id,name,line,status,note}]               | 验收标准表；status=PASS/FAIL/BLOCKED/INFRA_FAILED/SKIP/WARN |
| methods [{title,items[]}]                           | 测试方式卡片（3 列自适应）                                  |
| tables [{title,columns[],rows[][]}]                 | 结果明细表                                                  |
| evidence [{type,path,caption,wide}]                 | image/video/audio，自动 data URI 内嵌                       |
| findings [{level,title,body[],bullets[],code,note}] | 问题与修复建议；level=p0/p2/p3 影响左边框与标签             |
| checklist {title,items[]}                           | 修复后复测清单                                              |
| artifacts [{category,path,note}]                    | 产物清单（绝对路径）                                        |
| footer                                              | 页脚备注                                                    |

示例 manifest：<code>examples/workbench.example.json</code>。

## PBL 实例（2026-12-16）

场景：验收测试服上华为 Pad 的火山 ASR 语音输入（issue #332）。

- 验收结果：11 条标准中 6 PASS / 4 FAIL / 1 BLOCKED；3 份真机 WAV 确定性样本 CER 6.3% / 9.4% / 0.0%，平均 5.2%，关键短语 4/4 命中；服务端延迟 565–1068 ms。
- 关键发现：测试服 <code>GET /api/asr</code> 已 configured=true，但 <code>/pad/asr-check</code> 的 SSR 为 <code>data-asr-engine="native"</code>，真实项目页 AI 助手没有话筒按钮、只显示输入法提示。根因是 <code>NEXT_PUBLIC_ASR_ENGINE</code> 未在构建前写入测试服 .env；不是火山 ASR 失败后的 fallback。
- 次要发现：麦克风启动中 80 ms 点“说完了”会一直停在“正在识别/正在整理文字”，仅“取消”可恢复；分段合并出现重复标点“。，”和偶发“发现夏发现”。
- Workbench 结构：暗色结论横幅 + KPI + 11 条标准表 + 三种测试方式 + 三样本识别明细 + 8 张真机截图 + 截屏序列 MP4 + 归因与修复命令 + 产物清单；HTML 自包含，无外链依赖。
- 公开证据入口：issue https://github.com/ailiaixue/pbl/issues/332 与评论 https://github.com/ailiaixue/pbl/issues/332#issuecomment-7741153369 。
- 关键教训：测试服只升级代码但未带入构建期变量时，最容易被误报为“服务端已通”；用单文件 Workbench 把服务端、构建、页面与边界证据并列展示，才能一眼看出阻断点。

## 常见坑

- 把服务端 <code>/api/asr</code> 的 configured=true 当成真机页面可用：客户端构建开关可能仍为关闭。
- 把“输入法听写提示”误判为 ASR 失败 fallback：先查 <code>NEXT_PUBLIC_ASR_ENGINE</code> 及 <code>useKeyboardDictation()</code> 的构建期分支。
- 用 JS <code>.click()</code> 触发录音：可能没有用户激活，<code>AudioContext.resume()</code> 不 resolve，停止后卡住。
- 只用固定 sleep 等录音：应先等 <code>getUserMedia</code> 返回与 <code>AudioContext</code> running。
- 直接内嵌 2560×1600 原始 PNG：HTML 会膨胀到几十 MB；先压成约 1100px JPEG。
- 把 BLOCKED 写成 PASS，或把房间环境声污染当成产品准确率结论；应区分确定性样本与真实麦克风对照。
- Windows PowerShell 重定向直接写二进制/UTF-8，产生乱码或损坏截图。
- 报告/脚本里出现密码、token、cookie，或把敏感截图直接贴到 issue。
- 没有回读验证 GitHub 评论编码就报告完成。

## 交付前自检

- [ ] 每条验收标准都有可判定通过条件与真实状态。
- [ ] 已检查服务端、客户端构建/SSR、真机 DOM 三层证据。
- [ ] 截图/视频/音频/JSON 齐全，文件名与绝对路径可定位。
- [ ] HTML 自包含、无外部请求，桌面与 390px 视口无横向溢出，图片与媒体加载成功。
- [ ] 无密码、token、cookie、API Key 或真实学生隐私信息。
- [ ] 发现的问题都有复现步骤、根因位置（若已定位）与修复/复测建议。
- [ ] 明确列出未验证/跳过项，不把 BLOCKED 写成 PASS。
- [ ] 若同步到 issue/PR，提交后读回确认内容与编码正确。

## 边界

本 skill 聚焦“单文件测试报告 + 跨层验收方法”，不替代项目自己的测试框架（如 bun:test、Playwright、e2e 脚本）。不适用于生产环境压测、未授权渗透测试或需要真实学生个人数据的取样；这些场景必须先获得明确授权并遵守隐私要求。
