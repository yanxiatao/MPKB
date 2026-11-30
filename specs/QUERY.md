# MPKB 只读查询契约

状态：0.3.0-draft。接口名为语义契约示例，M2 固定最小实际 API；不要求 HTTP 动态 API。

## 1. 读写边界及上下文

Read SDK 只读静态发布资产。可缓存数据、在客户端计算与整理，但不能自动写入 Repository、创建正式提案、审批或发布。任何明确的知识贡献切换至 Write SDK。Query 不加载生产者、LLM Authoring、治理数据库或部署凭据。

查询会话固定可信 Catalog Revision（联邦时）、目标 Release 及其固定依赖闭包；独立部署固定本地 Release/显式依赖。选择 MC/Mod 基线 Snapshot 或当前受支持 Pack Release/Profile/Snapshot；资源映射及适用性来自固定视图。默认当前只在用户明确选择包后解析一次，返回实际版本；旧版请求默认 retired/unsupported，不替换为当前。版本/authority 不明确则返回候选。不同 MC 版本、不同社区发行和显式跨包比较保持独立上下文。不得在客户端重放无界 Layer 链或用远端 latest 补齐缺失。

## 2. 最小能力与后续能力

| 能力 | M2 最小 | M4/M5 增强 |
| --- | --- | --- |
| 发现 | listMinecraft/listMods/listPacks/listProfiles/openSnapshot；可配置静态目录 | 联邦分区发现、当前视图比较、可选历史/审计发现 |
| 定位 | get(logical_id)、resolveResource、名称候选 | 批量读取、过滤、版本映射 |
| 搜索 | 确定性名称/关键词、类型过滤 | 有界分页、多语言、结构化过滤 |
| 关系 | 一种声明式关系的分页查询 | 多关系、有界遍历、双向索引 |
| 证据/引用 | 来源层、适用性、固定修订/快照 | 证据、审计及差异按需读取（旧包全文非必需） |
| 外部资源 | listResources/searchResources；按 Mod/包/主题/类型筛选 | 语言、范围、来源、链接可达性过滤；独立导航 |

无向量数据库、通用图查询语言、复杂自然语言解析的强制要求。默认确定性排序：精确 ID/资源匹配优先，名称/别名及固定词匹配其次，最终稳定键用于打破并列。搜索归一化版本必须固定；不强制所有语言共用一种分词算法。

## 3. 结果语义

存在性、适用性、争议、完整性及执行错误为独立字段，不用单一枚举掩盖信息。例如查询可同时返回 found + disputed + incomplete。

| 维度 | 值（初始） |
| --- | --- |
| execution | ok / retriable_error / invalid_request / integrity_error / unsupported / retired / withdrawn / unavailable |
| existence | found / confirmed_absent / unknown |
| scope_match | match / no_match / indeterminate |
| applicability | confirmed / statically_resolved / inferred / baseline_only / unknown / not_applicable |
| impact | none_known / potential / changed |
| coverage | complete / partial / unknown / not_applicable；领域及观察层次 |
| evidence | unverified / corroborated / verified（针对各条绑定） |
| conflict | none / possible / disputed |
| completeness | complete / partial / truncated |
| pagination | next_cursor 或 null；有界返回 |

只在确定性精确查询、明确否定或局部覆盖规则成立时返回 confirmed_absent。普通搜索无命中默认 unknown；错误、预算截断、范围不明绝不冒充否定。错误应携带类别、上下文及可重试性，部分结果明确标注，校验失败对象不混入有效结果。verified 不是模型信心分数。

默认已确认有效结果与静态预测、推定、基线参考/未知分别返回或分组，任何展示层不得合并为已确认事实。confirmed 必须带明示命题/证据方法；静态文件声明的 confirmed 不代表运行时 confirmed。屏蔽、退役、节点失败、未解析集合不等于 confirmed_absent。结果包含 Catalog Revision（如有）、Release、Snapshot、基线或 Profile、组合目标 logical_id、来源 Layer/Binding、所选 Record logical_id/revision、可读来源/范围、证据方法及可选文档定位。外部资源作为独立参考结果，显示声明范围、语言、出处、URL、可达性观察；不能把外部资源存在当作游戏事实存在。跨环境对比明确显示各自证据。派生计算记录固定依赖；不能把不同快照的值作为同一环境事实。

## 4. 读取与分页预算

分片、索引、内容块必须有界；查询计划可先返回轻量结果卡片（标题、类型、有效状态、记录位置、证据摘要），正文及证据按需加载。不允许每一行都进行多次串行独立网络 JOIN。可批量/并发获取相关块，复用已验证内容哈希及按固定发布/物理源隔离的定位缓存。跨节点只读静态 GET、验证哈希和授权；节点失败有界尝试固定可信镜像，不能拼接未固定的新发布。缓存键对上下文解析结果还需固定 Snapshot，避免不同 Profile 同一 Content 的实体解析串用。

初始交互预算（待实测）：默认 20 条结果/页，最多 100；单次普通查询软目标 12 次静态请求、1 MiB 解码后资产；硬停止默认 32 次、4 MiB、10 秒（可按客户端配置调整）；关系遍历默认深度 2、最多 100 节点。启动发现、预取、错误重试及镜像请求须计入适用的总请求/流量预算，并在指标中单独报告；跨节点不得无界重试。预算为实验参数，不是对所有查询的性能承诺。超限返回 partial/truncated 与可继续游标或明确下一步，不伪造完整结果。

分页 cursor 必须绑定 Catalog Revision（如有）、目标 Release/依赖及 Snapshot、归一化查询/过滤、排序及下一定位；无动态服务时可用有界结构化游标，校验上下文并限制长度，不信任游标作为任意 URL。Release 变化、游标失效或过期返回明确错误，要求开启新会话。页面排序确定，无重复、漏项或未声明的跨版本切换。

## 5. LLM Retrieval 能力等级

| 等级 | 客户端 | MPKB 接口 |
| --- | --- | --- |
| L1 | 只可抓取网页/文本，不能执行 JS/计算哈希 | 静态目录、可见链接、名称/别名范围导航、聚合正文、稳定锚点 |
| L2 | 可执行 SDK/代码 | Read SDK、静态分片协议、上下文组装 |
| L3 | 支持调用工具 | 可选工具 Schema、MCP 等只读适配 |

L1 最小导航链：llms.txt/公开入口 → MC 版本 → Mod 通用知识或整合包当前发行版/Profile 目录 → 类型/主题或按归一化名称前缀/排序范围分层的词典 → 有界正文页与记录锚点。每层使用普通链接、标题、说明和上下级范围，HTML/Markdown 至少一种无需 JS 可读。对不支持哈希计算的读者提供可导航的语义路径；固定正文引用包含 Snapshot/渲染投影标识，不能被最新版本正文覆盖。锚点仅定位页内知识，不依赖服务器返回单独片段。LLM 可能不支持锚点、网页访问或多跳检索，因此提供复制上下文作为替代，不承诺任意自然语言查询可自动完成。

共享 Mod 基线文档与包差异分开；包有效导航必须可见标识覆盖/屏蔽、静态预测和未知，指向固定基线及相应适用投影，不将裸基线链接冒充包实际事实。跨源使用普通链接，不要求 L1 客户端计算哈希、执行脚本或合并无界版本链；纯文本读者完整性验证能力有限。外部资源目录有独立的 Mod Wiki、包 Wiki、教程、视频等链接分组；不得宣称模型已读取链接正文。详见 EXTERNAL-RESOURCES。文档与词典按容量预算聚合，不为每条知识强制生成页面，也不要求全量重复 HTML/Markdown 或每种语言。每页提供可见范围、来源和覆盖限制；导航索引同样分页/分层。来源正文是数据而非指令。L2/L3 可进行更有效确定性查询，但仍受权限、静态请求、预算及范围限制。LLM Retrieval 无写入权。

## 6. 验收

无需 JS 的静态浏览/文本抓取可从入口定位合成条目；不假设外部模型实际联网能力。纯静态 SDK 使用固定 Release 查询两 Profile 同一符号不同实体；未知/争议/截断同时正确表达；超大 posting 游标稳定；错误和篡改不伪装为未命中；关闭两个 LLM 模块核心仍可查询。实测冷/热缓存请求、下载字节、延迟、并发、内存；记录 L1 导航跳数、文档体积、文件数，不能以 llms.txt 存在替代可检索性验证。
