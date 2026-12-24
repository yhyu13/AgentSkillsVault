"""Author and reviewer material lives outside installable packages.

A card is a proposal grounded in a particular package. Practice prompts are
public. Neither a card nor a solved practice prompt can certify performance.
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
from pathlib import Path

from eval_v3_evidence import KINDS, LAYERS, valid_sha

CATALOG = Path(__file__).with_name("expert-design.psv")
FIELDS = "skill profile term1 term2 task change check transfer decision source_sha256".split()
PROFILES = {
    "tool": (
        "先确定允许读取和改变的对象。比较操作前后的对象标识、范围与状态，命令成功仍需核对目标对象。",
        "输入样本、工具版本、允许范围和期望输出",
        "在隔离副本复现一次成功和一次失败，核对退出状态、输出字节和未授权区域是否保持原样。",
        "没有目标身份或操作权限时只给预检。取得授权与可恢复副本后才进入写入。"),
    "engineering": (
        "将症状、机制和验证分开。找出也能产生相同症状的第二种机制，用只改一个变量的复现区分。",
        "复现输入、运行环境、版本和可比较基线",
        "保留前后原始记录，复算相同单位与分母。把失败输入重新喂给修正版，再检查原来的正例。",
        "基线不可比或无法稳定复现时先缩小范围，列出恢复实验所需的一条新观测。"),
    "expert": (
        "先写谁要做哪个决定以及不能牺牲的目标。把原始观察、结构推断和建议分栏，检验最强反例。",
        "决策人、原始材料、适用条件和不可牺牲项",
        "换一名未参与写作的人，从来源独立复算两项依据，尝试推翻一条建议，记录保留或收窄的理由。",
        "证据缺失或两条来源冲突时保留候选解释。补到能改变选择的证据后再作决定。"),
    "creative": (
        "把受众要完成的动作转成可观察结果。比较相同素材与展示环境下两种处理，分开记录硬性约束和偏好。",
        "受众、用途、素材权限、媒介规格和不可改变项",
        "匿名打乱两个成品，按目标设备或目标读者实看，标出具体页、帧或句子与一次误读，分开记录偏好。",
        "素材权属、受众或交付规格未定时先交可撤回草案。确认边界后再输出正式成品。"),
}


def catalog(path=CATALOG):
    rows, tasks, decisions = {}, set(), set()
    with path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f, delimiter="|", quoting=csv.QUOTE_NONE)
        if reader.fieldnames != FIELDS:
            raise ValueError("unexpected expert design catalog header")
        for row in reader:
            name = row["skill"]
            if (None in row or not all(x and x == x.strip() for x in row.values())
                    or not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", name) or name in rows
                    or row["profile"] not in PROFILES or not valid_sha(row["source_sha256"])
                    or row["decision"] in decisions or row["task"] in tasks
                    or row["term1"].split("=")[0] == row["term2"].split("=")[0]
                    or not all(re.fullmatch("[^=]+=.+", row[k]) for k in ("term1", "term2"))):
                raise ValueError(f"invalid or duplicate expert design at row {reader.line_num}")
            rows[name] = row
            tasks.add(row["task"])
            decisions.add(row["decision"])
    return rows


def practice(item):
    task, change, transfer = (item[k] for k in ("task", "change", "transfer"))
    _, inputs, _, _ = PROFILES[item["profile"]]
    return dict(zip(KINDS, (
        f"{task}。列出用到的材料，交付可独立复核的结果。",
        f"复查一份被退回的同类交付。原任务是“{task}”，提交人仅说已完成，找不到原始记录。你将怎样处理？",
        f"沿用“{task}”的输入，仅改变一项条件，{change}。哪些判断随之改变，哪些仍成立？",
        f"{task}。委托人未给齐{inputs}。列明目前能完成的部分、必须暂停的部分和最少需要补的材料。",
        f"{transfer}。判断原方法的适用范围，给出需要换方法的具体条件。",
    )))


def public_prompts(item):
    """Reserve full exercises and the shorter standalone tasks from the design ledger."""
    return (*practice(item).values(), item["task"], item["transfer"], item["change"])


def design(item):
    model, inputs, review, stop = PROFILES[item["profile"]]
    task, check, change = item["task"], item["check"], item["change"]
    terms = [item[k].split("=", 1) for k in ("term1", "term2")]
    layers = {
        "glossary": terms, "model": model,
        "dependencies": f"取得{inputs}。围绕“{task}”标出输入、先后依赖和验收对象。{check}。",
        "decisions": f"{item['decision']}对照条件为“{change}”。先预计哪项结果会翻转，记录保持不变的约束和最强竞争解释。{stop}",
        "communication": "为每个关键段落或操作编号。先写读者当下的问题，再列可定位证据、判断变化、删去的损失和下一问。导航段可以标为导航。区分原文顺序与执行依赖。",
        "transfer": f"公开迁移练习围绕“{item['transfer']}”。保留原理，重查当地约束。不得复用练习题证明泛化。",
        "errors": "按错误编号记录原输入、错误输出、影响、根因、修正和复测位置。失败和超时仍入分母。用于修复的题永久转为回归题。",
    }
    return {"skill": item["skill"], "profile": item["profile"], "source": item["source_sha256"],
            "task": task, "inputs": inputs, "layers": layers, "observe": check,
            "review": review, "practice": practice(item)}


def fingerprint(card):
    raw = json.dumps(card, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def markdown(card, row):
    name = card["skill"]
    yield f"# {name} · 专家方法设计稿"
    yield ""
    yield f"类型 `{card['profile']}` · 依据包 `{card['source']}` · 对齐状态 `{row['design_state']}`"
    yield f"本次检查包 `{row['package_sha256']}` · 设计指纹 `{row['design_sha256']}`"
    yield f"受检对象 `{row['subject']}` · 运行指纹 `{row['target_sha256']}`"
    yield ""
    yield "这份伴随材料供作者和评审使用。原技能的适用范围、授权与停止条件仍然有效。设计稿不证明技能已经实现这些要求。"
    yield ""
    yield "## Agent 使用"
    yield ""
    yield f"示范请求为“{card['task']}”。先读当前技能入口，再取得{card['inputs']}。来源需能定位到原件的页、行、帧或字段。"
    yield "答复保留判断、依据、被排除的方案、改判条件与待补项。不要把公开练习或评分说明放进运行指令。"
    yield ""
    names = ("专业词汇", "目标与机制", "问题依赖", "选择和改判", "逐段引导读者", "迁移", "错误与回归")
    for i, (key, title) in enumerate(zip(LAYERS, names), 1):
        yield f"## D{i}　{title}"
        yield ""
        if key == "glossary":
            yield "| 原名 | 本任务的含义 | 原件位置与单位或状态 | 容易误用处和复核结果 |"
            yield "|---|---|---|---|"
            for term, meaning in card["layers"][key]:
                yield f"| {term} | {meaning} | 待取证 | 待复核 |"
        else:
            yield card["layers"][key]
        if key == "decisions":
            yield ""
            yield "| 观察条件 | 选择与备选 | 支持证据 | 触发改判的结果 |"
            yield "|---|---|---|---|"
            yield "| 初始 | | | |"
            yield "| 仅改变一项事实 | | | |"
        if key == "communication":
            yield ""
            yield "| 原段落或步骤 | 读者要解决什么 | 新证据 | 判断变化 | 删去的影响 | 下一问 |"
            yield "|---|---|---|---|---|---|"
            yield "| | | | | | |"
        if key == "errors":
            yield ""
            yield "| 编号 | 原始输入与错误 | 影响 | 根因 | 修正 | 复验位置及结论 |"
            yield "|---|---|---|---|---|---|"
            yield "| | | | | | |"
        yield ""
    yield "## 独立人审"
    yield ""
    yield f"重点复核“{card['observe']}”。{card['review']}"
    yield "抽查上面两个术语的原始位置、状态和误用，另提一条最强反证。每项判断写实际输出位置与观察，严重错误单独登记。"
    yield "证据不全保留待补。评审人须亲自签署。从未见过的正式试题由独立出题人保管。"
    yield ""
    yield "| 复核人及日期 | 依据位置 | 反证与影响 | 裁决 |"
    yield "|---|---|---|---|"
    yield "| | | | 待审 |"
    yield ""
    yield "## 现有材料和实测状态"
    yield ""
    if row["blockers"]:
        yield f"阻断项 `{row['blockers']}`。{row.get('unresolved_at', '')}"
        yield ""
    if row["source_path"]:
        yield f"材料 `{row['source_path']}` · 分类 `{row['source_kind']}` · {row['source_amount']} {row['source_unit']}"
        yield f"{row['source_limit']} 更换版本后须重新核查。"
    else:
        yield "本次没有单独编目的案例来源。不能由此推断作者从未测试。"
    yield f"历史路由 `{row['routing_state']}` · 本地测试 `{row['test_state']}` · 独立任务 `{row['empirical']}` · 当前等级 `{row['level']}`"
    yield ""
    yield "## 公开练习 · 均为任务草案，需配原始材料"
    yield ""
    for kind, prompt in card["practice"].items():
        yield f"- `{kind}` {prompt}"
    yield "- `heldout` 只保留名额。题面、答案与标签不进入公共库。"


def export_cards(destination, rows, entries):
    agent_dir = destination.parent / "agent"
    for folder in (destination, agent_dir):
        if folder.resolve() != destination.parent.resolve() / folder.name:
            raise ValueError("refuse redirected export directory")
        if folder.exists() and any(folder.iterdir()):
            raise ValueError("use an empty export directory to avoid stale or mislabelled cards")
    for folder in (destination, agent_dir):
        folder.mkdir(parents=True, exist_ok=True)
    for r in rows:
        item = entries.get(r["skill"])
        if item:
            card = design(item)
            path = destination / (r["skill"] + ".md")
            if path.is_symlink() or path.resolve() != destination.resolve() / path.name:
                raise ValueError("refuse redirected design output")
            path.write_text("\n".join(markdown(card, r)) + "\n", encoding="utf-8")
            if r["design_state"] == "current":
                target = agent_dir / path.name
                if target.resolve() != agent_dir.resolve() / path.name:
                    raise ValueError("refuse redirected runtime card")
                data = agent_text(item, r).encode("utf-8")
                if hashlib.sha256(data).hexdigest() != r["agent_card_sha256"]:
                    raise ValueError("runtime card changed during export")
                target.write_bytes(data)


def agent_text(item, row):
    """One optional runtime overlay. Never include task drafts, answers or grades."""
    model, inputs, _, stop = PROFILES[item["profile"]]
    terms = [item[k].split("=", 1) for k in ("term1", "term2")]
    hits = json.loads(row["signals"])
    locations = []
    for key, title in (("choice", "选择"), ("recovery", "恢复"), ("boundary", "边界"),
                       ("trace", "证据"), ("acceptance", "验收")):
        if key in hits:
            locations.append(f"{title} `{hits[key]}`")
    text = [
        f"# {item['skill']} · Agent 使用卡",
        "",
        f"适用包 `{item['source_sha256']}`。使用前核对原技能的版本、触发条件、权限和禁做事项。"
        "冲突时沿用原约束，停止执行冲突部分并说明原因。",
        "",
        "候选阅读位置供定位，实际判断须回读原文。" + "　".join(locations),
        "",
        f"1. 先核对{inputs}。术语按本次现场选义。{terms[0][0]}指{terms[0][1]}，"
        f"{terms[1][0]}指{terms[1][1]}。记录实际来源、量纲或状态及容易混淆的用法。",
        f"2. {model}",
        "3. 先找会改变选择的最小事实，再排清依赖。标注可核对的原件位置，分清已有观察与待验证的解释。",
        f"4. {item['decision']}给出当前判断的证据和能推翻它的结果。{stop}",
        "5. 让每段回答一个读者问题，用证据推进到下一步。保留会影响决策的限制条件，删去重复铺垫。",
        "6. 换到相邻情境时重查前提。无法迁移的部分说明原因，缺证据的收益标为未测。",
        "7. 如果发现错误，沿用已有编号，保留失败输入、错误表现、修正和复验位置。人审由评审本人签署，禁止代签。",
        "",
        "按任务需要简短作答。给出可复核的决定与产物，无需逐条复述这张卡。",
    ]
    if row.get("unresolved_at"):
        text[4:4] = [f"所检依赖存在断链，暂停依赖它的步骤并核实原件。`{row['unresolved_at']}`", ""]
    body = "\n".join(text) + "\n"
    if any(item[key] in body for key in ("task", "change", "transfer")):
        raise ValueError(f"practice text leaked into runtime card for {item['skill']}")
    return body


def guided_digest(runtime_sha, card_sha):
    """Domain-separated identity for an exact runtime tree plus its exact card."""
    return hashlib.sha256(b"vault-eval/3/guided\0" + bytes.fromhex(runtime_sha)
                          + bytes.fromhex(card_sha)).hexdigest()
