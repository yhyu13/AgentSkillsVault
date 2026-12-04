---
name: reference-to-3d-scene
description: 从没有源码的公开视频、BV/页面截图，反推一个 3D 网页场景的美术与技术规格，再生成并机器验收一个可运行的单文件场景。Use when 用户贴来 b23.tv / bilibili BV 链接或参考帧截图，说「反推这个效果」「按这个感觉复刻一个」「做成这样的网页」「这是 AI 做的，怎么做到的」。不适用于：已有源码的 demo 逆向（用 fable52-reproduction）、从零做完整商业游戏、只要下载视频。
license: MIT
metadata:
  version: 1.1.0
  provenance: local
---

# Reference → 3D Scene

把"看起来好"变成"说得出、做得到、验得过"。

## 什么时候用

- 参考物只有视频/截图/帖子，没有源码。
- 目标是浏览器里能跑的一个场景或小 demo，不是发行级游戏。
- 用户要的是"这种质感"，不是逐像素抄袭。

不适用：已有源码（走 `fable52-reproduction` 的证据分级）、需要多人联机/后端、纯资产建模。

## 环境依赖

```bash
pip install -r requirements.txt            # 必需（playwright / pillow / numpy）
python -m playwright install chromium      # 首次
pip install faster-whisper                 # 可选：collect.py 的转写
```

`ffmpeg` 与 `curl.exe` 必须在 PATH 上（Windows 自带 curl；ffmpeg 建议 `winget install Gyan.FFmpeg`）。
`Node.js ≥ 18`（含 `npx`）用于 esbuild 打包；没有 Node 就只能手写内联。
`collect.py` 只吃 B 站公开视频；X / 小红书 / 本地截图走手工路径（截图放进 `frames/`，直接跑 `palette.py`）。

## 五步，顺序不可逆

```
参考物 → ①取证 → ②拆规格 → ③生成 → ④盲评 → ⑤机器验收
```

每一步的产物都要落盘，下一步只读上一步的产物，不允许"凭记忆继续"。

### ① 取证：先分清作品与传言

按顺序查，任一步失败就降级，不允许跳级下结论：

1. 一手出处：作者本人账号、原帖、原站。
2. 源码：GitHub 仓库、`package.json`、构建产物哈希。
3. 运行证据：能打开的页面、控制台、draw call。
4. 只剩视频：标 `visual_observation`，只写"看到什么"，不写"怎么实现"。

证据等级沿用 `fable52-reproduction` 的六档，避免两个 skill 用两套词：

| 等级 | 能支撑什么 |
|---|---|
| `direct_source` | 文件结构、参数、代码路径（钉住 commit） |
| `runtime_capture` | 这次运行实际执行/渲染了什么 |
| `static_inference` | 从构建产物推断，须标不确定 |
| `visual_observation` | 只说明外观与可见行为 |
| `third_party_claim` | 只证明第三方说过 |
| `unverified` | 线索，不能当结论 |

判定表：

| 现象 | 结论 |
|---|---|
| 有仓库 + 能跑 | `direct_source`，可复刻 |
| 只有构建产物 | `static_inference`，可推断栈 |
| 只有视频 | `visual_observation`，只能抄外观 |
| 二手转述说"AI 做的" | `third_party_claim`，必须另找一手 |

反例（2026-11-30 实测）：B 站一条"AI 做的游戏 feralui"打开官网是 React 组件库，作者写明 Aseprite 手绘。*二手转述不可作为能力证据*。

### ② 拆规格：四张表

填 `assets/spec-template.json`，四块缺一不可：

- **视觉**：主光方向与角度、补光比例、5–7 个 hex 色、边缘处理、镜头、后期禁令。
- **交互**：输入、反馈延迟、相机行为、状态机。
- **技术**：渲染库与版本、draw call 预算、实例化策略、阴影、资源来源。
- **性能**：目标帧率、分辨率、首屏、内存。

`tech.basis` 必须写 `observed_source`（有源码/产物证据）或 `chosen_target`（自己选的目标栈）。只有 `visual_observation` 时禁止填 `observed_source`。

写法参考 `references/art-bible.md`。判断标准只有一条：*每一项能不能被截图或脚本判定*。"高级感""治愈"不是规格，"主光偏离相机轴 45–65°、仰角 45–55°"才是。

### ③ 生成：一次一个模块

固定顺序：骨架（相机/灯光/地面）→ 主资产 → 交互 → 后期 → HUD。

- 每步截图一次，把截图和规格表一起放进下一轮上下文。
- 单文件优先。打包与内联：

  ```bash
  npx esbuild src/main.js --bundle --minify --format=iife --outfile=demo/bundle.js
  python scripts/build_single.py demo/index.html demo/bundle.js demo/scene.html
  ```

  模板里必须保留这一行，`build_single.py` 才认：

  ```html
  <script src="bundle.js"></script>
  ```

- 实例化优先：同几何体超过 200 个就上 `InstancedMesh`。
- 不要一口气让模型"写完整场景"，那会得到平均值。

### ④ 盲评：生成与评审分离

- 评审只看"截图 vs 参考帧"，不看代码和解释。
- 每轮只回答：哪里不像 / 下一轮改哪一处 / 是否可交付。
- 1–5 分，≤2 驳回；同一处最多 3 轮，第 4 轮换方案。
- 评审者不改代码。

### ⑤ 机器验收

跑 `scripts/verify_render.py`：

| 闸 | 检查 | 通过线 | 不跑时 |
|---|---|---|---|
| G1 | 页面/控制台报错 | 0 条 | 必跑 |
| G2 | 截图非空白 | 像素方差 > 50 | 必跑 |
| G3 | 帧率 | 加载后 3 次 1 秒采样平均 ≥ 55 | 默认只记录（advisory）；加 `--enforce-fps` 才阻断 |
| G4 | draw call | 1–30 | 必跑 |
| G5 | 色板偏差 | 传 `--spec` 时，主色 CIE76 ΔE 均值 ≤ 10 | 不传即 `not_run`，不算通过 |

```bash
python scripts/verify_render.py demo/scene.html out/verify.json \
  --shot out/shot.png --spec out/spec.json
```

三张固定机位截图（默认/近景/另一时段）脚本不代拍，要在成品里留 `?shot=default|closeup|night` 这类参数，或用 Playwright 自己补拍。

细节与阈值来源见 `references/verification.md`。

## 什么时候停手

- 20 分钟内找不到一手出处 → 只写 `visual_observation`，不写实现结论。
- 参考物被确认是手工艺术（作者写明手绘/手工关键帧）→ 停止"复刻能力"的判断，最多学外观。
- 许可禁止复用资产 → 只做程序化等价物，不下载、不搬运。
- `verify_render.py` 在当前机器跑不起来（缺浏览器/权限）→ 交付写"未验收"，不写"通过"。

## 脚本

```bash
# 1. 取源：b23.tv / BV → source.mp4 + 抽帧 + 联系表 + 转写（B 站公开视频）
python scripts/collect.py "https://b23.tv/xxxx" -o work/BVxxxx

# 2. 取色板：参考帧 → 主色（X/小红书截图也走这一步）
python scripts/palette.py work/BVxxxx/frames 6 out/palette.json

# 3. 打包单文件（模板标记见上）
python scripts/build_single.py demo/index.html demo/bundle.js demo/scene.html

# 4. 验收
python scripts/verify_render.py demo/scene.html out/verify.json --shot out/shot.png --spec out/spec.json
```

`collect.py` 走 B 站公开 API，不需要登录；登录墙/地区限制/接口变更会给不同的报错，不会给半成品。

## 常见坑

- *把转述当事实*：先找一手，找不到就标 `unverified`。
- *规格写成形容词*：改写成角度、hex、像素、帧率。
- *先做资产后定镜头*：镜头定了才知道资产要多细。
- *评审者顺手改代码*：流程立刻失去独立性。
- *只截图不量指标*：60 fps 的假象在低端机上一秒破功；至少量 draw call。
- *参考物是手工的*：先确认对方是否公开方法，否则你复刻的是结果不是能力。

## 案例

`references/cases.md` 记了四个真实站点的判定与教训（含一个"被误标为 AI"的样本）。其中的性能数字是作者当时项目的记录，本包不附带那个 demo，不能当作本包自测结果。

## 交付清单

- [ ] 取证表（每条含来源与置信度）
- [ ] `spec.json` 四张表填满，`tech.basis` 明确
- [ ] 可运行单文件 + 三张机位截图
- [ ] `verify.json`：G1–G4 全绿，G5 要么通过要么注明 `not_run`
- [ ] 未核实清单
