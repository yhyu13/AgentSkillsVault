# 错误码对照

check_ysm_pack.py 输出的每个 code 都在这里。error 阻断交付，warning 要解释。

## Errors

| code | 含义 | 常见原因 |
|---|---|---|
| E_YSMCONFIG | 包根没有 ysm.json | 放进子目录了；zip 里多套了一层且不是单层 |
| E_JSON | 文件不是合法 JSON | 手改坏了；复制了注释 |
| E_SPEC | spec 不是数字 2 | 旧包；写成了字符串 "2" |
| E_METADATA | metadata.name 缺失 | 从模板删掉了 |
| E_MODEL_MISSING | files.player.model.main 缺失或文件不存在 | 路径写错；模型没放进来 |
| E_SCALE | height_scale 不是数字或超出 0.05–2 | 手填了百分比 |
| E_FORMAT | 不是 Bedrock geometry 或版本低于 1.12.0 | 用了 old format；文件放错 |
| E_NO_BONES | geometry 没有 bones | 空模型；导出失败 |
| E_EMPTY_GEOMETRY | 有骨骼但没有任何 cube | 只建了骨架；导出漏了方块 |
| E_PARENT_TYPE | parent 不是字符串 | 手写 JSON 写成了对象 |
| E_BONE_NAME | 有骨骼没有 name | 手写 JSON |
| E_BONE_DUPLICATE | 同一个 geometry 里骨骼重名 | 复制粘贴 |
| E_BONE_MISSING | A 级必需骨骼缺失 | 改名；导出剪掉空组 |
| E_LOCATOR_PARENT | 手部定位组父级不是 LeftHand / RightHand | 挂到 Arm 或结构骨骼 |
| E_PARENT_MISSING | 骨骼的 parent 指向不存在的骨骼 | 删了父骨骼；改名 |
| E_TEXTURE_MISSING | 贴图文件不存在 | 路径错；没打包 |
| E_TEXTURE_FORMAT | 贴图不是 PNG | 用了 jpg / webp |
| E_TEXTURE_SIZE | 贴图尺寸与 geometry 声明不一致 | 改成 64×64 但没改声明 |
| E_ARM_MISSING | 声明了 arm.json 但文件不存在 | 路径错 |
| E_ARM_ROOT | 手臂模型缺 LeftArm / RightArm 根 | 保留了 Root |

## Warnings

| code | 含义 | 要不要处理 |
|---|---|---|
| W_LICENSE | license 为空 | 发布前补 |
| W_MULTI_GEOMETRY | 一个文件多个 geometry | 拆文件 |
| W_BONE_DUPLICATE_GEO | 跨 geometry 同名骨骼 | 确认只加载第一个是否符合预期 |
| W_BONE_OPTIONAL | 可选挂点缺失 | 需要该装备就补 |
| W_LOCATOR_PARENT | 挂点父级偏离默认模型 | 位置不对就调 |
| W_PARENT_MISSING | 非关键骨骼父级缺失 | 检查动画是否受影响 |
| W_TEXTURE | files.player.texture 为空 | 补贴图 |
| W_UV_RANGE | UV 面越界 | 重排贴图 |
| W_HEIGHT | 估算身高不在 1.4–2.3 格 | 调包围盒或 height_scale |
| W_ORIGIN | 最低 cube 不在 Y=0 | 原点不在脚底 |
| W_ARM_ROOT | arm.json 里还有 Root | 按默认指南删掉 |
| W_HIERARCHY | 默认层级缺失或偏离 | 默认动画会错位 |

## 退出码

| 码 | 含义 |
|---|---|
| 0 | 没有 error（warning 允许） |
| 1 | 有 error |
| 2 | 用法错误：缺参数、包路径不存在、--fix 缺 -o、zip 条目路径穿越 |
