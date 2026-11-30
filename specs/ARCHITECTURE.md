# MPKB 总体架构与设计规范

版本：0.2.0-draft（架构评审修订版）  
状态：开发基线；不是已实现功能声明。MPKS 0.2.0-draft 在 M1 通过一致性测试前仍允许破坏性调整。

## 1. 定位与边界

MPKB 是面向 Minecraft 及其整合包的版本化、可扩展、静态优先知识库框架。现阶段交付的是经过合成数据验证的完整基础设施，而不是实际整合包知识。核心不得要求模型、在线数据库、常驻后端或付费服务。百万级是需要实测的目标，不是当前能力或永久免费承诺。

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
| ARC-017 | 不要求兼容 0.1 原型。旧实现仅作为 Git 历史及替代前的可运行参考。 |
| ARC-018 | 已接受的权威知识源与发布产物 MUST 分离；索引、UI、缓存不是事实源。 |
| ARC-019 | 跨节点读取 MUST 固定 Release；失败不得混用其他 Release 的资产。 |
| ARC-020 | 稳定身份与内容相等 MUST 分开；资源引用解析必须在明确 Profile / Snapshot 内进行。 |

## 3. 五个核心模块

```mermaid
flowchart TD
    Manual[人工录入] --> Write[Write SDK / 导入]
    Extract[程序提取与确定性推导] --> Write
    Import[外部导入] --> Write
    Author[可选 LLM Authoring] --> Write
    Write --> Repo[Repository: 校验 治理 权威源 事务]
    Repo --> Compile[Compiler: 有效视图 数据块 索引 文档]
    Compile --> Dist[Distribution: 发布清单 静态节点]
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
| Protocol | 信封、类型、身份、范围、引用、规范化 | 纯契约和无 I/O 校验；不拥有状态 |
| Repository | 接受策略、事务、版本、冲突、证据、权威源 | 唯一授权写入边界；输出固定源状态 |
| Compiler | 读取固定已接受状态、生成视图、索引、数据块、文档 | 不审核、不更改权威源、不访问托管凭据 |
| Distribution | 归档、容量、定位清单、部署、验证、切换和撤回 | 不推断知识、不改变内容语义 |
| Query | 静态发现、读取、检索、解析、过滤、关系及引用 | 只读；不依赖 Repository 运行环境或生产者 |

Write SDK 为 Repository 前的轻量导入/提案接口；Read SDK 是 Query 公共接口。人工、提取器、导入器及模型是适配者。CLI 可调用受权管理入口。Rspress 仅是应用层；不决定协议。确定性计算依赖固定读取接口，若保存结果则另行提交变更。核心实现可按职责组织在同一语言包中，先不引入微服务、插件运行时、通用推理引擎。

## 4. 知识与事务

[KNOWLEDGE](KNOWLEDGE.md)、[IDENTITY](IDENTITY.md)、[SCOPE](SCOPE.md)、[TYPES](TYPES.md) 是公共语义契约。核心持久化模型为 Record、Content、Binding、Evidence、ChangeSet、Snapshot、Release；Profile 和类型注册为支持性元数据。Entity/Claim/Relation/Document 是类型类别，Revision 是 Record 的不可变版本；本地化、证据链接和状态是组成数据而非必须独立服务。发布物可聚合常用展示字段、证据摘要和索引。多元配方不强制拆成丢失数量及角色的三元组。

[REPOSITORY](REPOSITORY.md) 定义最小权威源、受信写入及对象级 CAS。读写接口均不要求贡献者理解全部内部对象。初期人工审批可由受保护的 Git 合并提供，程序按明确策略批量提交；不建设账户系统和复杂审核平台。

## 5. 存储与发布

[STORAGE](STORAGE.md) 和 [PUBLISHING](PUBLISHING.md) 为必需契约。逻辑对象与物理定位分离；初期可以使用固定批次和完整索引重建验证语义，规模化阶段使用不可变追加块、分片分页、持久位置清单和可达性保留，避免重复打包未变内容。权威源和发布归档分别持久保存，临时 CI、CDN 或平台回滚窗口均不是唯一归档。

Web、Data、Index、Docs 是逻辑角色，可合并或分布于多个静态节点。默认 Cloudflare Static Assets，不设置运行时脚本入口；允许其他静态后端。节点上限与容量由可配置适配器提供，不写死入知识协议。文件数量、字节、构建额度、保留预算超限时须给出规划或拒绝发布。

公开根只指向不可变 Release；新对象及历史热保留集先发布、再验证、最后切换根。各边缘节点可能短期不同步，允许不同会话固定不同完整发布，不承诺全球原子切换。回滚切换指针，不简单回滚物理节点版本。历史游戏版本、知识修订及网站发布具有不同保留策略；例外撤回明确记录。

## 6. 查询与 LLM

[QUERY](QUERY.md) 定义固定 Release/Profile/Snapshot 的只读会话、资源预算、状态和分页。常用检索以 ID、资源标识、名称、关键词和关系索引为主；图遍历必须有界，向量及语义推理非核心。

| | LLM Authoring | LLM Retrieval |
| --- | --- | --- |
| 输入 | 用户明确贡献的材料、类型说明、可选只读上下文 | 用户问题、环境、已发布快照 |
| 输出 | 待校验提案及未决引用 | 只读上下文、证据及引用 |
| 接口 | Write SDK，可选 Read SDK | 仅 Read SDK 或静态文档 |
| 权限 | 无审批、直接持久化及发布权 | 无写入能力 |
| 交付 | 独立提取指南、结构化 Schema、导出 | 独立发现、导航、引用、可选查询工具 |

两者可独立移除。普通网页 LLM（L1）只保证存在静态语义导航和可读内容，不保证平台可联网或能完成任意语义查询；支持代码/SDK（L2）和工具调用（L3）为更强可选接口。MCP 与模型 API 不作为核心依赖。查询回答中的推断不自动进入写入流程。

## 7. 安全、信任和治理边界

核心不执行来源中的提示词或脚本。不可信 Schema 限制大小、深度、递归、正则及计算预算，禁远程引用；复杂插件由受信维护者安装。HTML/Markdown 作为数据安全渲染，禁止未经批准 MDX 执行。哈希验证完整性不验证真实性；预览使用配置的 HTTPS 发布源作为信任根，正式公开分发前制定并测试发布认证、密钥轮换与防回滚策略。签名不证明事实本身正确。原始敏感证据禁止写入公开 Git 历史或发布资产；许可证、再分发权限及撤回机制见 PUBLISHING。PR 校验与受权部署分离。

## 8. 实现、验证与阶段

初期目标目录：specs/、protocol/、core/repository/、core/compiler/、core/distribution/、sdk/read/、sdk/write/、cli/、site/、deploy/、fixtures/、tests/、benchmarks/；可选 integrations/llm/authoring 与 retrieval。按实际实现增设目录，不预建空框架。

先以合成类型完成录入—校验—接受—编译—静态查询的纵向闭环，再完善治理及规模化发布。保留可复用的 Rspress 官方主题、静态部署思想及测试目标，允许重写旧编译器、SDK、格式和配置。所有性能指标通过合成基准验证；具体初始预算由 STORAGE/QUERY 和 ROADMAP 确定。见 [测试场景](examples/README.md)。

本次修订不发布站点、不引入真实数据、不修改运行代码。
