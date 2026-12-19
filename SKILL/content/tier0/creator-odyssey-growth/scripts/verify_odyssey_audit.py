#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Odyssey Lifecycle Assessment & Maturity Audit Engine.

Validates creator profiles, classifies into 6 stages, computes 4-dimension
maturity scores, executes exit code gates (exit 3 on somatic emergency,
exit 4 on psychiatric crisis), and outputs actionable transition priorities.
"""
import argparse
import json
import os
import sys

# Configure stdout encoding safely
try:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

STAGES = {
    "STAGE-1": "黄金牢笼 (Golden Cage - 外部寄生与偶像塑造)",
    "STAGE-2": "暗黑坠落 (Dark Descent - 全能破灭与叛逆失控)",
    "STAGE-3": "生理抗议 (Somatic Wall - 生理极限与被动停机)",
    "STAGE-4": "誓约锚定 (Relational Anchor - 安全客体与心理重建)",
    "STAGE-5": "结构割席 (Structural Decoupling - 资本断尾与契约自立)",
    "STAGE-6": "自主重构 (Autonomous Order - 审美自主与责任担当)"
}

DISCLAIMER = (
    "【专业边界与免责声明】本模型与分析输出仅作为创作者职业发展、生命周期节律与"
    "团队组织维度的咨询评估工具，不构成任何临床医学诊断、精神科处方、正式法律意见或"
    "证券投资建议。如发现当事人存在急性神经病变、严重抑郁自残倾向或严重物质成瘾，"
    "必须立即终止非临床干预并转介至专业三甲医疗机构急诊/神经内科与心理危机干预热线。"
)

PSYCHIATRIC_CRISIS_KEYWORDS = [
    "suicide", "suicidal", "suicidal_ideation", "self_harm", "severe_depression",
    "自杀", "自残", "重度抑郁", "绝望轻生", "厌世"
]

SOMATIC_RED_FLAGS = [
    "ramsay_hunt", "herpes_zoster", "vzv", "facial_nerve", "facial_droop", "palsy",
    "bells_palsy", "paralysis", "面瘫", "口角歪斜", "无法闭眼", "听力下降", "耳痛",
    "lyme", "莱姆", "ebv", "单核细胞增多", "chronic_fatigue", "chronic_infection"
]

def check_psychiatric_emergency(data):
    symptoms = [str(s).lower() for s in (data.get("symptoms") or [])]
    crises = [str(c).lower() for c in (data.get("past_crises") or [])] + [str(c).lower() for c in (data.get("active_crises") or [])]
    
    for kw in PSYCHIATRIC_CRISIS_KEYWORDS:
        if any(kw in s for s in symptoms) or any(kw in c for c in crises):
            return True, kw
    return False, None

def validate_input(data):
    if not isinstance(data, dict):
        raise ValueError("输入必须为顶级 JSON 对象 (dict)，不能为数组或标量")
    
    required = ["creator_id", "name", "age", "fame_start_age"]
    missing = [f for f in required if f not in data]
    if missing:
        raise ValueError(f"缺少必要字段: {', '.join(missing)}")
        
    if isinstance(data["age"], bool) or not isinstance(data["age"], (int, float)) or data["age"] <= 0:
        raise ValueError("字段 'age' 必须为正数且不能为布尔值")
    if isinstance(data["fame_start_age"], bool) or not isinstance(data["fame_start_age"], (int, float)) or data["fame_start_age"] <= 0:
        raise ValueError("字段 'fame_start_age' 必须为正数且不能为布尔值")
    if data["fame_start_age"] > data["age"]:
        raise ValueError(f"成名年龄 (fame_start_age: {data['fame_start_age']}) 不能大于当前年龄 (age: {data['age']})")
        
    symptoms = data.get("symptoms")
    if symptoms is not None:
        if not isinstance(symptoms, list) or not all(isinstance(s, str) for s in symptoms):
            raise ValueError("字段 'symptoms' 必须为字符串数组 (list of str) 或 null")
            
    crises = data.get("past_crises")
    if crises is not None:
        if not isinstance(crises, list) or not all(isinstance(c, str) for c in crises):
            raise ValueError("字段 'past_crises' 必须为字符串数组 (list of str) 或 null")

    active_crises = data.get("active_crises")
    if active_crises is not None:
        if not isinstance(active_crises, list) or not all(isinstance(c, str) for c in active_crises):
            raise ValueError("字段 'active_crises' 必须为字符串数组 (list of str) 或 null")
            
    contracts = data.get("contracts")
    if contracts is not None and not isinstance(contracts, dict):
        raise ValueError("字段 'contracts' 必须为字典对象 (dict) 或 null")

def assess(data):
    validate_input(data)
    
    # 0. Emergency Psychiatric Circuit Breaker
    is_psy_emergency, trigger_kw = check_psychiatric_emergency(data)
    if is_psy_emergency:
        return {
            "creator_id": data.get("creator_id"),
            "name": data.get("name"),
            "assessed_stage": "CRISIS-REFERRAL",
            "stage_name": "心理/生命危机紧急转介状态 (Psychiatric Emergency Gate)",
            "emergency_circuit_breaker_triggered": True,
            "trigger_keyword": trigger_kw,
            "maturity_scores": {
                "psychological_sovereignty": 1.0,
                "somatic_respect": 1.0,
                "commercial_sovereignty": 1.0,
                "relational_anchor": 1.0
            },
            "composite_maturity_score": 1.0,
            "critical_flags": [
                f"【特级紧急红线】检测到自杀意念/严重精神危机关键词: {trigger_kw}",
                "立即无条件终止任何商业与发展咨询评估，启动危机干预流程"
            ],
            "action_priorities": [
                "【P0 生命安全第一】联系当事人紧急联系人并全程陪护，杜绝独处",
                "【P0 危机转介】立即拨打专业心理危机干预热线（中国大陆：12356 / 400-161-9995；北美：988；英国：116 123）",
                "【P1 专科就医】立即转介至专业精神卫生中心或三甲医院急诊精神科"
            ],
            "medical_legal_disclaimer": DISCLAIMER
        }
    
    age = data.get("age", 25)
    fame_age = data.get("fame_start_age", 15)
    symptoms = [str(s).lower() for s in (data.get("symptoms") or [])]
    contracts = data.get("contracts") or {}
    relational = str(data.get("relational_status", "")).lower()
    past_crises = [str(c).lower() for c in (data.get("past_crises") or [])]
    active_crises = [str(c).lower() for c in (data.get("active_crises") or [])]
    artistic = str(data.get("artistic_orientation", "commercial_pop")).lower()
    
    therapy_engaged = bool(data.get("therapy_engaged", False))
    medical_rest_adhered = bool(data.get("medical_rest_adhered", False))
    cash_buffer_verified = bool(data.get("cash_buffer_verified", False))
    
    # 1. Evaluate Dimension Scores (0-10 scale)
    # D1: Psychological Sovereignty
    psych_score = 5.0
    if "married_committed" in relational or "committed_partner" in relational:
        psych_score += 1.0
    if len(active_crises) > 0:
        psych_score -= 3.0
    elif len(past_crises) > 2:
        psych_score -= 1.0
    if therapy_engaged:
        psych_score += 1.5
    psych_score = max(1.0, min(10.0, round(psych_score, 1)))
    
    # D2: Somatic Respect
    somatic_score = 7.0
    has_active_somatic = any(kw in s for s in symptoms for kw in SOMATIC_RED_FLAGS)
    has_active_nerve = any(kw in s for s in symptoms for kw in ["paralysis", "palsy", "bells_palsy", "facial_droop", "facial_nerve", "面瘫", "口角歪斜", "无法闭眼"])
    
    if has_active_nerve:
        somatic_score -= 4.0
    elif has_active_somatic:
        somatic_score -= 2.5
    if medical_rest_adhered:
        somatic_score += 1.5
    somatic_score = max(1.0, min(10.0, round(somatic_score, 1)))
    
    # D3: Commercial Sovereignty
    comm_score = 3.0
    bound = bool(contracts.get("long_term_manager_bound", True))
    retained_catalog = bool(contracts.get("catalog_rights_retained", True))
    own_label = bool(contracts.get("independent_label_formed", False))
    if not bound:
        comm_score += 3.0
    if not retained_catalog:
        if cash_buffer_verified:
            comm_score += 2.0
    if own_label:
        comm_score += 2.0
    comm_score = max(1.0, min(10.0, round(comm_score, 1)))
    
    # D4: Relational Anchor
    rel_score = 3.0
    if "married_committed" in relational:
        rel_score += 5.0
    elif "committed_partner" in relational:
        rel_score += 4.0
    elif "casual_dating" in relational:
        rel_score += 1.0
    rel_score = max(1.0, min(10.0, round(rel_score, 1)))
    
    composite = round((psych_score + somatic_score + comm_score + rel_score) / 4.0, 2)
    
    # 2. State Machine: Classify Stage (Priority: Somatic Wall > Active Crisis > Stage 6 > Stage 5 > Stage 4 > Stage 2 > Stage 1)
    flags = []
    if fame_age <= 16:
        flags.append("早熟型名利暴露 (Premature Fame Exposure at age %d)" % fame_age)
        
    survivor_risk = bool(not retained_catalog and not cash_buffer_verified)
    if survivor_risk:
        flags.append("【幸存者陷阱高危】在未验证现金流安全垫时卖断版权，存在破产风险 (Survivor Bias Risk)")
        
    if has_active_somatic:
        stage = "STAGE-3"
        flags.append("急性/亚急性周围性神经面瘫或慢性感染活跃 (Somatic Wall Active)")
    elif len(active_crises) > 0:
        stage = "STAGE-2"
        flags.append("当前存在活动性叛逆/成瘾/法律风暴 (Active Crisis State)")
    elif (composite >= 8.0 and psych_score >= 7.0 and somatic_score >= 7.0 and
          comm_score >= 7.0 and rel_score >= 7.0 and not bound and own_label and
          not has_active_somatic and not survivor_risk and
          artistic in ("introspective_craft", "autonomous_mastery")):
        stage = "STAGE-6"
        flags.append("自主审美主权与生活秩序已建立 (Autonomous Order Achieved)")
    elif not bound or not retained_catalog:
        stage = "STAGE-5"
        flags.append("商业纽带割席进行中 (Structural Decoupling in Progress)")
    elif rel_score >= 7.0 and bound:
        stage = "STAGE-4"
        flags.append("亲密关系安全锚点已建立，但商业仍受控 (Relational Anchor Established)")
    elif len(past_crises) > 0:
        stage = "STAGE-2"
        flags.append("存在过往成瘾或社交失控史 (Past Crisis History)")
    else:
        stage = "STAGE-1"
        flags.append("早期工业流水线包装与外部寄生 (Golden Cage Phase)")
        
    priorities = []
    if stage == "STAGE-3":
        priorities.append("【P0 红色熔断】立即执行物理停机：取消一切公开演出、巡演及商业直播")
        priorities.append("【P1 临床转介】由合格三甲医院急诊/神经内科医生介入诊治，禁忌表演型硬撑")
        priorities.append("【P2 边界保护】设立完全无噪音与无镜头的私密休养空间，保障基础神经节律恢复")
    elif stage == "STAGE-2":
        priorities.append("【P0 危机隔离】立即建立人身安全与成瘾防御隔离，中止一切高压公关露天争端")
        priorities.append("【P1 专业转介】转介至具备资质的成瘾康复与精神卫生临床机构，签署安全协议")
        priorities.append("【P2 法律防火墙】委托独立法律团队接管诉讼与合约违约风波，阻断冲动决策")
    elif stage == "STAGE-5":
        priorities.append("【P0 法律交割】完成与旧管理团队的资产与债务交割审计")
        priorities.append("【P1 品牌清算】关闭旧合伙品牌主体，发布独立声明公告旧时代终结")
        priorities.append("【P2 审美立项】筹建 100% 自主控股的独立创意工作室")
    elif stage == "STAGE-4":
        priorities.append("【P0 心理深潜】在安全客体守护下，开展结构性代际创伤心理治疗")
        priorities.append("【P1 契约筹划】启动经纪合同与版权分成权的解约审计")
    elif stage == "STAGE-6":
        priorities.append("【P0 节律守护】严格控制年创作产出节奏，杜绝过度透支")
        priorities.append("【P1 责任担当】以成熟主理人身份参与家庭守护与社会回馈")
    else:
        priorities.append("【P0 自我觉察】建立真实自我认知，构建不依赖外界掌声的内在价值基石")
        
    return {
        "creator_id": data.get("creator_id"),
        "name": data.get("name"),
        "assessed_stage": stage,
        "stage_name": STAGES[stage],
        "maturity_scores": {
            "psychological_sovereignty": psych_score,
            "somatic_respect": somatic_score,
            "commercial_sovereignty": comm_score,
            "relational_anchor": rel_score
        },
        "composite_maturity_score": composite,
        "critical_flags": flags,
        "action_priorities": priorities,
        "medical_legal_disclaimer": DISCLAIMER
    }

def main():
    ap = argparse.ArgumentParser(description="Odyssey Lifecycle Assessment")
    ap.add_argument("--mode", default="assess", choices=["assess", "demo"],
                    help="Run assessment on input JSON")
    ap.add_argument("--input", default=None, help="Path to input creator JSON profile")
    args = ap.parse_args()
    
    if args.mode == "demo" and not args.input:
        demo_data = {
            "creator_id": "demo_artist_01",
            "name": "Demo Artist",
            "age": 30,
            "fame_start_age": 14,
            "relational_status": "committed_partner",
            "symptoms": [],
            "therapy_engaged": True,
            "medical_rest_adhered": True,
            "cash_buffer_verified": True,
            "artistic_orientation": "autonomous_mastery",
            "contracts": {
                "long_term_manager_bound": False,
                "catalog_rights_retained": False,
                "independent_label_formed": True
            },
            "past_crises": ["past_social_meltdown_resolved"]
        }
        res = assess(demo_data)
        print("=== Odyssey Lifecycle Demo Assessment ===")
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0
        
    if not args.input:
        print("Error: --input required for assess mode", file=sys.stderr)
        return 2
        
    if not os.path.exists(args.input):
        print(f"Error: input file not found: {args.input}", file=sys.stderr)
        return 2
        
    try:
        with open(args.input, "r", encoding="utf-8-sig") as f:
            data = json.load(f)
    except json.JSONDecodeError as e:
        print(f"Error: invalid JSON syntax: {e}", file=sys.stderr)
        return 2
    except Exception as e:
        print(f"Error reading input: {e}", file=sys.stderr)
        return 2
        
    try:
        res = assess(data)
    except ValueError as e:
        print(f"Validation Error: {e}", file=sys.stderr)
        return 2
    except Exception as e:
        print(f"Internal Assessment Error: {e}", file=sys.stderr)
        return 1
        
    print(json.dumps(res, ensure_ascii=False, indent=2))
    
    # Emergency gates
    if res.get("emergency_circuit_breaker_triggered"):
        return 4
    if res["assessed_stage"] == "STAGE-3":
        return 3
        
    return 0

if __name__ == "__main__":
    sys.exit(main())
