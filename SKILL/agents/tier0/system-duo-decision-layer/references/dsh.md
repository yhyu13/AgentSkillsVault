# DSH 安装与配置快照

来源：`semantic-router/dsh-system-one-plugin`，主分支快照 commit
`9eaed62e4e8c65c68f19308a0872bd2bd77662f9`，抓取日期 2026-11-22。
包清单中的版本为 `0.9.1`，许可证为 Apache-2.0。版本和条款会变化，执行时以新安装包为准。

## 官方命令

```bash
npm install -g @deepseek-ai/dsh pnpm
dsh plugin --profile web add @vllm-sr/dsh
dsh web
```

Node 至少 24.9，DSH 至少 0.2.1-rc.5 且低于 0.3.0。
`dsh plugin` 实际把参数转发给 pnpm，所以只把包装进全局 npm 目录但没有执行 profile add，不算完成。

## 不想替换系统 Node 时

本机验证过一种隔离方式：用 npx 同时提供 Node 24、DSH 与 pnpm，不修改系统 Node。

```bash
npx -y -p node@24.22.3 -p @deepseek-ai/dsh@0.2.2-rc.5 -p pnpm@10.33.2 \
  -c "node --version && dsh --version && pnpm --version"
npx -y -p node@24.22.3 -p @deepseek-ai/dsh@0.2.2-rc.5 -p pnpm@10.33.2 \
  -c "dsh plugin --profile web add @vllm-sr/dsh"
```

首次 npx 安装包时，外层 npm 可能按旧 Node 打印引擎警告；最终要读隔离命令实际输出的三个版本，
不能用警告代替版本判断，也不能用 `npx` 成功退出代替 profile 检查。

## 本机安装回执（两个 profile 分开记）

web profile，2026-11-22 在 `C:/Users/yuhang/.dsh/profiles/web` 验证：

- `dependencies["@vllm-sr/dsh"]` 为 `^0.9.1`。
- `dsh.profile.bundles` 包含 `@vllm-sr/dsh`。
- 包内版本 `0.9.1`，Node `24.22.3` 与 DSH `0.2.2-rc.5` 满足 `engines`。
- 包内 `cordis.patch.yml` 注册 `system-one` 与 `vllm-sr/auto`。
- 未执行 `dsh web`，未获取 key，未发送测试对话，运行激活未验证。

desktop profile，2026-11-22 经 DSH 桌面 GUI 安装并*观察到运行激活*：

- GUI Plugins 面板在线安装 `0.9.0`（npmmirror registry），`dependencies` 为 `^0.9.0`，bundles 已登记。
- 运行时为 DSH 内置 primary-runtime Node `v24.21.0`（≥24.9）。
- 插件详情页 `Components 1 total · 1 running`；插件 trace 记录
  `keys store:true allocated:[app.vllm-sr.ai] failed:[]`，免费 key 经工作量证明领取成功。
- 真实在线测试：`vllm-sr/auto` 路由到 `deepseek/deepseek-v4.1-flash`，System One 的
  Triage / system_one 批量 / Shield / Privacy 反射均运行并给出校准概率，4 条虚构工单分类全部正确。
- 密钥存于凭据库，未读取未打印；测试只用虚构数据。完整取证见
  `references/verified.md` 与交付项目 `system-duo-two-modes/evidence/dsh-install.md`。
- 0.9.1 更新可用但未安装；desktop 停留在 0.9.0。

复核命令：

```bash
python scripts/check_install.py "$HOME/.dsh/profiles/web" \
  --node-version 24.22.3 --dsh-version 0.2.2-rc.5
python scripts/check_install.py "$HOME/.dsh/profiles/desktop" --node-version 24.21.0
```

注意：desktop 的 DSH 桌面版本未传入检查器，该项显示未验证；检查器 PASS 仍只代表清单契约，
运行激活以上面的 GUI 与 trace 证据为准。

## 配置在哪里

官方配置入口是 `~/.dsh/profiles/web/cordis.patch.yml`（headless 使用对应 profile）里的 `system-one` 行。
可配置 `privacy / triage / guard / shield / doneCheck / tool / screenTool / autoKeys / systemOneUi / modelLine`。
修改前保留已有配置，不用插件默认文件覆盖整个用户 patch。

首次运行会获取用于研究与评估的免费 key，并把 `vllm-sr/auto` 设为默认模型。
key 写入 DSH 凭据存储与 `~/.dsh/.env`；检查时不需要也不应该打印它。
CI 可显式设置 `VLLM_SR_API_KEY`；自己设置的 key 不应被自动替换。

## 运行前的外部动作

启动插件不是纯本地动作：它会访问 System Duo、获取 key、改变默认模型，并在后续请求中发送上下文。
免费 key 的官方说明限定为研究与评估，商业使用不在该许可范围内。
在私人代码或数据上使用前先读服务条款与隐私页；本 Skill 不替用户接受这些条款。
