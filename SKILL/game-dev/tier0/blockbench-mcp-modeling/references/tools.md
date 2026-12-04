# 工具地图

插件 1.10.1 在 docs/api.json 里声明 147 个工具，但**连接时只暴露当前格式与项目内容可用的子集**。本机实测：无项目 17 个；java_block 无贴图 60 个；带贴图 68 个。先 `get_capabilities`/`list_modes`/`list_export_formats`，再决定能做什么。

**注册 ≠ 可用。** 不要拿分类标签当结论：真实判据是 `bb_client.py tools` 这次返回了哪些名字，没有就是没启用。下面表里的 experimental 只说明参数面窄，能不能调仍要看当前项目。

插件把 91 个工具标成 experimental，连 `export_model`、`create_texture`、`save_checkpoint`、`set_cube_uv` 也在内。下表只在真正踩过边界的地方标 experimental，没标的行不代表官方 stable，只代表这条命令在本机跑通过。

这里只列建模会真正用到的工具，不是 147 个的全量清单；要看当前连接实际暴露的全部工具名，跑 `python scripts/bb_client.py tools`，按当前格式筛过再决定。


## 项目与现场

| 工具 | 用途 | 备注 |
|---|---|---|
| `create_project` | 建项目，`name` + `format`（`java_block`/`bedrock`/`bedrock_block`/`free`…） | 未知 format 会回可用列表 |
| `get_project_info` | 格式、UUID、贴图分辨率、组件计数、顶层组 | 每轮改完都读一次，数字就是进度 |
| `get_average_fps {duration_ms}` | 读编辑器渲染循环的平均帧率 | 只代表编辑器，不是游戏 FPS |
| `list_modes` / `set_mode` | 看/切 edit、paint、display、animate | animate 是否可用取决于格式 |
| `save_checkpoint {name}` / `undo` / `get_undo_stack` | 现场回退 | checkpoint 是历史标记，不是磁盘备份 |
| `trigger_action` | 触发 Blockbench 原生 action | 插件原文：The native action owns Undo；不同 action 行为不同，触发后先 `get_undo_stack` 再继续 |
| `risky_eval` | 执行任意 JS | 不建 Undo 项；能不用就不用 |
| `get_capabilities` | 版本、环境、格式能力 | 排障第一站 |

## 几何

| 工具 | 用途 |
|---|---|
| `place_cube` | 一次调用放一批 cube。元素字段以真实 schema 为准：`name/from/to/origin/rotation/inflate/uv_offset/mirror_uv/shade/shade_direction_override/light_emission`；贴图用 `apply_texture` 单独绑 |
| `modify_cube` | 按 ID 改尺寸、旋转、auto UV |
| `remove_element` / `duplicate_element` / `rename_element` | 增删改名，批量清理靠这几个 |
| `add_group` / `list_outline` | 分组与结构树；先看树再动手 |
| `find_elements_by_criteria` | 按名字/类型/范围找件，优化前先定位 |
| `knife_cut_cube` / `slice_cubes_to_block_grid` | 切分体块；experimental，切完要重查 UV |
| `inspect_block_bounds` | 对照 Bedrock 方块的 30×30×30 限制 |

Java 物品的坐标范围是 `-16…32`，超出会被格式限位拒绝（除非关掉 Size Limit）。建模前先确认格式，别把 Bedrock 的 16 格当通用。

## 贴图与 UV

| 工具 | 用途 |
|---|---|
| `create_texture` | 建贴图，`width/height` 16–4096 |
| `list_textures` / `get_texture` / `activate_texture` | 查、取图、切当前贴图 |
| `apply_texture` | `{id, texture, applyTo?}`：把贴图绑到指定元素，`id` 是 cube id |
| `get_cube_uv` / `set_cube_uv` | 读/写 box UV 偏移、逐面矩形、旋转、镜像 |
| `auto_uv_mesh` / `set_mesh_uv` / `rotate_mesh_uv` | 网格 UV（Bedrock/free 格式） |
| `texture_layer_management` | 5.2 的图层与图层组 |
| `paint_with_brush` / `gradient_tool` / `eraser_tool` / `color_picker_tool` | 走 Blockbench 原生笔刷，混合模式、镜像都生效 |
| `create_pbr_material` / `configure_material` / `list_materials` | PBR 只对支持的格式有意义，Java 客户端不吃 |

上色优先小图（16/32），共用色板和复用 UV，不要靠 4096 超采样掩盖布局问题。

## 截图与相机

| 工具 | 用途 | 坑 |
|---|---|---|
| `capture_screenshot` | 当前视口或离屏视图 → PNG | 窗口被遮挡时可能全黑 |
| `capture_app_screenshot` | 整个应用窗口 | 分辨率大，适合留证 |
| `create_offscreen_view` / `set_camera_angle` / `resize_offscreen_view` | 不动用户相机地出图 | experimental |
| `list_views` / `delete_offscreen_view` | 管理渲染目标 | 用完释放 |

三个视角（前/侧/斜）各一张，是判断轮廓的最低证据。

## 动画与骨骼（按格式）

- Bedrock 实体：`create_animation`、`manage_keyframes`、`animation_timeline`、`animation_graph_editor`、`bone_rigging`、`batch_keyframe_operations`。
- 骨架网格：`add_armature`、`add_armature_bone`、`set_vertex_weight`、`list_armatures`。
- Java 物品：没有 animate 模式，别承诺原生动画；用动画贴图或分帧几何，并把运行时限制写清楚。

## Display 与导出

| 工具 | 用途 |
|---|---|
| `enter_display_mode` / `get_display_transform` / `set_display_transform` | 第一/第三人称的位移、旋转、缩放 |
| `list_export_formats` | 列 codec、扩展名、是否可用（本机 java_block 下 16 个 codec） |
| `export_model` | `{codec_id, path, overwrite}`；codec 用 `list_export_formats` 的 id，导出后重新读文件核数 |
| `export_particle_pack` | Bedrock 粒子包 |

## 粒子（Bedrock）

`list_particle_presets`、`create_particle_effect`、`update_particle_effect`、`manage_particle_keyframes`、`add_locator`。只对 Bedrock/GeckoLib 有意义。

## 原生 UI

`emulate_clicks`、`fill_dialog`、`trigger_action`。只在原生工具确实没有对应能力时用，点错了会改到用户现场。

