# 建模流程（可执行版）

一条完整链路：参考 → 预算 → 灰模 → 轮廓验收 → 贴图/UV → 动效或 Display → 导出 → 自检。每一步都有可读的产物，不靠"我觉得差不多了"。

## 0. 开项目

```bash
python scripts/bb_client.py call create_project --json-file new-project.json
python scripts/bb_client.py call get_project_info
```

new-project.json：

```json
{"name": "dagger", "format": "java_block"}
```


format 先定：`java_block`（物品/方块）、`bedrock`（实体）、`bedrock_block`、`free`（通用网格）。格式决定了坐标范围、可用模式、可导出 codec——选错了后面全是返工。

## 1. 灰模：先只有形状

用 spec 文件批量放体块（`scripts/bb_build.py` 支持 `--dry-run` 先算数量）：

```json
{
  "name": "dagger-greybox",
  "format": "java_block",
  "cubes": [
    {"name": "handle", "from": [7, 0, 7], "to": [9, 4, 9], "origin": [8, 2, 8]},
    {"name": "pommel", "from": [7.5, -1, 7.5], "to": [8.5, 0, 8.5], "origin": [8, -0.5, 8]},
    {"name": "guard", "from": [4, 4, 7], "to": [12, 5, 9], "origin": [8, 4.5, 8]},
    {"name": "blade_low", "from": [7, 5, 7.5], "to": [9, 11, 8.5], "origin": [8, 8, 8]},
    {"name": "blade_high", "from": [7, 11, 7.5], "to": [9, 15, 8.5], "origin": [8, 13, 8]},
    {"name": "tip", "from": [7.5, 15, 7.5], "to": [8.5, 17, 8.5], "origin": [8, 16, 8]}
  ]
}
```

```bash
python scripts/bb_build.py examples/spec-dagger.json --into dagger
```

灰模阶段只看三件事：轮廓是否读得出功能、厚度是否成立、比例是否和参考一致。这时不要上色，颜色会掩盖形状问题。

## 2. 截图验收

```bash
python scripts/bb_client.py shot out/greybox-front.png
```

一个视角不够。至少三张：正面、侧面、斜 3/4。黑图先换 `capture_app_screenshot`（见 [工具地图](tools.md)）。

## 3. 贴图与 UV

```bash
python scripts/bb_client.py call create_texture --json-file tex.json      # {"name":"steel","width":16,"height":16}
python scripts/bb_client.py call apply_texture --json-file bind.json      # {"id":"<cube id>","texture":"steel"}
python scripts/bb_client.py call get_cube_uv --json-file cube.json        # {"id":"<cube id>"}
```

- 像素密度先定：普通表面 16 或 32，独享复杂花纹再上 64/128。一张图集 vs 多张小图要连材质批次一起算。
- java_block 默认是逐面 UV（box_uv=false）；要写 uv_offset 得先用 `set_cube_uv {id, box_uv:true}` 转成 box UV，否则偏移不生效。
- box UV 的偏移会随 cube 尺寸联动，改尺寸后重新 `get_cube_uv` 核对。
- 上色用硬边笔刷、少量中间色/亮色/暗色；不要靠自动柔边和噪点。

## 4. 动效：先看格式能给你什么

```bash
python scripts/bb_client.py call list_modes
```

本机 java_block 实测：`edit`/`paint`/`display` 可用，`animate` 不可用。这意味着"链齿转动"在 Java 物品里只能：动画贴图、分帧几何、或客户端扩展（ModelEngine 等）。**先把运行时限制说清楚，再决定做哪种**，不要交一个编辑器里能播、进游戏不动的动画。

Bedrock 实体走 `create_animation` + `manage_keyframes`，骨骼走 `bone_rigging`/`add_armature`。

## 5. Display：手里是什么样

```bash
python scripts/bb_client.py call enter_display_mode --json-file slot.json        # {"slot":"firstperson_righthand"}
python scripts/bb_client.py call get_display_transform --json-file slot.json
python scripts/bb_client.py call set_display_transform --json-file display.json   # {"slot":"firstperson_righthand","translation":[0,-2,0],"scale":[1,1,1]}
```

Java 常见槽位：`thirdperson_righthand`、`thirdperson_lefthand`、`firstperson_righthand`、`firstperson_lefthand`、`gui`、`ground`、`fixed`。调完截图存证。

## 6. 导出

```bash
python scripts/bb_client.py call list_export_formats
python scripts/bb_client.py call export_model --json-file export.json   # {"codec_id":"java_block","path":"C:/work/out/dagger.json","overwrite":true}
```

导出后重新打开 json 核对：元素数量、每个面的 uv、texture 引用、display 段。编辑器正常 ≠ 导出正常。

三个会直接报错的点：path 必须是绝对路径（相对路径被拒，目录先建好）；overwrite 默认 false；codec_id 写错会抛 `Codec "x" not found`，并列出可用 id——照报错改，别当成导出成功。

## 7. 迭代话术

- "链齿转向反了，应该是逆时针" —— 方向。
- "齿距再密一倍，但不要增加面数" —— 密度 + 约束。
- "散热格栅和机身是一体的，应该一起抖" —— 结构归属。
- "外观不变，把组件从 5200 压到 700 以内" —— 优化带验收条件。

一次一类问题，配截图圈注。改完立刻用 `get_project_info` 的计数和截图对比上一版。

