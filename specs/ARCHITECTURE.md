# MPKB 总体架构与设计规范

版本：0.3.0-draft（分层、离线优先及联邦修订版）  
状态：开发基线；不是已实现功能声明。MPKS 0.3.0-draft 是全新设计基线。架构重建期间不要求兼容任何旧原型或旧草案格式、API、SDK、工作流、资产或 Schema；允许直接替换，无迁移器、双轨读取或兼容层义务。游戏版本隔离和新架构发布回滚不属于旧架构兼容性。

## 1. 定位与边界

MPKB 是按 Minecraft 版本组织、以 Mod + MC 通用知识复用和整合包实际有效机制为核心、支持独立部署及自愿联邦发布的静态优先知识库框架。默认只公开每包一个明确受支持发行版（可有多个 Profile）；已收录的不同 MC 版本长期独立维护。现阶段交付的是经过合成数据验证的完整基础设施，而不是实际整合包知识。核心不得要求模型、在线数据库、常驻后端或付费服务。百万级是需要实测的目标，不是当前能力或永久免费承诺。

## 2. 强制原则

MUST / MUST NOT 表示强制要求，SHOULD 表示默认要求（偏离必须记录理由），MAY 表示可选能力。M2 最小闭环、M7 完整架构验收及未来扩展的不同要求见 [ROADMAP](ROADMAP.md)，不能把所有未来能力解释成 M1 的实现门槛。

| ID | 要求 |
| --- | --- |
| ARC-001 | 核心协议 MUST 独立于 LLM、UI、存储平台、数据库及游戏加载器。 |
| ARC-002 | 人工、程序提取、外部导入、确定性推导、LLM 辅助 MUST 使用统一写入契约，不要求经由 LLM。 |
| ARC-003 | 读写 MUST 分离；查询 MUST NOT 隐式提交或发布知识。 |
| ARC-004 | 可确定性提取、验证、计算的工作 SHOULD 由程序完成。 |
| ARC-005 | 正文、逻辑身份、环境绑定、证据、状态、物理位置 MUST 具有独立语义；不要求物理拆表或逐对象下载。 |
| ARC-006 | 不可变对象 MUST NOT 原地覆盖；被承诺保留的发布及快照引用 MUST 可达，依法撤回例外须明确标识。 |
| ARC-007 | 缺失、未知、零、不适用、否定、查询失败 MUST 区分。 |
| ARC-008 | 基础扩展类型 SHOULD 仅通过注册数据接入；复杂计算可使用受信插件。 |
| ARC-009 | 已接受的事实 MUST 有可追溯来源或派生依据；接受不等于实测验证。 |
| ARC-010 | 默认公开读取 MUST 可由静态 HTTP 完成，不需动态 Worker 脚本。 |
| ARC-011 | 移除全部 LLM 集成后核心生产、治理、编译、读取和发布 MUST 可运行。 |
| ARC-012 | LLM Authoring 与 Retrieval MUST 独立接口、权限、启用和测试。 |
| ARC-013 | 发布 MUST 通过确定性完整性校验；不可信贡献不得接触部署凭据。 |
| ARC-014 | 初期 SHOULD 为模块化单体；逻辑边界不等于进程、服务或独立软件包。 |
| ARC-015 | 超出容量或查询预算 MUST 明确失败、分页或报告不完整，不静默丢弃。 |
| ARC-016 | 外部内容、扩展声明和证据 MUST 视为不可信数据，不自动执行代码或提示词。 |
| ARC-017 | 架构重建期 MUST NOT 将旧原型、草案协议、SDK、部署格式兼容作为约束；允许直接替换，无虚构数据迁移义务。 |
| ARC-018 | 已接受的权威知识源与发布产物 MUST 分离；索引、UI、缓存不是事实源。 |
| ARC-019 | 跨节点读取 MUST 固定选定 Release 及其依赖闭包；联邦会话还固定 Catalog Revision。不得混用未选定的新资产。 |
| ARC-020 | 稳定身份与内容相等 MUST 分开；资源引用解析必须在固定目标 Snapshot 内进行。 |
| ARC-021 | 知识 SHOULD 在证据允许的最大范围内维护；源绑定按 Layer，查询投影按 Snapshot。 |
| ARC-022 | 知识层复用 MUST 与目标环境适用性验证分离。 |
| ARC-023 | Layer/Composition Plan MUST 固定修订及明确覆盖关系，不得动态修改历史快照。 |
| ARC-024 | 未检测到变化 MUST NOT 被当成机制未变的证明。 |
| ARC-025 | 默认离线分析 MUST NOT 执行不可信 Mod、整合包脚本或注入插件。 |
| ARC-026 | 离线、运行时、人工、导入、确定性推导和 LLM MUST 可独立生产提案。 |
| ARC-027 | 分析报告 MUST 记录证据、方法、覆盖边界、未知影响。 |
| ARC-028 | 分析缓存 SHOULD 按内容、规则及相关环境依赖复用。 |
| ARC-029 | 继承、覆盖和未知影响 SHOULD 在构建阶段计算；客户端不得遍历无界历史链。 |
| ARC-030 | Analyzer MUST NOT 绕过 Repository；Compiler MUST NOT 依赖游戏文件解析器。 |
| ARC-031 | 核心验收 MUST 不要求启动 Minecraft 或调用模型。 |
| ARC-032 | 未知修改 MUST 在潜在影响域内保守传播，解除阻断须有依据。 |
| ARC-033 | MUST 不强制单一仓库、账户或托管平台。 |
| ARC-034 | 独立部署 MUST 可脱离公共目录运行。 |
| ARC-035 | 联邦目录及节点发现 MUST 支持纯静态读取。 |
| ARC-036 | 发布者、分区和节点身份 MUST 与物理地址分离。 |
| ARC-037 | 跨分区引用 MUST 固定发布/对象及保留责任。 |
| ARC-038 | 社区节点 MUST NOT 未经授权修改其他 authority 的权威知识。 |
| ARC-039 | 节点不可用 MUST NOT 解释为知识不存在。 |
| ARC-040 | MAY 为同一不可变资产提供授权镜像；读取 MUST 校验预期哈希。 |
| ARC-041 | 整合包默认只承诺当前受支持发行版；历史包版本完整在线查询非必需。 |
| ARC-042 | 已收录的 MC 版本及其 Mod 通用知识 MUST 独立保留维护，不因包升级自动淘汰。 |
| ARC-043 | 精确 Mod 版本、配置、联动的特殊机制以目标整合包有效知识为准；缺证据不得假定。 |
| ARC-044 | 社区托管者 MUST 独立管理凭据；不得共享部署 Secrets 或滥用免费配额。 |
| ARC-045 | 外部 Wiki、教程、视频、文档等 MUST 可作为独立可检索的知识资源；链接与知识事实、证据用途分离。 |
| ARC-046 | 外部资源的声明适用范围、来源和可用性 MUST 独立于游戏机制验证；不得因链接存在而断言目标包机制成立。 |
| ARC-047 | 默认仅保存链接及合法元数据；外部全文、媒体及原始分析材料非必需公开资产。 |
| ARC-048 | 外部链接失效、不可访问或未检查 MUST NOT 解释为相关知识不存在；任何检查或导入不得越过网络、许可和安全边界。 |

## 3. 五个核心模块

```mermaid
flowchart TD
    Manual[人工录入] --> Write[Write SDK / 导入]
    Extract[离线 Analyzer / 可选运行时提取 / 确定性推导] --> Write
    Import[外部导入] --> Write
    Author[可选 LLM Authoring] --> Write
    Write --> Repo[Repository: 分层权威源 校验 事务]
    Repo --> Compile[Compiler: 组合 覆盖 影响 有效视图]
    Compile --> Dist[Distribution: 分区发布 静态节点 可选联邦目录]
    Dist --> Query[Query / Read SDK]
    Query --> Site[Rspress 玩家站]
    Query --> CLI[程序 / CLI]
    Query --> Retrieval[可选 LLM Retrieval]
    Protocol[Protocol: 公共知识契约] -.-> Repo
    Protocol -.-> Compile
    Protocol -.-> Dist
    Protocol -.-> Query
    Protocol -.-> Write
    Query -. 可选只读上下文 .-> Author
```

| 模块 | 职责 | 边界 |
| --- | --- | --- |
| Protocol | 信封、类型、身份、范围、Layer、引用、规范化 | 纯契约和无 I/O 校验；不拥有状态 |
| Repository | 分区授权、分层源、事务、版本、冲突、证据 | 唯一授权写入边界；输出固定源状态 |
| Compiler | 固定已接受 Layer/依赖组合、传播影响、生成视图、索引、数据块及文档 | 不审核、不更改权威源、不访问托管凭据 |
| Distribution | 分区发布、归档、联邦目录、容量、镜像、验证、切换和撤回 | 不推断知识、不改变内容语义 |
| Query | 静态发现、读取、检索、解析、过滤、关系及引用 | 只读；不依赖 Repository 运行环境或生产者 |

Write SDK 为 Repository 前的轻量导入/提案接口；Read SDK 是 Query 公共接口。人工、提取器、外部资料/链接导入器及模型是适配者。CLI 可调用受权管理入口。Rspress 仅是应用层；不决定协议。确定性计算依赖固定读取接口，若保存结果则另行提交变更。核心实现可按职责组织在同一语言包中，先不引入微服务、插件运行时、通用推理引擎。

## 4. 知识与事务

[KNOWLEDGE](KNOWLEDGE.md)、[IDENTITY](IDENTITY.md)、[SCOPE](SCOPE.md)、[TYPES](TYPES.md) 是公共语义契约。核心持久化模型为 Record、Content、Binding、Evidence、ChangeSet、Snapshot、Release；Layer、Composition Plan、Profile、类型注册、目录/分区等为支持性元数据。源 Binding 按 Layer + Logical ID；有效投影按 Snapshot + Logical ID。[LAYERS](LAYERS.md) 定义组合、覆盖和依赖固定。Entity/Claim/Relation/Document/ExternalResource 是类型类别，Revision 是 Record 的不可变版本；本地化、证据链接和状态是组成数据而非必须独立服务。发布物可聚合常用展示字段、证据摘要和索引。多元配方不强制拆成丢失数量及角色的三元组。[EXTERNAL-RESOURCES](EXTERNAL-RESOURCES.md) 定义可独立检索的 Wiki、教程、视频与其他参考资源；不引入外部内容托管服务。

[REPOSITORY](REPOSITORY.md) 定义最小权威源、受信写入及对象级 CAS。读写接口均不要求贡献者理解全部内部对象。初期人工审批可由受保护的 Git 合并提供，程序按明确策略批量提交；不建设账户系统和复杂审核平台。[OFFLINE-ANALYSIS](OFFLINE-ANALYSIS.md) 与 [CHANGE-DETECTION](CHANGE-DETECTION.md) 定义独立生产工具、报告和影响证据；Analyzer 可移除，Compiler 只消费已接受的标准知识、组合计划与影响元数据。

## 5. 存储与发布

[STORAGE](STORAGE.md) 和 [PUBLISHING](PUBLISHING.md) 为必需契约。逻辑对象与物理定位分离；初期可以使用固定批次和完整索引重建验证语义，规模化阶段使用不可变追加块、分片分页、持久位置清单和可达性保留，避免重复打包未变内容。权威源和发布归档分别持久保存，临时 CI、CDN 或平台回滚窗口均不是唯一归档。

Web、Data、Index、Docs 是逻辑角色，可合并或分布于多个静态节点。默认 Cloudflare Static Assets，不设置运行时脚本入口；允许其他静态后端。节点上限与容量由可配置适配器提供，不写死入知识协议。文件数量、字节、构建额度、保留预算超限时须给出规划或拒绝发布。

公开根只指向不可变 Release；新对象及历史热保留集先发布、再验证、最后切换根。各边缘节点可能短期不同步，允许不同会话固定不同完整发布，不承诺全球原子切换。回滚切换指针，不简单回滚物理节点版本。MC 版本、整合包当前发行版、知识审计、发布回滚与跨分区依赖具有不同保留策略。旧整合包历史不要求在线；仍被保留组合引用的基础层不可误删。[FEDERATION](FEDERATION.md) 与 [DEPLOYMENT](DEPLOYMENT.md) 定义独立、分区和镜像部署、目录准入、固定依赖及责任。

## 6. 查询与 LLM

[QUERY](QUERY.md) 定义固定目录（如有）/Release/依赖/Snapshot 的只读会话、资源预算、状态和分页。支持独立 MC/Mod 基线与整合包有效视图，默认不将基线、预测或未知结果冒充有效事实。常用检索以 ID、资源标识、名称、关键词和关系索引为主；图遍历必须有界，向量及语义推理非核心。

| | LLM Authoring | LLM Retrieval |
| --- | --- | --- |
| 输入 | 用户明确贡献的材料、类型说明、可选只读上下文 | 用户问题、环境、已发布快照 |
| 输出 | 待校验提案及未决引用 | 只读上下文、证据及引用 |
| 接口 | Write SDK，可选 Read SDK | 仅 Read SDK 或静态文档 |
| 权限 | 无审批、直接持久化及发布权 | 无写入能力 |
| 交付 | 独立提取指南、结构化 Schema、导出 | 独立发现、导航、引用、可选查询工具 |

两者可独立移除。普通网页 LLM（L1）只保证存在静态语义导航和可读内容，不保证平台可联网或能完成任意语义查询；支持代码/SDK（L2）和工具调用（L3）为更强可选接口。MCP 与模型 API 不作为核心依赖。查询回答中的推断不自动进入写入流程。

## 7. 安全、信任和治理边界

核心不执行来源中的提示词或脚本。不可信 Schema 限制大小、深度、递归、正则及计算预算，禁远程引用；复杂插件由受信维护者安装。HTML/Markdown 作为数据安全渲染，禁止未经批准 MDX 执行。哈希验证完整性不验证真实性；预览使用配置的 HTTPS 发布源作为信任根，正式公开分发及公开联邦准入前实现并测试发布认证、目录授权、密钥轮换与防回滚策略。签名不证明事实本身正确。原始敏感证据禁止写入公开 Git 历史或发布资产；许可证、再分发权限及撤回机制见 PUBLISHING。PR 校验与受权部署分离。

## 8. 实现、验证与阶段

初期目标目录：specs/、protocol/、core/repository/、core/compiler/、core/distribution/、sdk/read/、sdk/write/、cli/、site/、deploy/、fixtures/、tests/、benchmarks/；可选 tools/analyzer/、integrations/llm/authoring 与 retrieval。按实际实现增设目录，不预建空框架。

先以合成类型及合成分析报告完成分层录入—校验—接受—组合—静态查询的纵向闭环，并用两个独立本地静态源验证固定联邦依赖，再完善治理及规模化发布。保留可复用的 Rspress 官方主题、静态部署思想及测试目标，允许重写旧编译器、SDK、格式和配置。所有性能指标通过合成基准验证；具体初始预算由 STORAGE/QUERY 和 ROADMAP 确定。见 [测试场景](examples/README.md)。

本次修订不发布站点、不引入真实数据、不修改运行代码。
