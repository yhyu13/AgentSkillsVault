# 读取 EditHere 导出

## 当前格式

- `feedback-minimal-4` 的 `objects[]` 记录 `kind` 与 `annotations[]`。编号在当前图像内对照。移动对象有原始 `source` 和最终 `movement.rect`。矩形字段为 `x1/y1/x2/y2`，尺寸等于右下坐标减左上坐标。子批注的坐标应在移动后的画面查找。
- `image.mode` 的 `file` 使用同目录图像名，`embedded` 使用 `dataUrl`，`none` 需要另行确认原图来源。原图与编号预览用途不同。校验声明的大小、尺寸与散列有助于发现错配。文件引用只读取反馈同目录中存在的图像，遇到绝对路径、路径分隔符、符号链接或逃出目录时向用户索要正确素材。把 `video.source` 视为溯源信息。
- `video-feedback-1` 以 `frames[]` 内的 `id`、毫秒 `timestampMs`（可有微秒 `timestampUs`）及 `feedback` 为准。帧级 `imageFile` 也可能给出原图文件。源片可用时用帧时间核对对应片段。相同编号可在不同帧复用。帧截图和根级展开对象均有索引。
- `image-set-feedback-1` 用 `pageIndex` 看全组页身份与覆盖，用 `pages[]` 看有意见或位移的页面。读取页级 `imageFile`（原图）和 `annotatedImage`（编号预览）。即使页内 `image.mode` 是 `none`，页级字段仍可能指向本轮素材。只按同目录规则取图，或通过用户明确提供的素材与已知清单定位。整组意见也可独立出现。逐页和逐帧按内层版本读取，混合版本遇到旧格式时可用原始 JSON 处理该条目。

## 历史格式和异常

- 显式旧版 `feedback-minimal-2`、`feedback-minimal-3` 及无版本的 `objects` 可按对应结构读取。老格式可见 `source:null`（全局）、零面积 `source`（点）、字符串批注、历史 `result`、`movements` 等。根据记录的最终矩形处理，保留原编号或逐条可追踪的引用。
- 更早的 `annotations` 与 `changes` 并行数组里，`change` 是零基索引，`from` 指向原位置，`to` 指向目标。一个变化只落实一次。
- 未知显式版本先获得匹配文档或新版导出。把工具回执摘要和完整 JSON 视为同一提交。只读脚本输出为索引，完整 JSON 和合法配套图像用于解释批注。

参照 [官方桌面技能](https://github.com/Inginnng/EditHere/blob/HEAD/skills/edithere/SKILL.md)、[官方 CLI 与视频格式](https://github.com/Inginnng/EditHere/blob/HEAD/docs/AGENT-CLI.md) · [视频 Schema](https://github.com/Inginnng/EditHere/blob/HEAD/schema/video-feedback-v1.schema.json) 与 [组图评审](https://github.com/Inginnng/EditHere/blob/HEAD/docs/PROJECT-REVIEW.md)。

两个样例均为合成数据。视频样例提供定位时间，剪辑范围和原入点需要源时间线。组图样例用同目录的原图和编号图演示页级配图回退。
