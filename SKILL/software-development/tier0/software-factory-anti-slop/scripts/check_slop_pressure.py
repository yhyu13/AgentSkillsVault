#!/usr/bin/env python3
import argparse, json, os, re, sys
from pathlib import Path

def is_meaningful_file(p: Path, min_bytes: int = 40) -> bool:
    try:
        if not p.is_file() or p.stat().st_size < min_bytes:
            return False
        return len(p.read_text(encoding="utf-8", errors="replace").strip()) >= min_bytes
    except OSError:
        return False

def inspect_tests(root_path: Path):
    test_patterns = ["test_*.py", "*_test.py", "*.test.js", "*.test.ts", "*.spec.js", "*.spec.ts", "test_*.rs"]
    test_files = []
    for pat in test_patterns:
        for f in root_path.glob(f"**/{pat}"):
            if "node_modules" in f.parts or ".git" in f.parts or "venv" in f.parts or ".scratch" in f.parts:
                continue
            if is_meaningful_file(f, min_bytes=60):
                test_files.append(f)
    valid_test_count = 0
    assertion_re = re.compile(r"\b(assert|expect|self\.assert|pytest|test\(|it\(|should|toEqual|toBe)\b")
    for tf in test_files[:50]:
        try:
            if assertion_re.search(tf.read_text(encoding="utf-8", errors="replace")):
                valid_test_count += 1
        except OSError:
            pass
    return test_files, valid_test_count

def assess_repository(root_path: Path, strict_gate: bool = False):
    root_path = root_path.resolve()
    score = 0.0
    report = {"repository": str(root_path), "forward_pressure_risks": [], "reverse_pressure_defenses": [], "metrics": {}, "verdict": "FAIL"}
    lint_configs = [".eslintrc", ".eslintrc.js", ".eslintrc.json", "biome.json", "ruff.toml", "pyproject.toml", ".flake8", "tsconfig.json"]
    valid_linters = []
    for cfg in lint_configs:
        cp = root_path / cfg
        if is_meaningful_file(cp, min_bytes=40):
            txt = cp.read_text(encoding="utf-8", errors="replace").lower()
            if any(k in txt for k in ["tool.ruff", "tool.flake8", "eslint", "compileroptions", "linter", "rules"]):
                valid_linters.append(cfg)
    if valid_linters:
        score += 2.5
        report["reverse_pressure_defenses"].append(f"发现有效静态规则约束: {', '.join(valid_linters)}")
    else:
        report["forward_pressure_risks"].append("缺少实质性静态代码规范配置 (Linter/TypeCheck)，空配置或未启用规则")

    all_tests, valid_tests = inspect_tests(root_path)
    if valid_tests >= 3:
        score += 3.5
        report["reverse_pressure_defenses"].append(f"发现 {len(all_tests)} 个测试文件，抽检 {valid_tests} 个包含真实断言")
    elif valid_tests >= 1:
        score += 1.5
        report["forward_pressure_risks"].append(f"测试覆盖偏弱（仅发现 {valid_tests} 个含断言的有效测试文件）")
    else:
        report["forward_pressure_risks"].append("缺乏包含有效断言的真实测试用例，空目录或伪测试无法构成反向拦截")

    ci_paths = [".github/workflows", ".gitlab-ci.yml", ".pre-commit-config.yaml"]
    valid_ci = []
    for cip in ci_paths:
        p = root_path / cip
        if p.is_dir():
            for yml in p.glob("*.y*ml"):
                if is_meaningful_file(yml, min_bytes=80):
                    content = yml.read_text(encoding="utf-8", errors="replace").lower()
                    if "steps:" in content or "run:" in content:
                        valid_ci.append(f"{cip}/{yml.name}")
        elif is_meaningful_file(p, min_bytes=80):
            valid_ci.append(cip)
    if valid_ci:
        score += 2.5
        report["reverse_pressure_defenses"].append(f"配置了有效 CI 检查工作流: {', '.join(valid_ci)}")
    else:
        report["forward_pressure_risks"].append("未发现包含真实构建或测试步骤的 CI 门禁，无法阻止劣质 PR 汇入主分支")

    spec_files = ["AGENTS.md", "CLAUDE.md", "ARCHITECTURE.md", "DESIGN.md"]
    valid_specs = [s for s in spec_files if is_meaningful_file(root_path / s, min_bytes=100)]
    if valid_specs:
        score += 1.5
        report["reverse_pressure_defenses"].append(f"存在实质性架构约束文档: {', '.join(valid_specs)}")
    else:
        report["forward_pressure_risks"].append("缺乏实质性项目级约束文档 (AGENTS.md/ARCHITECTURE.md)，或仅为占位文件")

    total = round(score, 2)
    report["metrics"]["total_score"] = total
    report["metrics"]["max_score"] = 10.0
    report["metrics"]["reverse_pressure_ratio"] = f"{total * 10:.1f}%"
    pass_threshold = 7.0 if strict_gate else 5.0
    report["verdict"] = "PASS" if total >= 7.0 else ("WARN" if total >= 5.0 else "FAIL")
    return report, (total >= pass_threshold)

def main():
    parser = argparse.ArgumentParser(description="软件工厂反向质量压力审计与门禁工具")
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="被审计的项目根目录")
    parser.add_argument("--strict", action="store_true", help="启用严苛门禁模式（满 7.0 分才放行）")
    parser.add_argument("--json", action="store_true", help="输出 JSON 格式报告")
    args = parser.parse_args()
    report, passed = assess_repository(args.root, strict_gate=args.strict)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print("==================================================")
        print("  软件工厂反向质量压力审计报告 (Reverse Pressure Audit)")
        print("==================================================")
        print(f"目标目录: {report['repository']}")
        print(f"综合得分: {report['metrics']['total_score']} / {report['metrics']['max_score']} ({report['metrics']['reverse_pressure_ratio']})")
        print(f"评估结论: {report['verdict']}")
        print("\n[已有防御措施]:")
        for d in report["reverse_pressure_defenses"]:
            print(f"  + {d}")
        print("\n[潜在风险与薄弱点]:")
        for r in report["forward_pressure_risks"]:
            print(f"  ! {r}")
        print("==================================================")
    sys.exit(0 if passed else 1)

if __name__ == "__main__":
    main()
