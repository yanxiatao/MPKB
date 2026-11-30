# MPKB 规范索引

状态：架构评审修订版（0.2.0-draft），目标知识协议 MPKS 0.2.0-draft。当前仍是设计基线，并非已实现或稳定协议。旧 schema=1 原型不构成兼容性约束；允许替换旧格式、编译器、SDK 与前端组件。原型仍可运行，Git 历史保留，无真实数据迁移义务。

## 核心规范

| 规范 | 职责 |
| --- | --- |
| [ARCHITECTURE.md](ARCHITECTURE.md) | 五个核心模块、20 项强制原则、依赖及边界 |
| [KNOWLEDGE.md](KNOWLEDGE.md) | 七类核心对象、证据、状态及引用 |
| [IDENTITY.md](IDENTITY.md) | 资源坐标、逻辑身份、规范化及哈希 |
| [SCOPE.md](SCOPE.md) | Pack Release / Profile / Observation、范围及覆盖 |
| [TYPES.md](TYPES.md) | 三档类型扩展、身份键和冲突 |
| [REPOSITORY.md](REPOSITORY.md) | 权威源、事务、并发、重放与最小治理 |
| [STORAGE.md](STORAGE.md) | 静态分片、定位、增量、容量与归档 |
| [PUBLISHING.md](PUBLISHING.md) | 不可变 Release、发布顺序、历史、撤回 |
| [QUERY.md](QUERY.md) | 只读会话、状态、分页、预算与 L1–L3 |
| [ROADMAP.md](ROADMAP.md) | 纵向闭环、阶段验收、待定决策 |
| [examples/README.md](examples/README.md) | 合成场景及预期 |

规范性术语见 ARCHITECTURE。各文档共同定义契约，冲突通过修订解决。JSON 片段是逻辑示例，不是已经通过正式 JSON Schema 的生产数据。M1 固定最小 Schema；M2 证明端到端闭环；后续规模化。预稳定期间允许破坏性变更，须记录原因与测试影响。

后续按实现需求补充详细治理、测试、安全、存储后端适配规范，并独立制定 LLM-AUTHORING 与 LLM-RETRIEVAL；不提前规定全部高级功能。旧 [原型格式](../docs/FORMAT.md) 仅供参考。

## 评审修订

见 [REVIEW-RESOLUTION.md](REVIEW-RESOLUTION.md)。本次未修改运行代码、部署配置或现有网站；验收场景尚未转化为自动执行的协议测试。
