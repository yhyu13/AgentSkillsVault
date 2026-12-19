# 粗/细 Vault 方案 Critique

## 判断：值得做，但“自动抓取 + 自动精华”必须拆成两级，不能直接自动合并

这个想法最有价值的地方是把三类动作分开了：

1. **发现**（粗 vault）：低成本、多来源、允许噪声；
2. **验证**（粗 vault 评分 + 精 vault 准入）：安全、许可证、结构、本地可跑；
3. **编排**（细 vault 的 22 hub）：只保留精选 skill，控制常驻 token。

如果三件事混在一个 repo 里，结果通常是“候选越来越多、常驻列表也越来越大”，系统提示词被候选污染。

## 主要风险

| 风险 | 为什么危险 | 设计对策 |
|---|---|---|
| star/最新 ≠ 质量 | 现有 SKILL_RADAR 已经证明 star 与专业深度可反相关 | star 评分只占 10%；主要看结构、匹配度、本地可验证性、安全 |
| 自动执行第三方脚本 | skill 可能含 curl pipe sh、读 ssh key、外传数据 | 默认只静态扫描；高风险直接 quarantine；执行必须人工白名单 |
| 无许可证/不可追溯 | 无法合规复用或回滚 | 每条记录固定 repo+commit+license+source_url+content_hash |
| 同名/重复/漂移 | 细 vault 已有同名 skill，自动复制会冲突 | 同名进 duplicate；细 vault 编译器只 staging，不自动改 SKILL/ |
| 本地不可验证 | 需要 SaaS 账号/付费 API 的 skill 看起来很热，但本机不能验收 | 缺许可证/需凭证只进 review；本地验证需要 verification receipt |
| 仓库边界 | 粗仓库如果放进细 repo 被 manifest 扫描，会重新把候选装进常驻列表 | 粗 vault 必须是 sibling repo 或明确排除目录；编译器只读 exports |
| 自动循环失控 | GitHub Search 额度有限、每天新增成百上千 | cycle 单轮有 limit；建议每日一次 scheduler；先小范围 domains |
| “精华”定义不清 | 只按分数容易把风格相似但低价值的 skill 推上来 | 细 vault 的 hub 路由 + 人工/Agent 审批 + 使用遥测（后续） |

## 关于“粗 skill → 精华 skill”

可行，但要区分两种转换：

- **筛选（selection）**：粗 vault 的原 skill 原封不动地成为细 vault 候选；只做验证和归类。最安全，优先做。
- **蒸馏（compilation）**：把多个粗 skill 合并成 1 个更通用的 hub/精华 skill。价值更高，但需要评审，自动合并极易丢细节。建议在筛选跑稳后，用“重复/重叠聚类报告 + 人工确认”做第二批。

## 结论

- 两个 repo 的边界成立：**粗 vault 是数据湖，细 vault 是发布库**。
- 当前 scaffold 已按这个边界搭建：粗 vault 发现/抓取/评估/导出；细 vault 只做 staging 编译。
- 真正全自动的 promotion 还没开启；需要先有（1）本地验证 receipt（2）真实使用遥测（3）安全白名单。这三个就是下一阶段 gate。
