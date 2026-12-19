# 发起和接收 EditHere 反馈

## 选择入口

| 当前条件 | 入口与完成信号 |
| --- | --- |
| 已安装桌面程序，Agent 和桌面在同一执行设备 | 用该产品的 `edithere` 技能、桌面 CLI 或已配置的桌面连接器发起。CLI 使用 `annotate` 加素材或项目清单的绝对路径及本轮的 `--output` 路径。该输出须为父目录已存在的新绝对路径。连接器可使用 `edithere_annotate_start` 和 `edithere_annotate_poll` 持有同一回执。 |
| 已配置 Web Agent 或 MCP Apps | 用 `edithere-web` 的已发现入口，保存会话 ID。宿主有嵌入能力时在对话中完成。普通浏览器兼容入口可能需要用户提交后回原对话继续。 |
| 只有离线 Web、无法接触桌面或用户已有截图 | 手动将素材交给用户。让用户提交导出的 JSON 和同目录配图，单图可附编号图。对话只支持文字时可让用户核对后提交文字清单，记录无法用图确认的部分。 |

桌面 `open` 异步打开浏览。需等待提交时选 `annotate`。会话发起后给出确认按钮名称，沿用原进程或会话 ID。桌面 CLI 收到 `ok: true` 的成功回执并读到本轮可解析的输出 JSON 后，再按提交内容工作。程序、连接器和宿主的支持范围分别核对当前安装。需要配置时优先读 [桌面安装指南](https://github.com/Inginnng/EditHere/blob/HEAD/docs/AI-SETUP.md) 或 [Web Agent 安装指南](https://github.com/Inginnng/EditHere/blob/HEAD/web/AI-SETUP.md)。

## 采集画面

- 为用户圈定的场景捕获真实运行状态，随图记录页面、路由、尺寸、缩放和重要交互状态。用户要求全项目评审时列出可达的实现状态，让覆盖缺口可核对。
- 建组时保存稳定 ID 和本轮画面。网页、窗口、游戏 HUD 和生图均依图片标注，无需先取得 DOM。候选块只是图像区域，人工框准范围即可。
- 让用户对一个目标写一条可核验意见。小目标用点，范围用框，整图用全局意见，画面位移直接拖动或缩放。视频先定位并暂停，再实际写批注。
- 先保存导出与原图。桌面端可选的「AI 解析」在用户开始解析时把图文发给已配置的供应商，结果可由用户核对后用于纯文字目标。核心批注、导出和现有 Agent 读取流程本身即能运行。

参照 [官方介绍](https://github.com/Inginnng/EditHere)、[组图评审](https://github.com/Inginnng/EditHere/blob/HEAD/docs/PROJECT-REVIEW.md) 和 [AI 解析](https://github.com/Inginnng/EditHere/blob/HEAD/docs/AI-INSTRUCTIONS.md)。
