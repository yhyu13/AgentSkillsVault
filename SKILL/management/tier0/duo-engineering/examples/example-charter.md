# 示例：一次真实的双人配对（脱敏）

这是把五条机制落到一次两周迭代里的示例。名字用 A / B，数字是为了演示闸门而写的，不是效果承诺。

## 章程摘要

```json
{
  "version": 1,
  "duo": {"name": "ingest-core", "mission": "共同拥有数据接入链路，从新源到可查询不超过一天", "horizon_months": 6},
  "members": [
    {"id": "a", "primary": "generator", "secondary": "stabilizer",
     "owns": ["新源接入原型", "失败场景清单"], "deep_skills": ["消息队列"]},
    {"id": "b", "primary": "stabilizer", "secondary": "generator",
     "owns": ["接口与重试原语", "回归测试"], "deep_skills": ["存储引擎"]}
  ],
  "shared_artifact": "一个仓库、一条分支、一台配对机",
  "stop_protocol": {"signal": "手离键盘，五指张开", "meaning": "我们不在同一个问题上，先复述目标", "cooldown_min": 2},
  "cadence": {"pair_days_per_week": 2, "session_min": 120, "swap_min": 60},
  "decision_log": "decisions.md",
  "no_blame": true
}
```

## 两天的会话记录

第一天：120 分钟，共享 108 分钟，交换 2 次，喊停 1 次。痛点「手写重试与去重」出现第 1 次。

第二天：120 分钟，共享 96 分钟，交换 2 次，喊停 0 次。同一痛点又出现两次（会话内 `count=2`，跨会话累计 3 次），触发原语设计：

- 名字：`IngestPolicy`
- 输入：源描述、失败分类
- 输出：统一的重试/去重决策
- 失败行为：不可重试错误直接落到死信队列
- 消费者：两个新源 + 一个旧源迁移

## 审查结果

```text
== session: sessions/day2.json
RESULT  PASS  0 blocking, 0 warning
```

单看 day2 文件只有两次，但 `duo_audit.py report sessions/` 会把两天的计数相加，看到累计三次与原语。共享时长 96 / 120 = 0.80，高于 0.60；0.5–0.6 提示更像并行工作，低于 0.5 直接判失败。

## 这个例子说明了什么

- 原语不是「重构」，是在第三次重复时被迫做出的抽象。
- 停止协议只用了一次，但那一次避免了把分歧拖到第二天。
- 交换驾驶位两次，让 B 也能解释 A 的原型，A 也能改 B 的接口。

## 这个例子没有说明什么

- 没有证明产出提高了多少。没有对照组。
- 没有证明两个人关系变好。只证明记录里机制被执行了。
