# MPKB 架构评审修订追踪

本版 0.4.1-draft 基于 0.4.0-draft（7057a472cccd270566074cfb84d7eba7bedbb065）进行收敛修订。以下保留上一轮 0.4.0 的精简取舍；本轮细化以各现行规范与下节整改为准。旧版评审和重型联邦方案可在 Git 历史查看，不再构成现行强制约束。

| 审查项/需求 | 本版取舍 | 规范 |
| --- | --- | --- |
| 实际规模、单人维护 | 1–100 包，模块化单体，Git 权威源，简化为 28 项约束 | ARCHITECTURE / ROADMAP |
| 源身份与覆盖 | 项目/发行系列/构件分离、类型槽位与稳定 ID 分离；合法多值 | IDENTITY / TYPES / LAYERS |
| 任意继承复杂性 | 三主要层，固定基础候选 + 一次 add/replace/mask；撤销覆盖通过源修改 | LAYERS |
| 声明/实际行为混淆 | 明确 claim_kind，静态预测为方法+适用性；覆盖领域独立 | KNOWLEDGE / SCOPE |
| 事务、历史膨胀 | Git 提交/PR/校验和确定性导入，取消独立 ChangeSet、父修订链与重放账本；历史引用不强制在线 | REPOSITORY / PUBLISHING |
| 离线分析 | 默认文件/机制组、缓存/适配能力、证据和未知影响，M3 优先；深度/运行时可选 | OFFLINE-ANALYSIS / CHANGE-DETECTION |
| 游戏及包版本 | 保留 MC 基础、当前包有效机制和仍需的 Mod 例外；不强制旧包在线，短期发布回滚独立 | SCOPE / PUBLISHING |
| 多个 MPKB | 每个 Fork 独立；P1/P2 静态发现和选定实例只读；可选 P3 固定导入，P4 后置；取消联邦权威、保留承诺及签名网络 | INTEROP / DEPLOYMENT |
| 存储与索引 | 先全量有效索引、分块/正文复用；按域增量，差异索引仅实测需要 | STORAGE / STATIC-INDEX |
| 网页 LLM 准确性 | 普通 HTML 路由、语义索引、有效短摘要；长文共享；不让模型重算继承 | QUERY / STATIC-INDEX |
| 外部知识 | 全局参考资源记录+独立关联范围；链接与事实证据分开 | EXTERNAL-RESOURCES |
| 容量 | 完整短摘要独立计费，1/10/100 包负载、实际发布并集与归档 | STORAGE / DEPLOYMENT |

安全与版权不因精简取消：受信 Git 构建、不可信输入隔离、HTTPS origin 信任边界与完整性校验、请求预算、撤回优先、许可及来源追踪。明确不考虑旧架构兼容。本次确定设计约束和拟议格式，实际 Schema、性能、LLM 检索效果与平台限制尚待实现/实测；不部署。

## 0.4.1 深度审计整改

| 优先级/事项 | 修订决定 | 规范 |
| --- | --- | --- |
| P0 物理投影 | Content Block、Effective Row Block、Index Projection 分离；直接定位、字典共享、独立行哈希；容量不漏计有效行 | STORAGE / STATIC-INDEX |
| P0 读取放大 | search 返回紧凑摘要，get 按需读 Row/Content，证据独立分页；超限游标不跳过或原地空循环 | QUERY / STATIC-INDEX |
| P0 条件覆盖 | 基础槽位+已知封闭有限条件单元，明确前态；未知条件保留诊断，不引入通用求解器 | LAYERS / IDENTITY / TYPES / SCOPE |
| P0 自动产出对账 | 稳定生产批次/项归属、full vs incremental、仅完整域可提撤销；旧输入失效及人工/独立证据保留；脚本净操作 | REPOSITORY / OFFLINE-ANALYSIS / CHANGE-DETECTION |
| P0 HTML 路径 | 预先确定包级 doc_revision 路径及清单字节哈希，普通双向链接无哈希循环；跨修订写放大实测 | STATIC-INDEX / PUBLISHING |
| P0 证据命题值 | 固定 claim fingerprint、观察范围及 supports/refutes/background；不同值/条件不自动复用，证据冲突不按状态排序 | KNOWLEDGE / IDENTITY / SCOPE |
| P1 旧配方身份、集合及角色 | 可靠来源键或独立候选；成员与配方关系分解、有界合并；角色和概率不丢失 | IDENTITY / TYPES / STATIC-INDEX |
| P1 网页 LLM | 高频入口、可读名称范围、按产物聚合；固定修订/当前入口及搜索引擎过时风险提示 | STATIC-INDEX / QUERY |
| P1 容量与构建 | 有效行、实际 posting、导航及路径并集独立计费；百包假设约 12.34 GiB（额外资产/回滚未计），支持分批与独立知识仓库、持久归档 | STORAGE / REPOSITORY / DEPLOYMENT |
| P1 实例互联 | 明确 local_catalog、allowed_origins、聚合预算、故障隔离；远程跳转与本站必要节点 CORS 区别 | INTEROP / DEPLOYMENT |
| P1 发布竞争/保留 | 同一实例串行写入与前态确认；当前在线、上一默认在线或可恢复冷归档、配置会话窗口；不强制七天 | PUBLISHING |
| P1/P2 开发收敛 | M2 早期 10万–100万有效行基准；固定代表类型+受信注册、CLI/内部写入库；复杂 DSL、差异索引及全网检索后置 | ROADMAP / TYPES |

选择包级固定文档修订而非逐页哈希文件名，接受单包修订时的路径写放大以简化链接和验证；按实际基准再决定是否需要主题级优化。当前规范仅设计，不声明代码已实现、实际免费部署容量或模型检索效果。没有部署。
