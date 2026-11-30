# MPKB 架构评审修订追踪

本版 0.4.0-draft 取代 0.3.0-draft（基线 fdf3ed2cfa829c4901ac6082b6a9b114f617156f）。旧版评审和重型联邦方案可在 Git 历史查看，不再构成现行强制约束。

| 审查项/需求 | 本版取舍 | 规范 |
| --- | --- | --- |
| 实际规模、单人维护 | 1–100 包，模块化单体，Git 权威源，简化为 28 项约束 | ARCHITECTURE / ROADMAP |
| 源身份与覆盖 | 项目/发行系列/构件分离、类型槽位与稳定 ID 分离；合法多值 | IDENTITY / TYPES / LAYERS |
| 任意继承复杂性 | 三主要层，固定基础候选 + 一次 add/replace/mask；撤销覆盖通过源修改 | LAYERS |
| 声明/实际行为混淆 | 明确 claim_kind，静态预测为方法+适用性；覆盖领域独立 | KNOWLEDGE / SCOPE |
| 事务、历史膨胀 | Git 提交/PR/校验和确定性导入，取消独立 ChangeSet、父修订链与重放账本；历史引用不强制在线 | REPOSITORY / PUBLISHING |
| 离线分析 | 默认文件/机制组、缓存/适配能力、证据和未知影响，M3 优先；深度/运行时可选 | OFFLINE-ANALYSIS / CHANGE-DETECTION |
| 游戏及包版本 | 保留 MC 基础、当前包有效机制和仍需的 Mod 例外；不强制旧包在线，短期发布回滚独立 | SCOPE / PUBLISHING |
| 多个 MPKB | 每个 Fork 独立；P1/P2 静态发现和选定实例只读；可选 P3 固定导入，P4 后置；取消联邦权威、保留承诺及签名网络 | INTEROP / DEPLOYMENT |
| 存储与索引 | 先全量有效索引、分块/正文复用；按域增量，差异索引仅实测需要 | STORAGE / STATIC-INDEX |
| 网页 LLM 准确性 | 普通 HTML 路由、语义索引、有效短摘要；长文共享；不让模型重算继承 | QUERY / STATIC-INDEX |
| 外部知识 | 全局参考资源记录+独立关联范围；链接与事实证据分开 | EXTERNAL-RESOURCES |
| 容量 | 完整短摘要独立计费，1/10/100 包负载、实际发布并集与归档 | STORAGE / DEPLOYMENT |

安全与版权不因精简取消：受信 Git 构建、不可信输入隔离、HTTPS origin 信任边界与完整性校验、请求预算、撤回优先、许可及来源追踪。明确不考虑旧架构兼容。本次确定设计约束和拟议格式，实际 Schema、性能、LLM 检索效果与平台限制尚待实现/实测；不部署。
