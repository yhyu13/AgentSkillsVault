# 观察接口：从成片回到代码

用任务真正缺少的证据设计字段。以下是一次合成示意，不是生产观测：

```json
{
  "kind": "cue_offset",
  "state": "observed",
  "artifact": "draft-04",
  "asset": "narration-03",
  "target_event": "chapter-2 narration onset",
  "observed_event": "chapter-2 title first visible frame",
  "window_s": [12.0, 13.5],
  "expected_s": 12.4,
  "observed_s": 12.58,
  "audio_clock": {"sample": 9600, "hz": 48000, "zero_on_render_s": 12.2},
  "video_clock": {"frame": 629, "fps": 50, "zero_on_render_s": 0},
  "method": "audio landmark and first visible frame mapped to rendered timeline",
  "uncertainty_ms": 34,
  "evidence": ["trace/018.json#audio-onset", "trace/018.json#title-first-visible"]
}
```

把两个时间基准映射到同一版成片时间线：音频为 `12.2 + 9600/48000 = 12.40 s`；恒定帧率示例为 `629/50 = 12.58 s`。`offset = observed − expected`，正值表示标题晚出现，此处约 180 ms。保守不确定度预算：最多一帧 20 ms、音频起点识别 6 ms、映射偏移 8 ms，共 34 ms；可变帧率改读实际 PTS，不用帧数除以平均帧率。不能只看视频帧就声称发现了音频起点。时间戳缺失、音轨不可解或素材版本不一致时，标 `unavailable`，不填观测值；近似推断标 `estimated` 并注明误差来源。

| 症状 | 优先补的证据 | 不应自动做 |
|---|---|---|
| 模型反复猜素材内容 | 版本摘要 + 时间窗 + 镜头语义与置信限制 | 从文件名猜内容并当事实 |
| 音频与画面卡不准 | 事件与波形/句段锚点，明确时间基准与误差 | 用总体时长凑比例后声称逐帧同步 |
| 用户说“那行字压住了” | 截图/帧号、遮挡框、组件 ID 和产物版本 | 未定位就全局改字体或移除组件 |
| 缺陷已修但下一镜退化 | 改前/改后相同窗口，检查转场和全片 | 只测刚修的一帧就发布 |

从状态跳回修复后，要重新渲染/导出再取证；旧结果不得挂到新的产物版本。证据字符串只当引用；在合法权限内由人或评审回读原始记录。
