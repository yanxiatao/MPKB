# 架构评审修订追踪

基线：dd81553222b715aa1c06f8adf9f711eb0e5efca3；原评审修订目标：0.2.0-draft。下表为设计层解决方案，不表示实现/性能已验证。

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


## 0.3.0-draft 统一修订

基线：5ba20f8cb77badb0ebcab8263429d748943c323b。前述评审措施保留其目标，但以下契约替代旧 Profile 源绑定和历史版本策略。以 0.3.0-draft 规范正文为准，不为旧架构实现迁移/兼容层。

| 讨论事项 | 设计调整 | 规范 |
| --- | --- | --- |
| MC/Mod 机制共享 | 按 MC 版本的通用 Mod Layer；目标组合固定；Mod 精确版本例外按包有效机制，delta 可选 | LAYERS / SCOPE |
| 源绑定重复及覆盖 | Layer 源绑定 + Snapshot 有效投影；明确覆盖关系、前态、屏蔽/恢复、冲突 | KNOWLEDGE / LAYERS / REPOSITORY |
| 离线分析成本 | 全局内容/规则缓存、Fast/Deep、有限静态解析、Verify 可选 | OFFLINE-ANALYSIS |
| 版本变更检测 | 指纹和覆盖证据、不确定影响传播，未发现变化不等于未变 | CHANGE-DETECTION / SCOPE |
| MC 历史与包历史分离 | 长期保留 MC 基线、默认当前包发行版、短期发布及审计/依赖保留 | PUBLISHING / STORAGE |
| 社区 Fork、跨账户 | 独立/分区/镜像，authority 与托管分离，固定目录/发布依赖、保留责任、故障降级 | FEDERATION / DEPLOYMENT / QUERY |
| 静态容量 | 共享索引及文档、稳定节点分配、真实资产并集预检；100 包工程/500 包压力目标 | STORAGE / DEPLOYMENT |
| 外部知识 | 独立链接资源类型、适用版本/语言/主题、证据分离、可选检查、不镜像媒体 | EXTERNAL-RESOURCES / TYPES / QUERY |
| 架构重建 | 不考虑旧草案、API、Schema、代码及发布格式兼容 | ARCHITECTURE / ROADMAP |

新增设计风险的处理：外部依赖保留不能靠本地 GC 猜测；未授权覆盖只作用于本分区组合；跨节点固定依赖可验证；外站失效不阻断内部静态构建；共享索引不得泄漏另一环境适用性。精确 Schema、长期归档、认证实现、容量参数及真实分析覆盖仍待实现实测。
