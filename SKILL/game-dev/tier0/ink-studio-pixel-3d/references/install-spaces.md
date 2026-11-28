# 三种安装空间

Ink Studio 的安装方式决定了「仓库移动后还能不能用」。先选空间，再跑命令。

## 1. checkout：最快，零安装

适用：本机已有仓库，或你要读源码、改示例、做回归。

```sh
git clone https://github.com/siliconjungle/shapeshift-labs-ink-studio
cd shapeshift-labs-ink-studio
node cli/ink-studio.js scenes
node cli/ink-studio.js render watcher --t 2.6 --colored --out out/watcher.png
```

验证：`out/watcher.png` 是 900×620 的骰子场景，约 2.5 秒。

边界：命令必须在仓库目录内跑，或者用绝对路径指向 `cli/ink-studio.js`；场景文件里的相对路径按当前工作目录解析，不按仓库目录。首次运行会在 checkout 里生成 `dist/standalone.js`（约 15 MB，已 gitignore）；只读 checkout 会失败，这种情况改用下面的 GitHub 安装。

## 2. 本地 npm：给另一个项目用

适用：消费项目要 `npx ink-studio`，但仓库就在本机。

```sh
cd my-project
npm install C:/path/to/shapeshift-labs-ink-studio
npx ink-studio render watcher --t 2.6 --colored --out out.png
```

实测：安装约 2.5 秒，只增加 1 个包；首图总耗时约 5.9 秒（含启动）。

关键副作用：本地路径安装是软链接，不是拷贝。`node_modules/@shapeshift-labs/ink-studio` 指向仓库，`package-lock.json` 里是 `"link": true`。仓库移动、删除或改名，依赖立刻失效。CI 里不要用本地路径，改用下面的 GitHub 安装并锁 commit（示例固定到 `8e4b878`）。

## 3. GitHub npm：自包含，最慢

适用：目标机器没有 checkout，或要一个可复制的依赖。

```sh
npm install github:siliconjungle/shapeshift-labs-ink-studio#8e4b878
npx ink-studio render watcher --t 2.6 --colored --out out.png
```

实测：约 2 分钟，会拉整仓并执行 `prepare` 构建。比本地安装慢约 50 倍，但不再依赖本机仓库路径。

## 不要走的第四条路

```sh
npm view @shapeshift-labs/ink-studio
# npm error 404 Not Found
```

`package.json` 是 `private: true`，registry 没有这个包。任何「npx 直接装」的说明都先探测一次 registry，再决定。

## 选择表

| 条件 | 选 |
|---|---|
| 只在本机试用、要改示例 | checkout |
| 另一个项目要引用，仓库不会动 | 本地 npm |
| CI、另一台机器、要可复制 | GitHub npm |
| 看到 npx 报 404 | 回到上面三条，不要重试 registry |

## 环境要求

- Node 18+；本次验收用 Node 22.16。
- 零运行时依赖；纯 CPU 渲染，不需要独显。
- Windows 10 可用；其他系统未验收。
- 输出默认进 `studio/out/`，建议显式 `--out`，避免和内置基线混在一起。
