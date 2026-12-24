"""Public evidence index. Hints, historical writeups and actual replays are distinct."""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path, PurePosixPath

VAULT = Path(__file__).resolve().parents[2]
# Reviewed public anchors. Never infer a real task pass from a filename or a reported rating.
SOURCES = {
    "ink-studio-pixel-3d": ("comparison_note", "references/eval-log.md",
                           "一次同模型对照。缺原始盲评表，第二题未完成盲评。"),
    "quality-first-delivery": ("delivery_note", "references/case-neon-runner.md",
                               "有交付记录和指纹，原始产物保存在另一个项目。"),
    "video-to-deck-reel": ("delivery_note", "references/verified.md",
                           "单条交付记录，换输入需要重新验证。"),
    "guizang-product-video-skill": ("delivery_note", "references/case-study.md",
                                    "原项目复盘，具体镜头参数不能直接推广。"),
    "onetake": ("delivery_note", "cases/*/README.md", "成片案例说明，部分没有项目源文件。"),
    "fable52-reproduction": ("delivery_note", "references/case-*.md",
                             "记录的样本范围不同，原始证据在源项目。"),
    "papercraft-diorama-pipeline": ("delivery_note", "references/verified-run.md",
                                    "有作者记录的成品与检查项，未复跑。"),
    "reference-to-3d-scene": ("delivery_note", "references/cases.md",
                              "原项目实测，演示工程没有随包交付。"),
    "blockbench-mcp-modeling": ("execution_note", "references/verified.md", "含安装失败及替代路线。"),
    "feishu-kdocs-cli": ("execution_note", "references/verification-2026-11-14.md", "仅涉及文中标注的工具环境。"),
    "system-duo-decision-layer": ("execution_note", "references/verified.md", "作者运行与模型评审分开记录。"),
    "expert-team-orchestration": ("execution_note", "references/verified.md", "有规则覆盖说明和未覆盖项。"),
    "harness-evidence-loop": ("execution_note", "references/real-run.md", "真实多媒体探针，缺少盲评和运行账单。"),
    "ai-task-shift-map": ("execution_note", "references/verified.md", "历史脚本自检，非对照增益。"),
    "anatomy": ("prompt_set", "evals/evals.json", "含预期输出，未核实逐题运行。"),
    "humanizer-zh": ("prompt_set", "tests/fixtures/cases.json", "文本请求和输入样本。"),
    "huashu-design": ("prompt_set", "test-prompts.json", "包含请求和预期行为。"),
    "agent-memory-eval": ("prompt_set", "questions.example.jsonl", "示例问题和公开答案。"),
    "agent-eval-loop": ("nested_fixture", "examples/01-bug-repro-skill/eval.json",
                        "子示例 bug-repro 的任务，不能归功于上层技能。"),
    "shuorenhua": ("synthetic", "evals/real-samples.md", "文件名有 real，但作者明确说明样本为合成。"),
    "skill-ablation-bench": ("synthetic", "examples/pilot-trials.jsonl", "合成试验行，仅测试记录回放。"),
    "harness-slimming-eval": ("synthetic", "examples/critical-regression.json", "构造的严重回归样本。"),
    "agent-review-capacity": ("worked_example", "references/worked-cases.md", "审阅预算手算案例。"),
    "cofounder-working-trial": ("worked_example", "examples/insufficient-sample.json", "证据不足示例。"),
    "systematic-debugging": ("prompt_set", "test-pressure-*.md", "压力测试题，未核实结果。"),
    "trimsheet-disguise": ("worked_example", "references/failure-cases.md", "四种常见表现及处置。"),
    "expert-thinking-distiller": ("checker_fixture", "scripts/test_distiller.py",
                                  "盲评构造测试与依赖相邻技能的结构测试，分开记录结果。"),
    "3d-ultra-realistic-water": ("prompt_set", "demo/PROMPT.md",
                                  "公开水面场景提示与演示工程，未核实换场景后的表现。"),
    "3d-underwater-god-rays": ("prompt_set", "demo/PROMPT.md",
                                "水下光束提示附示例场景，未核实独立运行结果。"),
    "agent-blast-radius-gate": ("checker_fixture", "examples/*-change.json",
                                 "低风险与高风险变更输入，可检查分流。文件数不代表真实变更数。"),
    "agent-live-wall": ("checker_fixture", "examples/README.md",
                         "随包状态演示与运行步骤，刷新时间戳无法证明实际协作。"),
    "agent-loop-guardrails": ("checker_fixture", "tests/test_loop_audit.py",
                               "包内回归测试，有示例任务。这里只列脚本，实际运行需另给回执。"),
    "agent-visual-campaign": ("synthetic", "examples/desk-lamp/brief.md",
                               "作者声明为虚构产品的跨媒介练习。"),
    "ai-coding-pilot-decision": ("synthetic", "examples/decision-brief.md",
                                  "两周配对决策为合成演练，不能当作试点成绩。"),
    "ai-composer-design": ("worked_example", "examples/mobile-pdf.md",
                            "附件并发与发送状态示例，未核实用户测试。"),
    "ai-coworker-factory": ("synthetic", "examples/loop-runs/2026-11-19-engineering.md",
                             "该条工程机器人记录明确为格式示意。其他日志需逐条核实。"),
    "aigc-video-creation": ("worked_example", "references/case-studies.md",
                             "基于既有材料逆向分析提示方法，未核实重新生成。"),
    "analysis-to-vault": ("worked_example", "examples/deep-analysis-fde/README.md",
                           "列出原文、派生笔记与参考结构，未独立重做。"),
    "anti-slop-design-gates": ("checker_fixture", "examples/README.md",
                                "正反页面可用于检查器回归，作者自测记录与本次执行分开。"),
    "anxiety-regulation-practice": ("worked_example", "examples/practice-log.csv",
                                   "练习记录表样例，不能由演示数据判断效果。"),
    "aris-install-and-run": ("prompt_set", "examples/host-test-prompts.md",
                              "跨宿主任务及判据，未核实各宿主运行。"),
    "article-prompts-to-skills": ("worked_example", "demo/expected-output.md",
                                   "配套输入与预期交付表，未取得运行记录。"),
    "audit-verify-explain-grade-5": ("worked_example", "demo/expected-output.md",
                                   "预期输出里的 PASS 仅为讲解示范。"),
    "aura-asset-images": ("prompt_set", "demo/PROMPT.md",
                           "公开请求及素材示例，未核实新请求或素材授权。"),
    "bili-talk-repack": ("worked_example", "assets/sample-timeline.json",
                          "包含时间与镜头的样本，未复核音画对齐。"),
    "bili-video-brief": ("synthetic", "examples/demo/summary.md",
                          "明确标作虚构视频的摘要，专供检查器演练。"),
    "blockbench-ai-modeling": ("checker_fixture", "examples/README.md",
                                "随包灯笼模型和评分卡由样例脚本构造。"),
    "book-chapter-to-vault": ("worked_example", "examples/fde-ai-pm-ch2-4/README.md",
                               "多章目录与笔记成品示例，未验证新书迁移。"),
    "brand-docx": ("worked_example", "examples/intermediate-document.example.json",
                    "中间文档数据示例，未核实最终 Word 版面。"),
    "cat-game-architecture": ("worked_example", "references/worked-example.md",
                               "架构改造前后示例，未复核新项目行为。"),
    "ceo-diary": ("worked_example", "examples/transcript-only.json",
                   "只有文字且身份未核的输入示例，不能代表完整访谈。"),
    "creator-odyssey-growth": ("worked_example", "examples/expected-growth-plan.md",
                                "预期计划与示范输入配套，未独立核实分析。"),
    "deep-learning-experiment-design": ("worked_example", "assets/experiment-plan.example.json",
                                   "实验计划示例，未取得模型执行结果。"),
    "deliberate-practice": ("worked_example", "examples/*-card.md",
                             "完整与不合格练习卡对照，不含训练成效测量。"),
    "deliberate-practice-talk": ("checker_fixture", "examples/bad-number.json",
                                  "故意改错数字且声明期望退出码，需运行后另记结果。"),
    "domestication-claim-audit": ("worked_example", "examples/sheep.json",
                                   "含出处与范围的主张清单，逐条结论待查原件。"),
    "dsh-delegate": ("template", "examples/delegation-prompt-template.md",
                      "委派前的空白任务书，未填写的模板不计作交付。"),
    "duo-engineering": ("worked_example", "examples/example-charter.md",
                         "以脱敏配对为背景，作者注明数字为演示。"),
    "edithere-visual-feedback": ("synthetic", "examples/video-feedback.json",
                                  "视频反馈以合成演示为输入，不能证明已修改原始素材。"),
    "elevenlabs-tts": ("worked_example", "demo/expected-output.md",
                        "预期音频交付说明，文本中的生成描述不能替代音频验收。"),
    "excel-hygiene": ("checker_fixture", "examples/make_sample.py",
                       "故意生成有问题的表格供检查，未核实真实业务表。"),
    "filesystem-to-system-of-record": ("checker_fixture", "examples/mini-archive-audit.md",
                                   "微型档案样本配套的审计报告，未验证真实目录。"),
    "game-ai-behavior-tree-llm": ("worked_example", "examples/prompt-to-tree.md",
                                   "行为树生成与修复示例，作者标明属于延伸设计。"),
    "game-production-agent-workflows": ("checker_fixture", "examples/bad-run.json",
                                   "准备就绪证据不足的输入，可与同目录正常记录比较。"),
    "graphify-knowledge-graph": ("checker_fixture", "examples/README.md",
                                  "最小代码样本只覆盖语法建图，不覆盖图像或文档语义。"),
    "growing-research-wiki": ("checker_fixture", "scripts/selftest.py",
                               "有自测脚本，运行和独立判断均需另验。"),
    "h3-seedance-prompt-library": ("worked_example", "examples/example-*.md",
                                   "从口语到提示词的映射示例，未核实生成结果。"),
    "hackathon-pitch-pipeline": ("delivery_note", "references/evidence-map.md",
                                  "从技巧映射到来源项目路径，实际产物需去源项目复核。"),
    "home-repo-workflow": ("checker_fixture", "examples/routes.json",
                            "路由测试数据，无法替代实际仓库和权限检查。"),
    "html-ppt": ("worked_example", "examples/demo-deck/index.html",
                  "网页演示样稿，未复核现场投屏效果。"),
    "html-to-interaction-prompts": ("worked_example", "demo/expected-output.md",
                                   "交互说明的预期目录，不能证明复现了交互。"),
    "huberman-compulsion-plan": ("worked_example", "examples/routing.md",
                                  "情境与处理选项的教学对照，未核实实际成效。"),
    "investment-masters": ("synthetic", "demo/README.md",
                            "上游明确标注示例为合成材料。"),
    "linear-style-ui": ("execution_note", "examples/verification.txt",
                         "有指定平台与浏览器的历史验证记录，需复测当前版本。"),
    "motion-visual-feedback": ("worked_example", "examples/terminal-and-reading.md",
                                "动效时机与可读性对照，用于练习定位问题。"),
    "neural-manifold-geometry": ("synthetic", "examples/README.md",
                                  "作者确认数据由固定种子生成，不能代表实测模型。"),
    "next-token-agent-loop": ("worked_example", "examples/filesystem-gap/CASE.md",
                               "从缺工具信息导致的失败输出展开分析，未核实模型重跑。"),
    "one-page-gdd": ("checker_fixture", "tests/test_onepage.py",
                      "提供离线单元测试和设计稿示例，测试通过不等于玩法有效。"),
    "one-take-film-audit": ("worked_example", "examples/onetake-bilibili.json",
                             "带来源和时长的镜头分析样本，未逐帧复核。"),
    "optimize-web-animations": ("worked_example", "demo/expected-output.md",
                                 "优化结果是预期说明，没有相同设备和页面的测量对照。"),
    "opus-video-prompts": ("worked_example", "cases.json",
                            "案例与方法汇编，文中成本不是独立对照结果。"),
    "presentation-skill": ("template", "references/benchmark_protocol.md",
                            "规范离线对比的方法，协议本身没有提供实测结果。"),
    "private-club-launch": ("worked_example", "references/paris-case.md",
                             "来源视频的观察记录，未验证活动实际运营结果。"),
    "procedural-3d-scenes": ("delivery_note", "references/project-evidence.md",
                              "引用具体项目版本与审计范围，交付复验需原项目。"),
    "pstack": ("worked_example", "examples/sample-task/.pstack/tasks/fix-login/result.md",
                "从示例任务到结果的记录格式，不能据此确认生产修复。"),
    "reference-to-playable-3d": ("worked_example", "examples/harbor-kit.json",
                                  "有单位和容差的组件定义，未核实可玩项目。"),
    "skill-doctor": ("worked_example", "examples/worked-example.md",
                      "随包复现与内部观察分开。内部原始会话未随包分发。"),
    "software-factory-anti-slop": ("worked_example", "examples/brownfield-refactor-case.json",
                                   "存量系统重构的检查输入，未核实实际合并。"),
    "spatial-cut-continuity": ("worked_example", "examples/playback-case.md",
                                "含关键帧描述的回放练习，未查原片。"),
    "stageshow": ("worked_example", "examples/ai-cards/index.tsx",
                   "单个卡片场景的实现示例，文件数量不代表实际演示次数。"),
    "stigmergic-agent-coordination": ("checker_fixture", "examples/designs/*.json",
                                   "有正常设计与缺少证据等反向输入，未执行协作。"),
    "system-prompt-anatomy": ("worked_example", "examples/good.md",
                               "同目录另有差例和简报，示例不能证明运行合规。"),
    "testing-workbench": ("worked_example", "examples/workbench.example.json",
                           "示例环境和设备的验收数据，不能代表真实设备结果。"),
    "truly-anti-ai-flavor": ("template", "examples/deduplication.md",
                              "作者明确说明仅用占位内容展示结构。"),
    "uiux-design-contract": ("checker_fixture", "examples/README.md",
                              "同目录有刻意违规和正常页面，可验证检查器。"),
    "uiverse-galaxy-ui": ("checker_fixture", "examples/galaxy-sample/README.md",
                           "上游真实组件组成的迷你样本，未覆盖整个组件库。"),
    "unreal-mcp-workbench": ("checker_fixture", "examples/README.md",
                              "离线分页样本与检查步骤，无法证明已连接实际编辑器。"),
    "unsplash-asset-images": ("prompt_set", "demo/PROMPT.md",
                               "公开提示及预览示例，未核实独立任务。"),
    "video-production": ("worked_example", "examples/demo/README.md",
                          "三页微型项目演示输入格式，未核实成片质量。"),
    "video-to-superprompt": ("worked_example", "demo/expected-output.md",
                              "输出结构示范，未对照新片源核实镜头判断。"),
    "video-use": ("checker_fixture", "tests/test_render_*.py",
                   "包内字幕、帧率与朝向测试，当前未将脚本个数视为通过次数。"),
    "web-technique-to-skill": ("worked_example", "demo/expected-output.md",
                                "示范网页技术的取舍和交付格式，未核实实际迁移。"),
    "webapp-testing": ("worked_example", "examples/static_html_automation.py",
                        "静态页面操作代码示例，未在目标站点执行。"),
    "ysm-ai-model-forge": ("worked_example", "examples/character.example.json",
                            "角色造型、色板和轮廓输入示例，未核实最终资产。"),
    "yu-hang-writing-style": ("worked_example", "examples/pakcorruption-61.md",
                               "用历史日志问题说明写法，原始日志未逐条核实。"),
}


def manifest():
    vendor, selected = {}, set()
    for line in (VAULT / "scripts/install-manifest.txt").read_text(encoding="utf-8-sig").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        name, path, _ = line.split("|")
        if path.startswith("vendor/"):
            rel = PurePosixPath(path).relative_to("vendor")
            if ".." in rel.parts or "\\" in path or ":" in path or rel.name != name or name in vendor:
                raise ValueError("unexpected vendor path in manifest")
            vendor[name] = rel
        elif path.startswith("SKILL/"):
            selected.add(name)
    return selected, vendor


def vendor_paths(root):
    root = root.resolve()
    paths = []
    for name, relative in manifest()[1].items():
        path = root / relative
        if path.resolve() != path or (path / "SKILL.md").is_symlink():
            raise ValueError("vendor path redirected")
        if (path / "SKILL.md").is_file():
            paths.append(path)
    return paths


def count_items(name, files):
    if len(files) != 1:
        return len(files), "files"
    path = files[0]
    if path.suffix == ".jsonl":
        objects = [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]
        return len(objects), "trials" if name == "skill-ablation-bench" else "prompts"
    if name == "shuorenhua":
        rows = re.findall(r"^### RS-(\d+)\b", path.read_text(encoding="utf-8-sig"), flags=re.M)
        return len(set(rows)), "synthetic_questions"
    if name in ("humanizer-zh", "anatomy", "huashu-design", "agent-eval-loop"):
        obj = json.loads(path.read_text(encoding="utf-8-sig"))
        if name in ("anatomy", "agent-eval-loop"):
            obj = obj["evals" if name == "anatomy" else "test_cases"]
        if not isinstance(obj, list) or not obj:
            raise ValueError("invalid public prompt inventory")
        return len(obj), "prompts"
    return len(files), "files"


def attach(row):
    root = Path(row["path"])
    hints = [key for key in ("examples", "tests", "cases", "evals", "demo", "fixtures") if (root / key).is_dir()]
    row.update(material_dirs=", ".join(hints), source_kind="not_indexed", source_amount="",
               source_unit="", source_path="", source_limit="")
    if row["skill"] not in SOURCES:
        return
    role, pattern, limit = SOURCES[row["skill"]]
    row.update(source_path=pattern, source_limit=limit)
    if row["design_state"] != "current":
        row["source_kind"] = "recheck_version"
        return
    files = sorted(f for f in root.glob(pattern) if f.is_file())
    if not files:
        row["source_kind"] = "missing"
        return
    number, unit = count_items(row["skill"], files)
    row.update(source_kind=role, source_amount=number, source_unit=unit)


def inventory(rows, missing):
    selected, vendor = manifest()
    index = {r["skill"]: r for r in rows}
    for name in sorted(set(index) | set(missing)):
        origin = "vendor" if name in vendor else "curated" if name in selected else "outside_install_manifest"
        r = index.get(name)
        fields = ("level subject design_state source_kind source_amount source_unit source_path source_limit material_dirs "
                  "public_prompts routing_state routing_trials quality_state test_state empirical verified_cases "
                  "verified_trials human_review development heldout blockers next_action package_sha256 runtime_sha256 agent_card_sha256 guided_sha256 target_sha256")
        yield {"skill": name, "scope": origin, "scan": "inspected" if r else "not_run",
               **{k: r[k] if r else "" for k in fields.split()}}


def write_inventory(path, rows, missing):
    items = list(inventory(rows, missing))
    with path.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=list(items[0]))
        writer.writeheader()
        writer.writerows(items)
