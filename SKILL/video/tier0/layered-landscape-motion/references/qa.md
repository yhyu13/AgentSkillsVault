# 固定机位区域检查

用检查器定位「主体在漂」或「瀑布被做成静态贴图」。输入是实际导出的 MP4 和一份区域清单。清单可用 [示意版清单](../assets/demo-regions.json) 作起点。Python 3 和 FFmpeg 在 PATH 即可运行，脚本通过参数数组调用 FFmpeg。

```text
python scripts/check_motion.py sample.mp4 assets/demo-regions.json
```

在实际屏幕上圈干燥岩脊作为 `stable`，把要验证的水纹和雾边分别圈作 `moving`。矩形按画幅归一化，`box` 为 [左, 上, 宽, 高]。避开落版、遮挡和纯背景。示例清单对应随包 Canvas 画幅，换参考片或改构图时重圈。`limit` 是相邻采样帧对的平均绝对灰阶差阈值（0–255）。固定区检查不高于阈值，动态区检查不低于阈值。默认每秒采样 4 帧，两帧间隔为 0.25 秒。用样片的压缩噪声、对比度和运动速度校准阈值。

JSON 输出给出采样数、区间、每个框的实测值与通过状态。退出 0 表示所有区域满足清单；退出 1 表示存在未达标区域；退出 2 表示配置或解码失败。需要同时看连续运动、水花落点、雾的前后遮挡以及视频真实时长。瞬时亮度变化会被计入，移动相机、叠字幕、淡入淡出、剪辑或会经过定位区的粒子都可能污染分类；这时改采样区间或用相对锚点人工核验。

`--start` 和 `--seconds` 可指定同一镜头的片段，`--fps` 可换采样密度（1–120，接受 `30`、`60` 或 `30000/1001`），换密度后重新校准阈值。校验先解码所选区间；没有足够帧会退出 2。采样序列的均值无法判断瞬时跳变，有循环要求时再运行下方接缝检查。

## 跑通随包样片

直接打开 `assets/demo.html` 预览。下面用随包的 [Canvas 导出脚本](../scripts/render_demo.py) 直接输出 H.264 MP4，依赖 Python 3.10+、`PATH` 上带 libx264 的 FFmpeg 和 [固定版本的 Playwright](../scripts/requirements-render.txt)。在 Skill 文件夹中用同一个 Python 环境运行。已有项目虚拟环境时可在其中安装，首次安装包和浏览器需要联网。

```text
python -m pip install -r scripts/requirements-render.txt
python -m playwright install chromium
python scripts/render_demo.py assets/demo.html demo.mp4
python scripts/check_motion.py demo.mp4 assets/demo-regions.json --seconds 12 --fps 24 --loop
```

导出脚本读取自包含 HTML 的 `canvas#stage`，在 `window.READY` 后按 `window.DUR`、`window.render(t)` 和帧率从 Canvas 取帧。样片默认 12 秒、24 fps、288 帧。更改画面时保持 Canvas 宽高为偶数，使用数据地址嵌入图片，并让 `render(t)` 同步完成绘制。同名 MP4 在新文件编码成功后替换。已有 Motion Showreel 时，也可通过它调用同一个 `render(t)` 逐帧导出，随后运行同一检查。

## 检查循环的接缝与停顿

`--loop` 按完整视频长度采样，要求指定长度乘采样率为整数。分数帧率用「帧数 ÷ 帧率」换算 `--seconds`，保留至少 6 位小数。固定帧率的成片用原生帧率采样。每个框的 `seam_limit` 是末帧到首帧的差值上限。另可设 `seam_max_step` 检查接缝前三个过渡、末到首与接缝后三个过渡中是否有局部闪帧。持续运动的 `moving` 框可再设 `seam_min_step`，用同一窗口检查重复首帧填尾之类的停顿。启用其中任一项需要至少 7 帧。

用成片的正常过渡、重复帧和闪帧反例校准。雾景要沿实际动雾边缘重圈，从 `approaching_seam`、`leaving_seam`、`lowest_seam_step` 和 `highest_seam_step` 找到异常靠近哪一侧。允许停驻或在接缝转向的动层可以省略下限，按分镜检查两侧连续帧。查看方向、遮挡和未选中的动层，以及局部窗口之外的中段运动。

用 `ffprobe -v error -show_entries format=duration:stream=codec_type,duration,avg_frame_rate,nb_frames -of json sample.mp4` 核对实际容器时长、画面帧率和各轨时长。区域检查只解第一条视频轨。要求音画同时循环时，另在实际播放中试听音轨最后到开头的接缝，并检查音轨是否把容器拖长。
