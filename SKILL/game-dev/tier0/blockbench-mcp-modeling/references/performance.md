# 组件预算与保真优化

视频里的数字先当线索，不当标准：那把电锯刀"一度堆到五千多个零件"，按规则清理后"压到六百多个，保持外观不变"。这是作者在特定模型上的结果，不是通用上限。你自己的预算要按目标运行时和实际测量重算。

## 五条执行规则

1. **先算成本再批量生成。** 灰模阶段就把主体、装饰、描边、特效、运动轨道的组件/面/材质/动画展开量估出来，写进一句话预算。大规模复制前先验证一个小样。
2. **按结构建模。** 斜面用旋转体块，连续表面用连续几何；只承担色差、刻线、纹理的细节交给贴图。禁止逐像素挤出、逐扫描线堆方块。
3. **动画存运动，不存副本。** 刚性装配用一套几何加共享变换；纹理变化用动画贴图；静态主体不随运动部件复制。
4. **清理要有证明。** 删之前确认它在所有相关状态里都不可见，且不承担骨骼、挂点、透明遮挡等作用。透明面、cutout 空洞、倒置壳、独立运动件不能当普通实心体剔除。
5. **优化不能偷换外观。** 改前留基线，锁定形状、配色、UV 结果、厚度、描边、轨迹、时序。没有对照就只是"换了一个模型"。

## 怎么量

```bash
python scripts/bb_client.py call get_project_info
python scripts/bb_client.py call get_average_fps --json-file fps.json   # {"duration_ms":2000}
python scripts/bb_client.py call export_model --json-file export.json   # {"codec_id":"java_block","path":"C:/work/out/model.json","overwrite":true}
```

- `get_project_info` 的 `counts`：cubes / meshes / groups / textures / outliner_elements。优化前后各记一次。
- 导出的 json：元素数、面数、每个 texture 的引用次数。编辑器计数和导出计数要分开报。
- `get_average_fps` 只测编辑器的渲染循环，不代表游戏帧率。

## 报告口径

交付时报三类成本，不要合成一个"性能提升了多少"：

| 类别 | 来源 | 能证明什么 |
|---|---|---|
| 编辑组件/面数 | `get_project_info`、导出 json | 项目复杂度 |
| 贴图像素/帧数 | `list_textures`、贴图尺寸 | 材质与显存压力 |
| 游戏内表现 | 客户端实测 | 只有这项能说 FPS |

没测的写"未测量"。用"编辑器不卡了"代替游戏性能结论，是这套流程里最常见的假交付。

