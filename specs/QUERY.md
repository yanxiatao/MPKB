# MPKB 只读查询契约

版本：0.4.1-draft。Read SDK 使用纯静态发布资产；可选 MCP/CLI 不要求部署动态服务。STATIC-INDEX 为具体索引与摘要格式，INTEROP 为实例发现。

## 1. 查询上下文

先发现/选择实例和明确 Pack/MC/Mod baseline；平台项目 ID/别名/MC 版本消歧，多来源分列；默认当前只解析一次，旧版本请求不偷换。打开目标 origin 的 current、校验固定 Release 和 View ID/manifest/hash，固定实际包版本、规则模式及资源映射。目录缓存仅提示；查询阶段核对当前目标实例，不能把路由旧版本当事实。单次会话固定一个实例的发布和视图；显式跨包/实例比较分别打开并标来源。未知协议返回 unsupported。无跨实例运行时依赖，无客户端重放继承。

## 2. 基本接口

find_modpack、listMinecraft/listMods/listPacks、open_pack/open_view；resolveResource、search_knowledge、recipesByOutput/recipesByInput、subject/relations、find_resources；get_knowledge、get_evidence。默认 search/关系检索从索引返回可筛选紧凑摘要、状态、角色/条件与定位，不默认下载所有完整正文；get_knowledge 对用户选择的命中读取固定有效行及必要 Content，get_evidence 按需分页。名字为拟议 SDK 接口；M2 定义最小真实 API。先精确 ID、原生资源/slot、名称/别名及固定词匹配；稳定排序，未识别语义不猜。批量、过滤、分页按需，不强制向量库或复杂自然语言推理。

## 3. 结果语义

| 维度 | 初始含义 |
| --- | --- |
| execution | ok / retriable_error / invalid_request / integrity_error / unsupported / retired / withdrawn / unavailable |
| existence | found / confirmed_absent / unknown（对应明确 claim_kind/domain） |
| state | selected / masked / conflict / reference（投影状态） |
| applicability | confirmed / statically_resolved / inferred / baseline_only / unknown / not_applicable |
| impact | none_known / potential / changed |
| coverage | complete / partial / unknown / not_applicable（领域及观察层次） |
| completeness | complete / partial / truncated（本次查询，非游戏覆盖） |
| pagination | next_cursor 或 null |

按需返回 scope_match、冲突候选、证据方法及范围；不要求每维度都独立持久化。结果包含来源 instance、Release、View/manifest、实际 MC/包版本、模式、slot/knowledge ID、来源及固定文档/必要证据定位；搜索只返回摘要，明确 detail_available/continuation 等续读状态，不能把摘要省略字段当实际缺失。配方角色/概率、条件单元及关键状态必须可辨。默认选定/预测/推定明确分组，可过滤仅确认；masked、baseline/reference、unknown、conflict 可见但非已确认实际事实。declaration confirmed 不代表 effective_behavior confirmed。精确未命中、外站/peer 失败、预算截断、旧包退役均不自动 confirmed_absent；只有足够命题级证据/完整有限域可否定。返回错误及部分结果不混入损坏对象。外部资料是独立参考结果。

## 4. 有界读取

索引分片、posting 分页、直接 Effective Row / Content block 定位见 STATIC-INDEX；search 的索引页自带紧凑摘要，get 才读取所选详情，证据另按需。合并批量请求及缓存，避免逐条串行 JOIN。例如 20 个分散的 384 KiB 数据块需 7.5 MiB，仅取摘要不得产生这种读取放大；批量 get 按实际字节/请求预算逐批返回，非一次保证全详情。缓存已验证字节按哈希；语义/资源解析按固定实例、Release/View/manifest 与键隔离。默认搜索摘要 20 条/页、最多 100（详情批量另按预算）；每次 search/get 初始软目标 12 次静态请求/1 MiB 解码字节，硬停止 32 次/4 MiB/10 秒（可配置实验值）；关系深度 2/100 节点。发现、目录重验证、重试、预取均纳入总预算并单独报告。P2 先选择一个实例而非向所有 peer 扇出；超限 partial/truncated 及可继续游标/明确下一步；已编译集合关系只做有限查找/合并与去重。游标固定上下文、归一化查询、过滤、稳定排序、未消费位置（多源关系需保留有界合并状态），不允许任意 URL；分页只在成功返回/确定过滤完成的结果后推进，不跳过尚未返回的命中，不反复产生同一空页。遇单项无法在硬预算内取回，返回明确的预算超限原因及更小详情分页/细化条件（execution/完整性仍用 §3 状态），不发无法推进的相同游标；合并集合 posting 时若无法有界地确定全局下一排序项，可提供明确不完整的分组结果或要求缩小查询，不声称全局排序/分页已完整；不能保证任意大完整合并在单次预算内完成。旧游标失效要求新会话。不因远程失败退回另一来源并冒充原答案。

## 5. 普通网页与 LLM

L1 为必需的 llms.txt、可索引 HTML 目录、固定语义导航和直接有效摘要（STATIC-INDEX）；从任意已知实例目录选择目标包，然后读目标包版本/主题或名称索引，直接获得实际短结论、状态、来源，按需读共享长文档和外部链接。普通 HTML 从目录进入目标包高频名称/主题分片，避免额外分类跳；固定摘要可包含旧知识修订，即使包发行版相同也须提供核对当前知识入口，回答当前问题先核对；旧引用仍保持固定。无需 JS/哈希计算，不要求 LLM 自行合并默认与覆盖。3–5 次访问是典型目标而非保证；普通网页模型可能不能联网、跟随链接或读取完整页面，可复制上下文作为替代。L2 为必需的 Read SDK 静态读取及互联定位；L3 为可选本地 MCP/工具适配。LLM Retrieval 只读，Authoring 独立提案；外链标题不是已读正文。

## 6. 验收

同一输入的结构化/HTML 结论、无 JS 典型检索、名称与集合关系、精确版/来源消歧、两个独立实例互联及失效、未知/争议/截断、旧发布固定/旧包退役、超大 posting 游标与损坏块；分别报告 cold/warm search 和单条/批量 get 请求、下载字节、延迟、游标推进、导航跳数及文件数；M2 提前用 10万–100万有效行代表负载测分散块、集合、大 posting、中文别名、魔改及旧文档路径。模型联网及检索成功率另行测试。
