#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Compile a character card into a one-shot YSM generation brief.

    python brief.py character.json --out briefs/
    python brief.py character.json --check

Three files come out: a Markdown contract, a Chinese prompt, an English prompt.
The contract is the point. A prompt without the bone list, texture budget and
acceptance command is a wish, and wishes come back with renamed locators.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
from pathlib import Path

ATTACHMENTS = {
    "backpack": ("BackpackLocator", "UpperBody"),
    "elytra": ("ElytraLocator", "UpperBody"),
    "sword": ("BladeLocator", "RightHand"),
    "sheath": ("SheathLocator", "LeftHand"),
    "pistol": ("PistolLocator", "UpBody"),
    "rifle": ("RifleLocator", "UpperBody"),
}

BASE_BONES = [
    ("Root", "-", "按脚底中心"),
    ("MAllBody", "Root", "结构"),
    ("AllBody", "MAllBody", "结构"),
    ("UpBody", "AllBody", "结构"),
    ("UpperBody", "UpBody", "躯干"),
    ("AllHead", "UpperBody", "整头"),
    ("Head", "AllHead", "头部；游戏自动加视角摆动"),
    ("ViewLocator", "Head", "第一人称视角高度"),
    ("Arm", "UpperBody", "手臂容器"),
    ("LeftArm", "Arm", "左上臂"),
    ("LeftForeArm", "LeftArm", "左小臂"),
    ("LeftHand", "LeftForeArm", "左手"),
    ("LeftHandLocator", "LeftHand", "主手物品定位"),
    ("RightArm", "Arm", "右上臂"),
    ("RightForeArm", "RightArm", "右小臂"),
    ("RightHand", "RightForeArm", "右手"),
    ("RightHandLocator", "RightHand", "副手物品定位"),
    ("DownBody", "AllBody", "结构"),
    ("Leg", "DownBody", "腿容器"),
    ("LeftLeg", "Leg", "左大腿"),
    ("LeftLowerLeg", "LeftLeg", "左小腿"),
    ("LeftFoot", "LeftLowerLeg", "左脚"),
    ("RightLeg", "Leg", "右大腿"),
    ("RightLowerLeg", "RightLeg", "右小腿"),
    ("RightFoot", "RightLowerLeg", "右脚"),
]

ATLAS = [
    ("头部与脸", 0, 0, 48, 32),
    ("头发与配件", 48, 0, 48, 48),
    ("躯干", 0, 32, 32, 32),
    ("双臂", 32, 32, 32, 48),
    ("双腿", 64, 48, 32, 48),
    ("装备与备用", 96, 0, 32, 48),
]


class CardError(ValueError):
    pass


def load_card(path):
    if not Path(path).is_file():
        raise CardError("card file not found: %s" % path)
    try:
        card = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except Exception as e:
        raise CardError("character.json is not valid JSON: %s" % e)
    return validate_card(card)


def validate_card(card):
    if not isinstance(card, dict):
        raise CardError("character.json must be an object")
    name = str(card.get("name") or "").strip()
    if not name:
        raise CardError("name is required")
    palette = card.get("palette") or []
    if not isinstance(palette, list) or not (1 <= len(palette) <= 8):
        raise CardError("palette must be a list of 1-8 colours")
    for c in palette:
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", str(c)):
            raise CardError("palette colour %r is not #RRGGBB" % c)
    att = card.get("attachments") or []
    if not isinstance(att, list):
        raise CardError("attachments must be a list")
    for a in att:
        if a not in ATTACHMENTS:
            raise CardError("unknown attachment %r (choose from %s)" % (a, ", ".join(sorted(ATTACHMENTS))))
    for key in ("silhouette", "style"):
        if not str(card.get(key) or "").strip():
            raise CardError("%s is required" % key)
    return card


def slugify(name):
    s = re.sub(r"[^0-9A-Za-z\u4e00-\u9fff]+", "-", name).strip("-")
    return s or "character"


def _proportions(card):
    p = card.get("proportions")
    if not isinstance(p, dict) or not p:
        return "默认（头 1.0 / 躯干 1.0 / 腿 1.2）"
    return " / ".join("%s %s" % (k, v) for k, v in p.items())


def bone_rows(card):
    rows = list(BASE_BONES)
    for a in card.get("attachments") or []:
        bone, parent = ATTACHMENTS[a]
        rows.append((bone, parent, "挂点：%s" % a))
    return rows


def render_brief(card):
    name = card["name"]
    pal = "、".join(card["palette"])
    att = card.get("attachments") or []
    lines = [
        "# %s · YSM 一轮生成合同" % name,
        "",
        "## 目标",
        "",
        "把参考图做成一个能被 Yes Steve Model 加载的 Minecraft 玩家模型。",
        "生成器负责形状、体块、配色与贴图排布；这份合同负责它不会主动记住的部分。",
        "",
        "## 输入",
        "",
        "| 项 | 值 |",
        "|---|---|",
        "| 角色 | %s |" % name,
        "| 轮廓 | %s |" % card["silhouette"],
        "| 风格 | %s |" % card["style"],
        "| 主色 | %s |" % pal,
        "| 挂件 | %s |" % ("、".join(att) if att else "无"),
        "| 比例 | %s |" % _proportions(card),
        "| 备注 | %s |" % (str(card.get("notes") or "无").strip() or "无"),
        "| 参考图 | 正面、侧面、背面三视图；没有三视图时至少一张正面 + 一张侧面 |",
        "",
        "## 输出契约",
        "",
        "| 项 | 必须 |",
        "|---|---|",
        "| 几何 | Bedrock geometry 1.12.0+，单文件 models/main.json |",
        "| 贴图 | 128×128 PNG，per-face UV，不做平滑 |",
        "| 坐标 | 1 单位 = 1/16 格，原点在脚底中心，Y 向上 |",
        "| 身高 | 几何高 43 单位左右；height_scale 0.7 |",
        "| 根骨骼 | 只有一个 Root |",
        "| 打包 | 包根 ysm.json，spec 为 2，files.player.model.main 指向主模型 |",
        "",
        "## 骨骼清单（名字不能改）",
        "",
        "| 骨骼 | 父级 | 作用 |",
        "|---|---|---|",
    ]
    for b, p, why in bone_rows(card):
        lines.append("| %s | %s | %s |" % (b, p, why))
    lines += [
        "",
        "## 贴图预算（128×128）",
        "",
        "| 区域 | x | y | 宽 | 高 |",
        "|---|---|---|---|---|",
    ]
    for label, x, y, w, h in ATLAS:
        lines.append("| %s | %d | %d | %d | %d |" % (label, x, y, w, h))
    lines += [
        "",
        "脸只分到 48×32，眼睛不要超过 4×3 像素；发丝用色块分区，不画单像素噪点。",
        "",
        "## 三遍收敛",
        "",
        "1. **轮廓**：只出体块比例与朝向。不改脸，不加装备。",
        "2. **细节**：脸、眼睛、发型分区、主色块。不动骨骼名与贴图尺寸。",
        "3. **挂点**：按骨骼清单补空定位组与配件。不改轮廓。",
        "",
        "每一遍结束都跑：",
        "",
        "    python scripts/check_ysm_pack.py <包目录>",
        "",
        "## 验收",
        "",
        "- [ ] 校验器 0 error；warning 逐条有解释。",
        "- [ ] 空手站立与行走，脚贴地，默认动画不错位。",
        "- [ ] 主手、副手各持一件，物品在掌心。",
        "- [ ] 穿鞘翅、背背包、切第一人称，三处都显示。",
        "",
        "## 禁止",
        "",
        "- 不要重命名或删除清单里的任何骨骼。",
        "- 不要把空定位组导出掉（export_empty_groups 必须开）。",
        "- 不要用多张贴图拼一个 geometry。",
        "- 不要把参考图里的文字直接画进贴图。",
        "",
    ]
    return "\n".join(lines)


def render_prompt(card, lang):
    name = card["name"]
    pal = ", ".join(card["palette"])
    att = card.get("attachments") or []
    bones = "; ".join("%s(%s)" % (b, p) for b, p, _ in bone_rows(card))
    if lang == "zh":
        return "\n".join([
            "你是 Minecraft 玩家模型建模师，输出一个 Yes Steve Model（YSM）可加载的角色。",
            "",
            "【输入】参考图三视图；角色名 %s；轮廓：%s；风格：%s；主色：%s；挂件：%s；比例：%s；备注：%s。" % (
                name, card["silhouette"], card["style"], pal, "、".join(att) or "无",
                _proportions(card), str(card.get("notes") or "无")),
            "",
            "【输出】Bedrock geometry 1.12.0，单 geometry，128×128 per-face UV 贴图；原点在脚底中心，1 单位 = 1/16 格，几何高约 43 单位。",
            "",
            "【骨骼】必须逐字使用这些名字与父级：%s。" % bones,
            "",
            "【贴图】128×128 分区：脸 48×32，头发 48×48，躯干 32×32，双臂 32×48，双腿 32×48，装备 32×48。眼睛不超过 4×3 像素。",
            "",
            "【分三遍】1 只做轮廓与比例；2 做脸、发型与主色；3 补空定位组与挂件。每遍结束先自查骨骼名，再改其他。",
            "",
            "【禁止】不改骨骼名；不删空定位组；不新增会抢默认动画的骨骼；不把多张贴图塞进一个 geometry；不在贴图上写字。",
            "",
            "【交付】main.json + default.png + ysm.json（spec 2，files.player.model.main 指向 main.json）。",
        ])
    return "\n".join([
        "You are a Minecraft player-model builder. Produce a character that loads in Yes Steve Model (YSM).",
        "",
        "INPUT: three-view reference; name %s; silhouette: %s; style: %s; palette: %s; attachments: %s; proportions: %s; notes: %s." % (
            name, card["silhouette"], card["style"], pal, ", ".join(att) or "none",
            _proportions(card), card.get("notes") or "none"),
        "",
        "OUTPUT: Bedrock geometry 1.12.0, one geometry, 128x128 per-face UV texture; origin at the feet centre; 1 unit = 1/16 block; about 43 units tall.",
        "",
        "BONES: use these exact names and parents: %s." % bones,
        "",
        "TEXTURE: 128x128 with face 48x32, hair 48x48, torso 32x32, arms 32x48, legs 32x48, gear 32x48. Eyes no larger than 4x3 pixels.",
        "",
        "PASSES: 1 silhouette and proportion only; 2 face, hair and main colours; 3 empty locator groups and attachments. Re-check bone names after every pass.",
        "",
        "FORBIDDEN: renaming bones, deleting empty locator groups, adding bones that steal default animations, multiple textures in one geometry, text baked into the texture.",
        "",
        "DELIVER: main.json, default.png, ysm.json (spec 2, files.player.model.main -> main.json).",
    ])


def compile_card(card, outdir):
    out = Path(outdir)
    if out.exists() and not out.is_dir():
        raise CardError("--out must be a directory, but a file exists there: %s" % out)
    out.mkdir(parents=True, exist_ok=True)
    slug = slugify(card["name"])
    brief = out / ("%s.brief.md" % slug)
    zh = out / ("%s.prompt.zh.txt" % slug)
    en = out / ("%s.prompt.en.txt" % slug)
    brief.write_text(render_brief(card), encoding="utf-8")
    zh.write_text(render_prompt(card, "zh"), encoding="utf-8")
    en.write_text(render_prompt(card, "en"), encoding="utf-8")
    return [brief, zh, en]


def selftest():
    card = {
        "name": "Selftest Hero",
        "silhouette": "短披风，宽肩，窄腿",
        "style": "像素风，低饱和",
        "palette": ["#1b1f2a", "#e8e2d0", "#c0563f"],
        "attachments": ["backpack", "elytra"],
    }
    failures = []
    with tempfile.TemporaryDirectory() as td:
        files = compile_card(validate_card(card), td)
        texts = [f.read_text(encoding="utf-8") for f in files]
        brief = texts[0]
        for needle in ("LeftHandLocator", "RightHandLocator", "BackpackLocator", "128×128", "check_ysm_pack.py"):
            if needle not in brief:
                failures.append("brief missing %s" % needle)
        for needle in ("LeftHandLocator", "RightHandLocator", "BackpackLocator", "LeftArm", "RightFoot"):
            if needle not in texts[1]:
                failures.append("zh prompt missing bone %s" % needle)
        if "BEDROCK" not in texts[2].upper():
            failures.append("en prompt missing output contract")
        for bad, why in (
            (dict(card, palette=["red"]), "palette"),
            (dict(card, attachments=["hat"]), "attachment"),
            (dict(card, name=""), "name"),
        ):
            try:
                validate_card(bad)
                failures.append("bad card accepted (%s)" % why)
            except CardError:
                pass
    if failures:
        print("SELFTEST FAIL")
        for f in failures:
            print("  -", f)
        return 1
    print("SELFTEST PASS brief cases=6")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="Compile a YSM one-shot generation brief")
    ap.add_argument("card", nargs="?", help="character.json")
    ap.add_argument("--out", default="briefs", help="output directory (default: briefs)")
    ap.add_argument("--check", action="store_true", help="validate the card only")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)

    if args.selftest:
        return selftest()
    if not args.card:
        ap.print_help()
        return 2
    try:
        card = load_card(args.card)
    except CardError as e:
        print("CARD ERROR: %s" % e, file=sys.stderr)
        return 1
    if args.check:
        print("CARD OK %s" % card["name"])
        return 0
    try:
        files = compile_card(card, args.out)
    except CardError as e:
        print("CARD ERROR: %s" % e, file=sys.stderr)
        return 1
    print("WROTE %d files" % len(files))
    for f in files:
        print("  " + str(f))
    return 0


if __name__ == "__main__":
    sys.exit(main())
