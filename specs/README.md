# MPKB 规范索引

状态：开发基线（draft，非稳定发布）。总体架构 0.1.0-draft；目标知识协议 MPKS 0.2.0-draft。

本规范组定义重新设计的 MPKB。旧版 schema=1、编译器和 SDK 是可运行的原型，不是新架构的兼容性约束。新旧格式不得使用相同协议版本号。允许直接替换不合适的实现，不要求迁移虚构演示数据。

## 阅读顺序

| 规范 | 职责 |
| --- | --- |
| [ARCHITECTURE.md](ARCHITECTURE.md) | 总体架构、强制原则、模块边界 |
| [KNOWLEDGE.md](KNOWLEDGE.md) | 逻辑知识对象、证据、修订、依赖和提案 |
| [TYPES.md](TYPES.md) | 类型注册、扩展、验证及兼容性 |
| [IDENTITY.md](IDENTITY.md) | 标识、引用和规范化哈希 |
| [SCOPE.md](SCOPE.md) | 环境、适用范围、版本继承及覆盖率 |
| [ROADMAP.md](ROADMAP.md) | 重建顺序、淘汰旧模块、阶段验收 |
| [examples/README.md](examples/README.md) | 合成场景与预期行为 |

MUST / MUST NOT 为强制要求；SHOULD / SHOULD NOT 为默认要求，偏离需记录理由；MAY 为可选能力。架构约束优先于各模块实现，子规范之间的矛盾通过修订解决。JSON 片段为逻辑示例，不能作为已通过正式 JSON Schema 的证明。

协议未稳定前允许不兼容变更，必须记录变更原因及受影响的测试；正式稳定后另行制定迁移策略。

## 待制定子规范

- GOVERNANCE.md：事务、状态机、审核、冲突及回滚。
- STORAGE.md：持久化布局、分片、分页、节点分配、历史保留及回收。
- QUERY.md：只读查询、错误语义、分页、资源预算。
- PUBLISHING.md：发布清单、认证、跨节点完整性及故障恢复。
- TESTING.md：协议一致性测试、容量基准、验收门槛。
- LLM-AUTHORING.md 与 LLM-RETRIEVAL.md：独立可选的两套集成规范。

[旧原型格式](../docs/FORMAT.md)仅供参考；目前现有代码仍运行该格式。本文档组不是新协议实现或新部署完成的声明。
