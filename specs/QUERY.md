# MPKB 只读查询契约

> 0.6.0 阶段说明：本文旧有效行/哈希/物理定位为 I2 可执行基线；I3–I5 新目标以 [INCREMENTAL](INCREMENTAL.md) 为准，正式切换时整体替换，不保留旧格式兼容。

版本：0.6.0-draft。Read SDK/CLI/可选 MCP 共用静态读取；无需旧查询接口兼容。

## 1. 固定上下文

选择实例、Pack/MC/Mod baseline、包版本和模式；项目/别名消歧，多来源分列。打开目标 origin current，验证 Release、View ID/manifest/hash、环境、布局和节点根；目录仅发现提示。会话不追随 current，明确旧包版本不偷换；跨包/实例独立固定。未知格式 unsupported，不重放继承或跨实例依赖。

## 2. 查询接口

| 接口 | 语义 |
| --- | --- |
| find_modpack / open_pack / open_view | 发现与打开固定目标 |
| resolveName(name, options) | 名称/别名精确发现，返回对象或直接知识候选，不展开关联知识 |
| resolveObject(coordinate) | 完整对象键、解析/存在提示、方向入口 |
| getObjectRelations(object, relationKind, options) | 关系、可筛选摘要/参与项、稳定分页 |
| searchKnowledge(query, options) | ID/slot、直接知识标题或声明支持的搜索模式 |
| getKnowledge(reference, options) / getEvidence | 验证固定命中，按需行/正文/证据 |

recipesByInput/Output 可为对象关系便利方法，input 支持已编译集合有界合并；subject/relations、find_resources 可封装对象接口，无旧签名义务。名称、provider/变体不确定先候选消歧。句柄绑定固定实例/Release/View/manifest 和完整键，不能是任意 URL。仅承诺已声明模式，不承诺任意 NLP 或全文检索。

## 3. 结果

| 维度 | 含义 |
| --- | --- |
| execution | ok / retriable_error / invalid_request / integrity_error / unsupported / retired / withdrawn / unavailable |
| existence | found / confirmed_absent / unknown（具体 claim_kind/domain） |
| state | selected / masked / conflict / reference / unresolved |
| applicability | confirmed / statically_resolved / inferred / baseline_only / unknown / not_applicable |
| impact | none_known / potential / changed |
| coverage | complete / partial / unknown / not_applicable |
| completeness | complete / partial / truncated（查询非游戏覆盖） |
| pagination | next_cursor 或 null |

对象发现非存在证明；仅引用不证明注册。结果含固定来源、View/manifest、版本/模式、知识 ID/slot/row_hash（或可展开固定引用）、摘要/参与位置、角色/数量/概率/条件、状态、来源及固定文档/详情定位。明确续读，缺字段不代表事实缺失。declaration confirmed 非实际行为 confirmed；诊断及正向分离。未命中、截断、网络失败不是 confirmed_absent，需具体否定证据或完整有限域。损坏对象不混入成功结果。

## 4. 读取与预算

默认共享知识页、去重读取及缓存；优先体积/构建耗时，允许更多有界 GET、定位跳转、摘要传输，不为减少读取而大量复制摘要。普通搜索不默认逐条读完整 Row/Content；getKnowledge 验证固定 View 成员、展开 row_hash 和 content_hash。缓存字节按 hash，语义按固定上下文及布局隔离。

默认请求20条、最大100；预算内可返回较少条和续读。初始软观察值12 GET/1 MiB 解码字节，不作为淘汰高压缩布局的强制目标。单操作初始硬停止32 GET/4 MiB/10秒，部署/客户端可在明确有限配置与测试下调整；读取远程清单不得自行放宽本地预算。每次续页仍独立受限，预算仅用于一次操作而非全库查询承诺。目录、定位、摘要、解码、预取/并发/重试计入；发请求前检查剩余预算，缓存解析也受内存/时间限制。open/发现、关系、名称→关系全链路、单/批详情分别报告。关系深度初始2/100节点，集合扇出超限分组。

关系按 row_hash、候选按声明完整键稳定排序，行内参与项归组。游标绑定实例/Release/View/manifest、键、方向、过滤/排序和未消费位置。只推进返回或确定过滤的项；预算耗尽前返回已经校验的完整命中，游标定位首个未消费项。不跳过/重复/无限相同空页。单项无法预算内取得须明确限制/缩小查询或详情分页。多集合仅有界证明全局顺序才全局分页，否则分组及各续读并标部分。远程失败不换来源冒充。

## 5. 网页与 LLM

L1 必需 llms.txt、可索引目录、固定对象/知识 HTML；名称发现后直接读有效获取、用途、诊断、条件及普通链接，无 JS/哈希计算/客户端继承。玩家与普通网页 LLM 共用唯一知识正文/URL，Rspress Default 不变。引用固定页，核对当前修订；模型联网/跟随链接另测。L2 必需 Read SDK；L3 可选 MCP/CLI。Retrieval 只读，Authoring 独立提案；外链标题不是已读内容。典型3–5跳为目标。

## 6. 验收

重名/无边/多元关系/集合/诊断、分散摘要/高度数、预算及分页、损坏、跨 View 与实例、HTML；冷/热、全链路及分页完成一组结果的总 GET、解码/传输字节、延迟、错误、样本及分位数。体积与构建优先选型见 ROADMAP。

未解析 base 保留一条原符号槽、原条件、`cell=null`、`state=unresolved`、`applicability=unknown` 的记录，详情包含 resolution（scope/provider/condition 原因），可以通过知识 ID、符号槽、名称和诊断关系发现；它不参与有效槽冲突归并、不接受有效 override、不作为已确认的获取方式。明确不适用的来源仍排除。未解析条件不是无条件。
