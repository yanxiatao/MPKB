# MPKB 规范索引

当前目标架构：0.6.0-draft。单人部署、1–100 包/实例、独立 Fork 与轻量静态互联。不同 MC 版本保留，每包默认当前受支持发行版。无旧架构/协议/SDK/物理格式兼容或迁移义务；以下为目标设计，不表示已实现。

| 规范 | 职责 |
| --- | --- |
| [ARCHITECTURE.md](ARCHITECTURE.md) | 31 项约束、五种逻辑职责 |
| [KNOWLEDGE.md](KNOWLEDGE.md) | 源知识、具体命题证据、有效投影 |
| [IDENTITY.md](IDENTITY.md) | 项目/构件身份、知识槽位、引用与哈希 |
| [LAYERS.md](LAYERS.md) | 原版/Mod/包有限组合、条件单元 |
| [SCOPE.md](SCOPE.md) | 版本、条件、适用性与覆盖 |
| [TYPES.md](TYPES.md) | 类型注册与扩展 |
| [REPOSITORY.md](REPOSITORY.md) | Git 优先治理及自动产出对账 |
| [OFFLINE-ANALYSIS.md](OFFLINE-ANALYSIS.md) | 离线优先生产、缓存、报告与安全 |
| [CHANGE-DETECTION.md](CHANGE-DETECTION.md) | 机制指纹、差异与未知影响 |
| [EXTERNAL-RESOURCES.md](EXTERNAL-RESOURCES.md) | 跨版本 Wiki、教程、视频、证据 |
| [STATIC-INDEX.md](STATIC-INDEX.md) | 类型化对象、三查询根、混合邻接、共享摘要及统一 HTML |
| [STORAGE.md](STORAGE.md) | 体积与构建优先、物理投影、复用及容量 |
| [INCREMENTAL.md](INCREMENTAL.md) | 增量失效、跨版本投影、稳定分片、缓存与验收 |
| [BUILD.md](BUILD.md) | 磁盘辅助编译、有界逻辑 View 哈希、双向语义验证 |
| [QUERY.md](QUERY.md) | 名称发现、对象关系、知识详情、固定范围及预算 |
| [PUBLISHING.md](PUBLISHING.md) | 单实例多节点一致发布、串行写入、回滚和撤回 |
| [DEPLOYMENT.md](DEPLOYMENT.md) | Fork、静态托管和容量预检 |
| [INTEROP.md](INTEROP.md) | 静态实例发现、来源许可、目录预算及可选导入 |
| [ROADMAP.md](ROADMAP.md) | 实现阶段、M2 早期基准及验收闸门 |
| [REVIEW-RESOLUTION.md](REVIEW-RESOLUTION.md) | 评审取舍及现行基线 |
| [examples/README.md](examples/README.md) | 合成语义场景 |

核心在无 MC、模型、peer 或外站时可独立构建、查询。以 ARCHITECTURE 及专项规范为准；M2-R1–R6 固定并验证实际实现。旧设计保留于 Git 历史，当前原型尚待重构；[代码状态](../core/README.md)。所有场景为合成设计，不代表已执行测试。
