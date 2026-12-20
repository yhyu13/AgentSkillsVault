---
name: creator-odyssey-growth
description: "创作者与公众人物十年奥德赛成长模型：从爆红早熟、自恋膨胀、暗黑崩塌、身心失控，到亲密关系锚定、结构性资本解绑、与过去和解的成年蜕变分析与干预方法论。适用：分析创作者/艺术家/创始人早熟危机与二次破局、生命周期人物志拆解、创伤与亲密关系重构、公众形象自主化重塑。不用于：急性精神科危机或临床自杀自残干预、法律合同正式争议仲裁、商业财务清算对赌、对在世公众人物的单方面攻击性网暴定性。Use this skill when analyzing creator life cycles, premature fame crisis, artistic redemption, public persona reconstruction, or transitioning from juvenile performance to mature self-agency."
version: "1.0.0"
license: "MIT"
metadata:
  category: "content"
  tier: "tier0"
  archetype: "odyssey"
  verified_on: "2026-12-10"
---

# Creator Odyssey Growth · 创作者十年奥德赛成长模型

本技能将贾斯汀·比伯（Justin Bieber）等全球顶尖早熟创作者跨越十年的真实生命跃迁轨迹，升华为面向创作者、艺术家与创业领袖的系统性生命周期分析与干预方法论。核心解决「少年得志后的意义丧失、自恋防御破灭、身心崩塌以及如何在商业与亲密关系废墟上重塑成熟主体性」这一永恒命题。

## 1. 奥德赛核心原理 (Core Principles)

奥德赛（Odyssey）的原型不是单向胜利的远征，而是英雄在遭遇名利风暴、塞壬之歌、怪物吞噬与漫长迷失后，最终击碎虚妄神话、返回真实家园与自我责任的过程。

```
[男孩阶段: 外部寄生]       [深渊阶段: 崩塌与极限]       [男人阶段: 自主重构]
黄金牢笼 (才华过早变现)  -> 全能膨胀与消极成瘾      -> 誓约锚定 (亲密关系安全客体)
工业傀儡 (被动投射形象)  -> 生理停机 (周围神经警报)  -> 资本割席 (赎身换取选择主权)
表演自恋 (依附掌声求生)  -> 虚无认同破灭与臣服      -> 秩序建立 (自主审美与担当)
```

1. **从表现型认同到存在型主体**：未成熟创作者将「我被多少人喜欢」等同于「我是谁」，当外界评价转向或自身生理受限时必然引发急性存在危机。
2. **身体是最终的真理仲裁者**：精神可以靠药物、表演和自欺强撑，但生物学机制（如带状疱疹面神经麻痹、慢性感染疲劳）会在负荷极限到达时强行夺回控制权。
3. **成人礼的本质是主动割舍黄金铠甲**：不肯亲手毁掉昔日带来财富却捆绑灵魂的旧人设与旧利益链，就永远只能是被工业圈养的公仔。

相关详细机理请参阅 `references/odyssey-matrix.md`、`references/somatic-attachment.md` 与事实出处库 `references/sources.md`。

## 2. 六阶生命跃迁矩阵 (Six-Stage Lifecycle Matrix)

根据真实案例数据提炼出的六个必经阶段，诊断时必须严格对齐阶段特征：

| 阶段代码 | 阶段名称 | 核心心理与行为表征 | 外部商业与社会关系 | 典型风险与陷阱 |
|---|---|---|---|---|
| **STAGE-1** | 黄金牢笼 (Golden Cage) | 14-18岁早熟巅峰，依赖外部掌声，全能自恋膨胀 | 强经纪人依附，工业流水线包装，版权收益割裂 | 自我认同真空，停滞于人畜无害偶像 |
| **STAGE-2** | 暗黑坠落 (Dark Descent) | 叛逆反弹，公开社交冲突，药物滥用，回避承诺 | 舆论反噬，粉丝狂热两极化，团队管理失控 | 法律纠纷，成瘾失控，不可逆公众形象毁损 |
| **STAGE-3** | 生理抗议 (Somatic Wall) | 慢性感染、莱姆病、面部神经瘫痪，身心被动停机 | 世界巡演取消，商业对赌违约风险，被迫休养 | 否认疾病硬撑导致终身残疾，陷入抑郁自弃 |
| **STAGE-4** | 誓约锚定 (Relational Anchor) | 直面代际创伤，接纳心理治疗，建立安全型依恋 | 步入高度承诺关系，设立家庭物理隔离区 | 将伴侣物化为救命稻草，未能完成个人独立 |
| **STAGE-5** | 结构割席 (Structural Decoupling)| 卖断版权套现清债，与长期经纪人解约，终结旧品牌 | 巨额资本重组，法律仲裁对峙，商业网络重构 | 财务流动性危机，旧势力商业报复封杀 |
| **STAGE-6** | 自主重构 (Autonomous Order) | 确立独立审美品牌，音乐走向内省，实现当下自洽 | 自主控股工作室，按自身节律生产，责任自负 | 沉溺过去功勋，缺乏持续创造力 |

真实案例实证拆解可参阅 `references/bieber-case-study.md`。

## 3. 输入规范与退出码对照表 (Schema & Exit Codes)

### 3.1 输入 JSON 字段规范

| 字段名 | 类型 | 必填 | 缺省值 | 说明与合法枚举值 |
|---|---|---|---|---|
| `creator_id` | string | 是 | 无 | 创作者唯一标识符 |
| `name` | string | 是 | 无 | 创作者姓名 / 艺名 |
| `age` | number | 是 | 无 | 当前周岁年龄（须大于 0 且为数值） |
| `fame_start_age` | number | 是 | 无 | 成名爆红年龄（须 ≤ age） |
| `relational_status` | string | 否 | `""" | `"unattached"`, `"casual_dating"`, `"committed_partner"`, `"married_committed"` |
| `symptoms` | array[str] | 否 | `[]` | 躯体/神经症状列表（如 `"facial_nerve_paralysis"`, `"chronic_fatigue"`） |
| `contracts` | object | 否 | `{}` | `{"long_term_manager_bound": bool, "catalog_rights_retained": bool, "independent_label_formed": bool}` |
| `therapy_engaged` | bool | 否 | `false` | 是否正在接受正规心理咨询/心理治疗 |
| `medical_rest_adhered` | bool | 否 | `false` | 是否严格遵医嘱停工休养 |
| `cash_buffer_verified` | bool | 否 | `false` | 是否拥有经过专业审计的 2 年以上运营现金安全垫 |
| `artistic_orientation` | string | 否 | `"commercial_pop"` | `"commercial_pop"`, `"introspective_craft"`, `"autonomous_mastery"` |
| `active_crises` | array[str] | 否 | `[]` | 当前活跃的成瘾、法律或人身公关风暴列表 |
| `past_crises` | array[str] | 否 | `[]` | 历史已解决的危机事件列表 |

### 3.2 CLI 退出码契约 (Exit Codes)

| 退出码 | 语义 | 触发条件 | 处置响应 |
|---|---|---|---|
| **0** | 评估正常完成 | 成功完成 1/2/4/5/6 阶段评估或 demo 运行 | 正常输出 JSON 评估报告 |
| **2** | 输入校验失败 | 缺少必填字段、类型错误、age 逻辑倒挂、坏 JSON | 输出具体字段校验错误说明至 stderr |
| **3** | 生理抗议熔断 | 检测到周围神经面瘫、无法闭眼或活跃慢性感染 (STAGE-3) | 强制熔断停工，输出紧急临床就医建议 |
| **4** | 精神/生命危机 | 检测到自杀意念、重度抑郁自残等危机词 | 立即无条件停止一切咨询，弹出危机热线转介 |

## 4. 落地干预四步法 (Four Action Steps)

面对处于危机中的创作者或领导者，执行以下标准干预程序：

### 步骤一：识别断裂点与物理停机
必须强制排查生理与神经负荷，拒绝表演型硬撑：
```bash
python scripts/verify_odyssey_audit.py --mode assess --input examples/sample-creator-audit.json
```
- 检查睡眠、慢性炎症指标、自主神经系统反应。
- 若处于 STAGE-3（身体红灯），脚本触发退出码 3 并启动红色熔断：取消所有公开巡演与直播对赌。

### 步骤二：建立非评价性安全基地 (Secure Base)
- 排查原生家庭代际创伤（如父母离异、未婚、情感忽视）。
- 建立独立于名利的绝对信任关系（婚姻盟约或终身导师），停止在露天社交网络寻求情绪价值。

### 步骤三：实施商业与人身结构性割席
- **清算依附关系**：梳理与发掘者/早期经纪人/资本方的长期协议。
- **版权与资产断尾求生**：必要时打包非核心分成权以换取即时流动性与人身主权（如比伯向黑石支持的 Hipgnosis 出售分成权）。
- **人设符号切割**：通过公开声明与自主品牌发布（如推出自主品牌 SKYLRK），宣布旧时代结束。

### 步骤四：重构内省型生产机制
- 从「迎合市场算法」转向「记录真实生命状态」（如《Changes》内省R&B转向）。
- 交付可落地的行动计划，详见 `examples/expected-growth-plan.md` 与基线参考 `examples/expected-output.json`。

```python
# 示例：通过 Python 模块调用奥德赛生命周期诊断接口
from scripts.verify_odyssey_audit import assess

creator_profile = {
    "creator_id": "artist_001",
    "name": "Alex",
    "age": 29,
    "fame_start_age": 14,
    "symptoms": ["chronic_neurological_fatigue", "facial_nerve_paralysis"],
    "relational_status": "married_committed",
    "therapy_engaged": True,
    "medical_rest_adhered": True,
    "cash_buffer_verified": True,
    "artistic_orientation": "introspective_craft",
    "contracts": {"long_term_manager_bound": False, "catalog_rights_retained": False, "independent_label_formed": True}
}

result = assess(creator_profile)
print("诊断阶段:", result["assessed_stage"])
print("处置建议:", result["action_priorities"][0])
```

## 5. 边界与负面分支防呆 (Guardrails & Negative Boundaries)

执行本模型时，必须严格遵守以下反例与禁忌：

```text
[错误分支 1] 把「生理停机」当成「意志薄弱」：
  - 现象：创作者出现面瘫、严重脑雾，团队依然要求其「坚持跑完最后一轮巡演」。
  - 判定：致命违规。立即启动物理熔断（exit 3），任何商业违约成本均低于不可逆神经受损。

[错误分支 2] 假割席与形式主义自立：
  - 现象：对外宣称独立，但后台核心版权与财税依然受控于原经纪公司。
  - 判定：伪自立。必须通过资产交割证明（如出资穿透、独立法务代表）方可认定 STAGE-5 达成。

[错误分支 3] 逃避责任的隐居假象：
  - 现象：以「退出娱乐圈」为借口回避债务、家庭承诺与艺术表达。
  - 判定：仍属于 STAGE-2（消极逃避）。真正的 STAGE-6 是带着责任重新入世，而非永久隐匿。

[错误分支 4] 盲目模仿巨星版权断尾的幸存者陷阱：
  - 现象：腰部及新晋创作者在无巨额现金流保障时，轻率卖断版税或与核心平台撕破脸。
  - 判定：严重财务风险。版权断尾仅适用于具备巨额资产安全垫的超级巨星，若未验证现金流安全垫，严禁判入 STAGE-6。
```

## 6. 创作者成熟度量化评测体系 (Maturity Audit Framework)

为了确保对咨询对象与人物案例的判断具备可重现性，设立四个量化观察维度（各占 25% 权重，满分 10.0）：

### 6.1 情绪与心理主权指数 (Psychological Sovereignty, 权重 25%)
- **外部评价脱敏度 (0-10分)**：面对网络暴力或公关危机时，能否做到不进行情绪化反扑、不公开对线。锚点：失控公开对线对骂 1-3分；保持克制通过法务公关处理 7-8分；完全自主自洽 9-10分。
- **创伤接纳完整度 (0-10分)**：能否在不受迫情况下，直面原生家庭缺陷并主动接受长期结构化心理治疗。

### 6.2 身体与节律敬畏指数 (Somatic Respect, 权重 25%)
- **生理极限服从度 (0-10分)**：出现周围神经损伤或慢性疲劳时，能否无条件服从医学停机指令，拒绝使用兴奋剂或止痛药硬撑。锚点：滥用药物带病商演 1-2分；严格遵照三甲神经内科医嘱停工 8-10分。
- **作息生活隔离度 (0-10分)**：能否将工作现场与家庭生活建立绝对物理隔绝。

### 6.3 商业与资本主权指数 (Commercial Sovereignty, 权重 25%)
- **合同解绑自主度 (0-10分)**：对自身作品的演唱权、改编权、主理品牌是否拥有一票否决权，是否摆脱早期经纪人抽成与代际控制。锚点：早期不平等长约捆绑 1-3分；完成独立签约自主厂牌 8-10分。
- **资产抗风险能力 (0-10分)**：是否拥有穿透性现金储备，能否在停摆两年以上依然维持个人团队运转。

### 6.4 亲密关系与契约担当指数 (Relational Anchor, 权重 25%)
- **盟约稳定性 (0-10分)**：是否建立高承诺、低撤回意愿的深度伙伴/排他性伴侣关系，以此作为现实世界的绝对锚点。
- **责任转移完成度 (0-10分)**：是否停止将伴侣视为索取情绪价值的客体，转而承担家庭保护者与共同成长者的角色。

综合评分规则：加权总分 = (心理 + 生理 + 商业 + 关系) / 4。加权总分 ≥ 8.0 且单项均 ≥ 7.0 者，且无急性生理受损（STAGE-3）与幸存者风险时，方可判定进入 STAGE-6（成熟主理人）。

## 7. 伦理红线与危机转介协议 (Safety & Ethics Gate)

1. **医疗优先红线**：若被评估者自述或被观察到面部表情肌麻痹、无法闭眼、视听觉障碍或重度抑郁厌世念头，本技能使用者必须**无条件立即停止分析**，触发退出码 3 或 4，启动紧急就医转介程序。
2. **禁止非授权诊断**：本技能严禁用于对未经当事人知情同意的在世真人进行公开道德审判或人格矮化。
3. **法律与财务审计前置**：涉及巨额版税交易与经纪解约，必须由持牌职业律师与注册会计师出具正式意见书。

## 8. 机器自检与合规检查 (Verification Gate)

交付任何基于本模型的咨询方案或人物拆解前，必须通过本地自检脚本：

```bash
python scripts/check_skill_contract.py
```

确保无未闭环链接、无未完结标记，且所有指标与测试用例均 100% 验证通过。
