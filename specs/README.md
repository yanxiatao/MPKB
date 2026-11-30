# MPKB 规范索引

状态：0.3.0-draft（分层、离线优先、联邦与外部资源统一基线）。目标 MPKS 0.3.0-draft。架构重建期间不考虑旧原型及旧草案历史兼容，允许直接替换代码、格式、Schema、SDK、部署模板；不开发迁移器/双轨。新协议未实现，游戏版本区分和新架构自身的发布回滚仍需保留。

| 规范 | 职责 |
| --- | --- |
| [ARCHITECTURE.md](ARCHITECTURE.md) | 五核心模块与 48 项架构原则 |
| [KNOWLEDGE.md](KNOWLEDGE.md) | 七类核心持久化对象、源绑定与有效投影 |
| [LAYERS.md](LAYERS.md) | 原版、Mod 通用、联动、包差异及组合 |
| [SCOPE.md](SCOPE.md) | MC 版本、Profile、适用性、证据、覆盖 |
| [IDENTITY.md](IDENTITY.md) | 资源/变体/集合、身份、跨分区引用及 JCS |
| [TYPES.md](TYPES.md) | 通用类型及扩展、安全和业务语义 |
| [EXTERNAL-RESOURCES.md](EXTERNAL-RESOURCES.md) | 外部 Wiki、教程、视频、文档、引用及检索 |
| [REPOSITORY.md](REPOSITORY.md) | 权威分层源、授权、原子事务及恢复 |
| [OFFLINE-ANALYSIS.md](OFFLINE-ANALYSIS.md) | 可选离线 Analyzer、缓存、报告契约 |
| [CHANGE-DETECTION.md](CHANGE-DETECTION.md) | 机制指纹、影响与继承证据 |
| [STORAGE.md](STORAGE.md) | 多级复用、分块、索引、容量及归档 |
| [PUBLISHING.md](PUBLISHING.md) | 固定发布、保留、回滚与撤回 |
| [FEDERATION.md](FEDERATION.md) | 联邦身份、目录、依赖、保留责任和信任 |
| [DEPLOYMENT.md](DEPLOYMENT.md) | 独立、分区、镜像部署 |
| [QUERY.md](QUERY.md) | 只读会话、基线/包、资源目录、L1–L3 |
| [ROADMAP.md](ROADMAP.md) | 纵向验收、阶段闸门及待定事项 |
| [REVIEW-RESOLUTION.md](REVIEW-RESOLUTION.md) | 评审问题及历次修订追踪 |
| [examples/README.md](examples/README.md) | 合成验收场景 |

规范性术语见 ARCHITECTURE。核心必须能在不启动 MC、不调用模型、不访问外部网站且无公共联邦目录的情况下运行。默认保留各已收录 MC 版本；每包仅公开当前受支持发行版；仍被依赖的基础层、短期发布及必要审计依照 PUBLISHING/FEDERATION 保留。外部链接是独立参考资源而非强制外站内容依赖。

各文档共同定义契约；冲突通过修订解决。JSON 片段为逻辑示例而非最终 Schema。M1 固定最小协议，M2 以合成数据/报告及两个本地静态源验证闭环，M4 规模化；LLM Authoring/Retrieval 及 Analyzer 仍为独立可选适配。旧 [原型格式](../docs/FORMAT.md) 仅是现有演示实现说明，无兼容要求。此次只改规范及合成场景，不修改运行代码或部署配置。
