# 无声失败清单

这些问题的共同点：模型能加载，看起来也对，但进游戏少东西。按出现频率排。

## 1. 手持物、鞘翅、背包全不显示

**原因**：导出时关了 export_empty_groups。YSM-Utils-Plugins 默认开，关掉后保存会把空定位骨骼整棵剪掉。

**证据**：默认包 64 根骨骼里有 30 根空骨骼，26 根是定位组 / 关节。

**处理**：打开 export_empty_groups 重新导出；或对已有包跑：

~~~bash
python scripts/check_ysm_pack.py pack --fix -o pack.fixed
~~~

--fix 会把缺失的 A 级定位组补成空骨骼，父级按表挂好。补完仍要进游戏看位置对不对。

## 2. 只有一只手不显示物品

**原因**：定位组父级挂错，或名字被改成 LeftHand_Locator / leftHandLocator。

**处理**：名字大小写与拼写逐字对照 A 级表；父级必须是 LeftHand / RightHand。

## 3. 模型悬空或陷进地面

**原因**：原点不在脚底，或 height_scale 被改。

**处理**：最低 cube 的 Y 归到 0；height_scale 回 0.7，再看包围盒高是否在 1.4–2.3 格。

## 4. 贴图上下颠倒或错位

**原因**：混用 box UV 与 per-face UV；手写 up/down 面没按 Bedrock 约定翻转。

**处理**：统一 per-face UV，交给 Blockbench 导出；不要手改 JSON 的 up/down。

## 5. 第一人称手臂不显示

**原因**：arm.json 的根不是 LeftArm / RightArm，或带着 Root，或旋转没归零。

**处理**：只保留两条手臂根，旋转归零、垂直向下；可加 Background。

## 6. 游戏模型列表里没有这个包

**原因**：ysm.json 不在包根、spec 不是 2、files.player.model.main 路径错。

**处理**：先跑校验器；zip 里如果多套了一层文件夹，要么改包结构，要么让校验器剥前缀（它会自动剥单层）。

## 7. 默认动画错位

**原因**：改了 B 级层级或骨骼名（Root / MAllBody / AllBody / UpBody / UpperBody）。

**处理**：动画兼容比改名重要；要原创骨骼就自己配动画，别指望默认动画适配。

## 8. 模型比别人高一头

**原因**：按 32 单位做，或把 height_scale 当成几何缩放。

**处理**：默认模型几何高 43.3 单位；height_scale 0.7 是运行时缩放，不是建模缩放。

## 9. 贴图糊、脸只有几像素

**原因**：128×128 里没有做分区预算，脸和头发抢同一块。

**处理**：用 brief.py 生成的贴图预算表；眼睛不超过 4×3 像素。

## 10. 多 geometry 只显示一个

**原因**：一个模型文件里塞了多个 geometry。

**处理**：拆成 main.json 与 arm.json / 投掷物文件；校验器会给 W_MULTI_GEOMETRY。
