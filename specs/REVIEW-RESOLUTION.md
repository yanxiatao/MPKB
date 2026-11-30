# 架构评审修订追踪

基线：dd81553222b715aa1c06f8adf9f711eb0e5efca3；本修订目标：0.2.0-draft。下表为设计层解决方案，不表示实现/性能已验证。

| 评审项 | 修订措施 | 规范 | 实现闸门 |
| --- | --- | --- | --- |
| P0-1 对象过度拆分 | 七类核心对象，逻辑分离物理聚合 | KNOWLEDGE / STORAGE | M1/M2 |
| P0-2 跨包身份与去重冲突 | 上下文资源坐标、稳定逻辑 ID、固定资源映射 | IDENTITY | M1/M2 |
| P0-3 环境爆炸/未知碰撞 | Pack Release、Profile、Observation 三层 | SCOPE | M1/M2 |
| P0-4 多值事实与唯一性 | 来源身份/冲突键、基数与条件语义 | TYPES / KNOWLEDGE | M2/M3 |
| P0-5 Binding 并发丢失 | ChangeSet、源根 CAS、逐目标状态哈希、重放 | REPOSITORY | M2/M3 |
| P0-6 权威源未落实 | 固定 Git 源、分批持久数据、可重建工作状态、恢复 | REPOSITORY | M2 |
| P1-7 更新写放大 | 追加块、固定定位、分页、压实规划 | STORAGE | M4 |
| P1-8 历史与容量 | 游戏/修订/发布分层保留、可达性、撤回 | PUBLISHING | M4 |
| P1-9 文档爆炸 | 聚合正文、分层词典、稳定锚点、字节预算 | STORAGE / QUERY | M2/M4/M5 |
| P1-10 跨节点发布 | current → 固定 Release、并集发布、验证、恢复 | PUBLISHING | M2/M4 |
| P1-11 类型 DSL 风险 | L1 Schema、有限 L2 声明、可选受信 L3 | TYPES | M1/M2 |
| P1-12 规范化陷阱 | 严格解析、业务规则先行、成熟 JCS 与 golden vectors | IDENTITY | M1 |
| LLM 独立性及网页检索 | 生产/查询独立，L1/L2/L3 能力，简化贡献 | ARCHITECTURE / REPOSITORY / QUERY | M2/M5/M6 |
| P2 过度设计 | 模块化单体、三个变更原语、简单条件、延后高级能力 | ARCHITECTURE / ROADMAP | 全程 |
| 开发顺序 | 先最小纵向闭环，再规模化与治理完善 | ROADMAP | M2 |

额外明确的设计决策：初期 Git 分批知识源 + 可选 SQLite 工作数据库；源根不一致保守拒绝而非自动 rebase；物理归档与权威源分离；M2 默认热保留两个 Release 及拟定七天支持窗口；初始块及查询预算仅为可调整实验参数；公开签名/认证策略需在正式发布前确定并测试。具体库、Schema、长期归档介质和最终阈值待后续实测。未运行新协议测试，未部署。
