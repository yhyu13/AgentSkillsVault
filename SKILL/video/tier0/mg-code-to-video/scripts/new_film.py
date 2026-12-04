#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Scaffold a code-to-video project from the skill templates.

    python new_film.py ./my-film --style isometric --title "SMART CITY OS"
                        [--duration 10] [--fps 30]

The scaffold is fixed at 1920x1080 landscape. A vertical cut needs a re-layout,
not different numbers passed to the same coordinates.

Writes:
    index.html     deterministic canvas scaffold
    render.mjs     frame capture + ffmpeg mux
    audio.py       starter soundtrack
    cues.json      visual hit times, shared by picture and sound
    prompt.md      four-section prompt with the style preset filled in
    brief.md       one-page production brief

Refuses to write into a non-empty directory unless --force is given.
"""
import argparse
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TPL = os.path.join(ROOT, "templates")

STYLES = {
    "flat-vector": ("扁平矢量 Flat Vector",
                    "纯色大色块, 几何化角色, 弹性入场, 色块转场",
                    "Canvas 2D 或 SVG；形状层 + 缓动函数；避免位图素材"),
    "line-art": ("单线艺术 Line Art",
                 "等宽细线, 单色, 大负空间, 线条连续生长",
                 "SVG stroke-dasharray / dashoffset；线宽恒定 2–4 px"),
    "isometric": ("等轴 2.5D Isometric",
                  "30° 等角投影, 无透视灭点, 微缩场景, 楼体生长, 平行滑轨",
                  "Three.js OrthographicCamera 35.264°/45°；或 SVG SSR 矩阵"),
    "3d-render": ("三维渲染 3D Render",
                  "PBR 材质, 浅景深, 柔和棚拍布光, 克隆阵列",
                  "Three.js / Blender；PBR + HDRI + 软阴影；24 fps 电影感"),
    "cel-boil": ("逐帧手绘 Cel / Line Boil",
                 "线条逐帧微抖, 一拍二, smear 拖影, 纸纹底",
                 "Canvas 2D 逐帧绘制 + 每 2 帧随机化线稿；12 fps 节奏"),
    "collage": ("拼贴 Collage",
                "照片剪影白描边, 半调网点, 报纸纹理, 定格抽帧",
                "Canvas 2D + 图片抠图；12 fps 阶梯时序；半调滤镜"),
    "liquid": ("液态 Liquid",
               "波浪边缘转场, 拉丝滴落, metaball 融合, 有机曲线",
               "Canvas 2D 路径 + 模糊阈值做 metaball；SVG 遮罩波浪"),
    "morph": ("形变 Morph",
              "轮廓连续过渡, 中介形桥接, 形变伴随位移旋转",
              "Canvas 2D 路径插值或 flubber；顶点数对齐"),
    "bauhaus": ("包豪斯 Bauhaus",
                "基础几何形, 红黄蓝黑, 严格网格, 节拍驱动",
                "Canvas 2D 网格布局；easeInOutQuad 或匀速；禁用 overshoot"),
    "synthwave": ("80s 霓虹 Synthwave / VHS",
                  "霓虹辉光, 透视网格, 扫描线, RGB 色偏, 镀铬字",
                  "Canvas 2D 网格 + 双层辉光 + 后处理扫描线"),
    "aurora-glass": ("极光玻璃 Aurora & Glassmorphism",
                     "大色斑模糊漂移, 磨砂玻璃卡片, 1 px 高光描边, 慢呼吸",
                     "Canvas 2D 大圆 blur + 半透明卡片；20–40 秒漂移循环"),
    "hanazi": ("综艺花字 Variety Captions",
               "多层描边圆体, 高饱和撞色, 弹性 pop, 手绘符号",
               "Canvas 2D / DOM 文本；scale 0→1.15→1.0 约 8 帧"),
    "paperclip": ("贴纸科普 PaperClip Sticker Explainer",
                  "照片贴纸化, 蓝灰底, 扁平图标+精确图表, 大画布运镜",
                  "6000×3000 Canvas + 摄像机变换；SVG 图表；白描边 8–12 px"),
    "pixel": ("像素 Pixel Art",
              "有限色板, 最近邻缩放, 8–12 fps 精灵, 抖动渐变",
              "Canvas 2D imageSmoothingEnabled=false；steps() 时序"),
    "hud": ("科幻 HUD / FUI",
            "青橙线框, 锁定框, 雷达扫描, 等宽数据流",
            "SVG stroke 生长 + Canvas 叠加；conic-gradient 扫描"),
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--style", required=True, choices=sorted(STYLES))
    ap.add_argument("--title", default="Untitled Film")
    ap.add_argument("--duration", type=float, default=10.0)
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    # The scaffold is landscape 1920x1080 by design. A vertical cut needs a
    # re-layout, not a different set of numbers passed to the same coordinates.
    args.width, args.height = 1920, 1080

    proj = os.path.abspath(args.project)
    if os.path.isdir(proj) and os.listdir(proj) and not args.force:
        print("directory is not empty: %s (use --force to write anyway)" % proj)
        return 2
    os.makedirs(proj, exist_ok=True)

    for name in ("index.html", "render.mjs", "audio.py", "cues.json"):
        shutil.copyfile(os.path.join(TPL, "film", name), os.path.join(proj, name))
    # Ship the gate with the project so the quick-start runs from one directory.
    shutil.copyfile(os.path.join(HERE, "check_film.py"),
                    os.path.join(proj, "check_film.py"))

    idx = os.path.join(proj, "index.html")
    with open(idx, encoding="utf-8") as f:
        html = f.read()
    html = re.sub(r"window\.DEMO\s*=\s*\{[^}]*\};",
                  "window.DEMO = { width: %d, height: %d, fps: %d, duration: %s };"
                  % (args.width, args.height, args.fps, args.duration), html)
    with open(idx, "w", encoding="utf-8") as f:
        f.write(html)

    cues_path = os.path.join(proj, "cues.json")
    with open(cues_path, encoding="utf-8") as f:
        cues = json.load(f)
    cues["duration"] = args.duration
    cues["cues"] = [c for c in cues.get("cues", []) if float(c.get("t", 0)) < args.duration - 0.1]
    with open(cues_path, "w", encoding="utf-8") as f:
        json.dump(cues, f, ensure_ascii=False, indent=2)
        f.write("\n")

    style_name, signature, tech = STYLES[args.style]
    with open(os.path.join(TPL, "style-prompt.md"), encoding="utf-8") as f:
        prompt = f.read()
    for k, v in {
        "{{STYLE}}": style_name,
        "{{TITLE}}": args.title,
        "{{DURATION}}": str(args.duration),
        "{{FRAMES}}": str(int(round(args.duration * args.fps))),
        "{{WIDTH}}": str(args.width),
        "{{HEIGHT}}": str(args.height),
        "{{FPS}}": str(args.fps),
        "{{SIGNATURE}}": signature,
        "{{TECH}}": tech,
    }.items():
        prompt = prompt.replace(k, v)
    with open(os.path.join(proj, "prompt.md"), "w", encoding="utf-8") as f:
        f.write(prompt)

    brief = f"""# {args.title}

- 风格：{style_name}（`{args.style}`）
- 规格：{args.width}×{args.height}，{args.fps} fps，{args.duration} 秒，{int(round(args.duration * args.fps))} 帧
- 提示词：`prompt.md`（四段齐全，签名特征不要删）
- 目标：先让静帧成立，再让运动成立，最后让声音落点成立。

## 下一步

```bash
export NODE_PATH="$(npm root -g)"
node render.mjs . --stills 0.5,2
python audio.py
node render.mjs . --audio out/audio.wav
python check_film.py out/video.mp4 --expect-duration {args.duration}
```

先看 `out/stills/` 里的图。字挤、色脏、主体偏，在这里改，不要等到全片渲染完。
"""
    with open(os.path.join(proj, "brief.md"), "w", encoding="utf-8") as f:
        f.write(brief)

    print("scaffolded %s" % proj)
    print("style: %s" % style_name)
    print("next: cd \"%s\" && export NODE_PATH=\"$(npm root -g)\" && node render.mjs . --stills 0.5,2,4.5" % proj)
    return 0


if __name__ == "__main__":
    sys.exit(main())
