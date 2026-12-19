#!/usr/bin/env python3
import argparse, json, math, sys

def calculate_expected_pain(p_change: float, cost_change: float):
    if not math.isfinite(p_change):
        raise ValueError(f"变更概率 --prob 必须是有效有限浮点数，不支持非数值: {p_change}")
    if not math.isfinite(cost_change):
        raise ValueError(f"变更代价 --cost 必须是有效有限浮点数，不支持非数值: {cost_change}")
    if p_change < 0.0 or p_change > 1.0:
        raise ValueError(f"变更概率 --prob 必须落在 [0.0, 1.0] 区间（如 0.70 代表 70%），传入了非法值: {p_change}")
    if cost_change < 1.0 or cost_change > 10.0:
        raise ValueError(f"变更代价 --cost 必须落在 [1.0, 10.0] 区间，传入了非法值: {cost_change}")
    raw_pain = p_change * cost_change
    if raw_pain < 2.0:
        tier = "LOW"
        strategy = "直接 Prompt 冲刺，无需重型前置规格"
        spec_time = "0 - 5 分钟"
        deliverable = "两三句清晰意图的 Prompt + 最终结果单点核验"
    elif raw_pain < 5.0:
        tier = "MEDIUM"
        strategy = "轻量契约规划 (Spec-lite)"
        spec_time = "10 - 20 分钟"
        deliverable = "明确 I/O 类型契约、关键函数签名与最核心的 2 条失败用例"
    else:
        tier = "HIGH"
        strategy = "深度架构设计 + 视觉化原型 (Show Me) + 严密双向护栏"
        spec_time = "30 - 60 分钟"
        deliverable = "完整系统状态图、数据流动路线、可交互 HTML 原型与独立评审"
    return {
        "p_change": p_change, "cost_change": cost_change,
        "expected_pain": round(raw_pain, 3), "raw_pain": raw_pain,
        "tier": tier, "strategy": strategy,
        "recommended_spec_time": spec_time, "deliverable": deliverable
    }

def main():
    parser = argparse.ArgumentParser(description="预期痛苦度计算器")
    parser.add_argument("--prob", "-p", type=float, required=True, help="未来3-6个月内被迫修改的概率 [0.0 - 1.0]")
    parser.add_argument("--cost", "-c", type=float, required=True, help="修改波及系统的代价/耦合度 [1.0 - 10.0]")
    parser.add_argument("--json", action="store_true", help="输出 JSON 结果")
    args = parser.parse_args()
    try:
        res = calculate_expected_pain(args.prob, args.cost)
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(2)
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print("--------------------------------------------------")
        print(f"预期痛苦度: {res['expected_pain']} [{res['tier']}]")
        print(f"规划策略:   {res['strategy']}")
        print(f"时间预算:   {res['recommended_spec_time']}")
        print(f"核心交付物: {res['deliverable']}")
        print("--------------------------------------------------")

if __name__ == "__main__":
    main()
