# MPKB 规范索引

当前目标架构：0.4.1-draft。单人部署为主，1–100 包/实例；可 Fork 独立部署与轻量实例互联。不同已收录 MC 版本独立保留，每包默认当前受支持版本。旧原型及草案无兼容/迁移要求。0.4.1 为深度审计收敛修订，保留 28 项约束和五种职责；以下为当前设计基线，不代表已实现。

| 规范 | 职责 |
| --- | --- |
| [ARCHITECTURE.md](ARCHITECTURE.md) | 28 项约束、五种逻辑职责 |
| [KNOWLEDGE.md](KNOWLEDGE.md) | 源知识、具体命题证据、有效投影 |
| [IDENTITY.md](IDENTITY.md) | 项目/构件身份、知识槽位、引用与哈希 |
| [LAYERS.md](LAYERS.md) | 原版/Mod/包有限组合、条件单元 |
| [SCOPE.md](SCOPE.md) | 版本、条件、适用性与覆盖 |
| [TYPES.md](TYPES.md) | 类型注册与扩展 |
| [REPOSITORY.md](REPOSITORY.md) | Git 优先治理及自动产出对账 |
| [OFFLINE-ANALYSIS.md](OFFLINE-ANALYSIS.md) | 离线优先生产、缓存、报告与安全 |
| [CHANGE-DETECTION.md](CHANGE-DETECTION.md) | 机制指纹、差异与未知影响 |
| [EXTERNAL-RESOURCES.md](EXTERNAL-RESOURCES.md) | 跨版本 Wiki、教程、视频、证据 |
| [STATIC-INDEX.md](STATIC-INDEX.md) | Content/Row/机器摘要、固定 HTML 修订路径与导航 |
| [STORAGE.md](STORAGE.md) | 物理三投影、容量模型、分批构建及归档 |
| [QUERY.md](QUERY.md) | search/get、固定范围、预算及 LLM |
| [PUBLISHING.md](PUBLISHING.md) | 单实例多节点一致发布、串行写入、回滚和撤回 |
| [DEPLOYMENT.md](DEPLOYMENT.md) | Fork、静态托管和容量预检 |
| [INTEROP.md](INTEROP.md) | 静态实例发现、来源许可、目录预算及可选导入 |
| [ROADMAP.md](ROADMAP.md) | 实现阶段、M2 早期基准及验收闸门 |
| [REVIEW-RESOLUTION.md](REVIEW-RESOLUTION.md) | 评审取舍及现行基线 |
| [examples/README.md](examples/README.md) | 合成语义场景 |

核心在无 MC、模型、peer 或外站访问情况下可独立构建、查询；远程实例仅是独立可选来源。以 ARCHITECTURE 的强制原则及各专项规范为准。JSON/HTML 示例均为合成草案；M1/M2 固定实际 Schema 和测试，不能当已实现协议。旧原型已从当前代码树移除，历史保留于 Git；不提供兼容目标。[M1 实现契约](../protocol/README.md) 记录当前正式字段和最小实现边界。此前完整联邦设计由 Git 历史保留，不是当前规范。
