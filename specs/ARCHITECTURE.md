# MPKB 精简总体架构

版本：0.4.0-draft（替代 0.3.0-draft）。基础设施设计，不表示已实现。架构重建不要求旧草案、Schema、SDK、原型、部署模板或数据兼容；无迁移器/双轨义务。

## 1. 定位

面向单人维护、单实例部署为主、每实例 1–100 个整合包的 Minecraft 知识库构建框架。多个贡献者通过 Git PR 协作；任何人可 Fork 并独立部署，亦可显式互联以发现和查询其他实例。一个实例可由多个静态托管节点承载，但不能把节点误作独立知识权威。无强制联邦、共享账户、运行时跨实例依赖、在线数据库或动态代理。

知识按 MC 版本维护：原版、Mod 通用知识、当前整合包覆盖。精确 Mod 发行版本及配置/联动例外以包的实际有效知识为准；不强制独立 Mod 历史 Wiki。保留不同已收录 MC 版本，每个包默认仅支持一个明确当前发行版（必要时若干规则模式）。外部 Wiki、教程和视频为独立参考知识。优先自动化离线提取，复杂机制按需深入。现阶段用合成数据建设和验收基础设施，不急于接入真实包。

## 2. 核心约束

MUST 为强制，SHOULD 为默认（偏离记录理由），MAY 为可选。阶段门槛由 ROADMAP 限定；不把所有后续优化变成初期实现条件。

| ID | 要求 |
| --- | --- |
| ARC-001 | 核心协议 MUST 独立于模型、游戏加载器、UI、托管平台及工作数据库。 |
| ARC-002 | 人工、离线提取、外部导入、确定性计算、可选运行时和 LLM MUST 共用校验/写入入口。 |
| ARC-003 | 读写分离；查询或 LLM 回答 MUST NOT 隐式写入或发布。 |
| ARC-004 | 确定性提取、计算、校验 SHOULD 优先用程序；默认不调用模型或启动 Minecraft。 |
| ARC-005 | 逻辑身份、知识槽位、正文、范围、证据、物理位置 MUST 分离语义，不强制各自持久化对象。 |
| ARC-006 | 当前已接受源由 Git 固定 commit 与分批数据确定；生成产物/缓存不得作为事实源。 |
| ARC-007 | MC 版本 MUST 隔离；Mod 通用维护范围不证明全部发行版实际生效。 |
| ARC-008 | 包有效知识 MUST 由已知基础及有限显式覆盖构建，未解析冲突不得自动选胜者。 |
| ARC-009 | 文件声明、静态预测、实际行为及参考资料 MUST 区分；接受不等于验证。 |
| ARC-010 | 未发现变化 MUST NOT 推断已确认未变；未知影响按领域传播，覆盖及否定层次明确。 |
| ARC-011 | 默认分析 MUST NOT 执行不可信 JAR、脚本或注入代码；缓存按内容、规则及相关环境复用。 |
| ARC-012 | 核心 MUST 在无 Analyzer、无 LLM、无外站访问且无互联实例时独立运行。 |
| ARC-013 | LLM Authoring、Retrieval MUST 可独立启用/移除；前者无审批权，后者只读。 |
| ARC-014 | 默认公开读取 MUST 仅用静态 HTTP；不要求 Worker 运行脚本、Range、服务端搜索或向量数据库。 |
| ARC-015 | Builder MUST 生成相同有效投影的机器索引和可读摘要；客户端不重算游戏继承。 |
| ARC-016 | 普通网页读者 MUST 能通过无 JS 语义链接找到包内实际结论及来源；不承诺 LLM 自动联网或遵循导航。 |
| ARC-017 | 分片、查询、解析与构建预算 MUST 有界；超限显式拒绝、分页或标明不完整。 |
| ARC-018 | 不可变发布资产 MUST 校验哈希并在承诺窗口内保留；查询固定发布/视图，不混用 current。 |
| ARC-019 | 已收录的 MC 版本长期维护；旧包发行版默认不在线，保留必要源审计与短期发布回滚。 |
| ARC-020 | 每个实例 MUST 能独立部署、自持凭据；同实例多节点共享单一发布计划。 |
| ARC-021 | 实例互联 MUST 为显式配置、有限静态目录；远程查询独立上下文，不自动合并不同来源。 |
| ARC-022 | 本地发布 MUST NOT 依赖其他实例持续在线；可选知识导入固定来源、许可和字节，接受后保存本地。 |
| ARC-023 | 网络/节点失败、未收录、旧版退役和游戏事实不存在 MUST 区分。 |
| ARC-024 | Wiki、教程、视频 MUST 可独立检索；默认仅链接及合法元数据，链接不证明机制。 |
| ARC-025 | 外部数据、Schema、网页内容和提案 MUST 不被自动当代码或指令执行；限制资源/网络访问。 |
| ARC-026 | 受信构建/部署 MUST 与不可信 PR 分离；公开源不含敏感证据或凭据。 |
| ARC-027 | 先模块化单体、确定性全量编译；按包/Mod/领域增量及更复杂存储只在实测需要时引入。 |
| ARC-028 | 不考虑旧架构兼容；新架构自己的固定发布一致性与短期回滚仍须满足。 |

## 3. 实现边界

五种职责保留为同一代码库的逻辑模块，不要求五套独立框架或服务。

| 职责 | 最小实现 |
| --- | --- |
| Protocol | 类型、身份/slot、范围、证据、纯校验 |
| Repository | Git 分批源、统一导入校验、接受与提交 |
| Compiler | 有限组合、有效视图、数据块、双索引及 HTML |
| Distribution | 容量预检、静态节点清单、发布/回滚、可选互联目录 |
| Query | Read SDK、发现、检索、分页及状态 |

人工/Analyzer/LLM → Write SDK 或 CLI 提案 → Git 接受 → Builder（Compiler + Distribution）→ 静态站点/数据/索引/文档 → Read SDK 或普通网页。CLI 统一管理、可在本地或 CI 执行；Rspress 仅应用层，可复用原官方主题。LLM Authoring 可选用只读上下文，输出候选；Retrieval 可用静态文档、SDK 或可选 MCP，不需模型服务。

## 4. 规范入口

[KNOWLEDGE](KNOWLEDGE.md)、[IDENTITY](IDENTITY.md)、[SCOPE](SCOPE.md)、[TYPES](TYPES.md)、[LAYERS](LAYERS.md) 定义源知识及组合；[REPOSITORY](REPOSITORY.md) 使用 Git 而非独立事务数据库。[OFFLINE-ANALYSIS](OFFLINE-ANALYSIS.md)、[CHANGE-DETECTION](CHANGE-DETECTION.md) 定义可选生产工具，不属于 Compiler 依赖。[EXTERNAL-RESOURCES](EXTERNAL-RESOURCES.md) 定义跨版本参考链接。

[STORAGE](STORAGE.md)、[STATIC-INDEX](STATIC-INDEX.md)、[QUERY](QUERY.md) 定义有界机器索引、语义导航及有效摘要。[PUBLISHING](PUBLISHING.md)、[DEPLOYMENT](DEPLOYMENT.md)、[INTEROP](INTEROP.md) 定义单实例多静态节点、独立 Fork 与轻量发现/读取。单人维护不引入全球 authority、分区发布者、跨组织保留承诺、数字签名网络、分布式事务、自动全网爬取或存储调度。

[ROADMAP](ROADMAP.md) 定义 1/10/100 包目标及阶段验收。目标目录 protocol/、knowledge/、core/、sdk/、cli/、site/、deploy/、tools/analyzer/、integrations/llm/、fixtures/、tests/；按实际实现建立，不预建空框架。此次只更新规范及场景，不部署、不接入真实数据。
