# MPKS 通用知识模型

目标协议：0.2.0-draft。本文定义逻辑对象及不变量，不锁定文件布局、数据库或最终字段拼写。示例中的游戏内容均为虚构。

## 1. 对象及职责

| 对象 | 职责 |
| --- | --- |
| Entity | 可独立识别的对象，如物品、机器、任务、维度 |
| Claim | 一个可陈述、可支持或反驳的事实 |
| Relation | 带方向、角色、条件的关系；允许 n 元关系 |
| Document | 教程、经验、机制说明等半结构化正文 |
| Content | 带类型及类型版本的不可变正文 |
| Localization | 语言相关的名称、别名、翻译和展示文本 |
| Evidence | 原始观察、文件、源码、资料、计算记录及其定位 |
| EvidenceLink | 证据对某知识修订在某范围的支持/反驳/背景关系 |
| Revision | 稳定逻辑知识的一次不可变修订，引用 Content 和父修订 |
| Binding | 在某个适用环境内选用的修订及相关证据、状态 |
| Snapshot | 精确环境下的有效绑定集合、覆盖及冲突信息 |
| Proposal | 对权威源提出的待校验变更事务 |
| TypeDefinition | 类型注册、Schema、引用与索引语义 |
| Release | 发布快照及所有物理资产、协议版本、完整性根的清单 |

Entity、Claim、Relation、Document 等是语义类别，不意味着每类必须建立独立数据库。所有知识内容均可使用公共 Content 封装；一条配方可以是包含多个输入、输出和条件的强类型 Relation。

## 2. 内容模型

强制保持以下层次独立：

- Content：类型 ID、类型版本、正文 payload。参与内容哈希；不含逻辑 ID、贡献者、整合包范围、物理位置和审核状态。
- Identity：稳定逻辑 ID 及实体注册信息、别名映射，定义见 IDENTITY。
- Revision：逻辑 ID、content hash、父修订、变更来源引用。版本化，不可原地修改。
- Binding：精确环境或适用选择器、修订、证据链接、状态；同一内容可以绑定多个环境。
- Localization：按语言关联逻辑 ID 或精确修订；译名不是唯一身份。
- Storage：物理块、行位置、节点和哈希，完全不进入知识正文。

例：配方的内容可以表达为：

```json
{
  "type": "minecraft:recipe",
  "type_version": "1.0.0",
  "payload": {
    "recipe_type": "example:pressing",
    "inputs": [
      {"entity": "mpkb:demo/entity/iron_dust", "amount": "2", "unit": "item"}
    ],
    "outputs": [
      {"entity": "mpkb:demo/entity/steel_ingot", "amount": "1", "unit": "item"}
    ]
  }
}
```

相同 Content 可在不同整合包复用。主体、对象和配方输入输出等引用应使用稳定逻辑 ID，并按当前绑定环境解析；涉及证据和可复现计算时必须固定 Revision 或 Snapshot 引用。仅靠显示名称不能建立唯一引用。

## 3. 三种知识表达

1. 强类型：精确字段及确定性语义，适于物品、流体、配方、任务等。
2. 通用 Claim / Relation：主体、已注册谓词、对象或带类型的值、条件；允许有角色的多参与方。陌生机制可以以通用事实或文档表达，不强制临时设计专用类型。
3. 半结构化 Document：语言标记、正文、结构化引用和依赖，适于教程、经验、问题排查等。引用不能用不可解析的显示名称代替。

通用 Claim 的逻辑示例：

```json
{
  "type": "mpkb:claim",
  "type_version": "1.0.0",
  "payload": {
    "subject": "mpkb:demo/entity/press",
    "predicate": "mpkb:requires_condition",
    "object": {"kind": "literal", "datatype": "boolean", "value": true},
    "conditions": [
      {"predicate": "demo:operation", "value": "example:pressing"}
    ]
  }
}
```

正式 Schema 会定义每类谓词的参数及取值约束。任意文本描述可以作为文档或证据，不应伪装成可确定性计算的事实。

## 4. 数值、条件与未知

精确量使用十进制字符串及显式单位，不把显示文本当作数值。计数、分数、区间、概率、温度等需有适当 datatype 及验证规则。JSON 缺字段表示未提供；显式 unknown 表示已识别但不知；not_applicable 表示不适用；0 表示已知零；negative claim 表示有证据的否定。各类型决定允许哪些状态，禁止用 null 同时表达所有含义。

条件是知识成立的业务条件（通电、温度、机器等级）；Scope 是游戏环境适用范围，两者不得混用。条件应支持类型化表达及可解释的自由文本补充。无条件字段不能被推断为无任何限制。复杂条件无法由程序判定时返回 indeterminate，而不是任意求值。

## 5. 证据与生产者

Evidence 至少可描述证据种类、来源定位、适用环境、采集方式、原始内容哈希（若可获得）、取得时间、许可证及公开限制。可保存公开 URI、文件路径+哈希、代码提交+行范围、实测记录或人工描述；敏感材料可仅保留授权范围内的摘要/引用。

EvidenceLink 关联证据、目标修订和范围，并声明 supports、contradicts 或 contextualizes。证据不能只挂在物品 ID 上而不说明支持哪个事实、哪个版本。独立证据的判定由治理策略执行，不能仅按不同 URL 计数。

生产者 provenance 单独记录 manual、extractor、importer、derivation 或 llm_assisted，及工具版本、操作者/贡献者引用。LLM 使用源码形成知识时，生产方式为 llm_assisted，证据是源码定位，不把模型回答当作源码本身。

## 6. 知识层次与依赖

| 层次 | 说明 |
| --- | --- |
| 原始证据 | 文件、日志、实验、观察、资料 |
| 原子知识 | 可独立验证的事实、结构化记录 |
| 派生知识 | 由指定修订及可复现算法计算 |
| 综合知识 | 人工或可选 LLM 组织多个事实形成说明 |

派生知识必须固定依赖修订及推导算法标识/版本、必要参数。综合文档应记录关键依赖及引用。依赖更新后应标记需要复核或重新计算，不覆盖旧修订。旧快照仍能解析其原依赖。可执行推导图应拒绝环或明确有界处理；普通知识关系允许循环。

## 7. 修订、绑定及状态

一个逻辑 ID 可对应多个不可变修订。同一精确环境的有效快照对每个逻辑 ID 至多选定一个正常有效修订；有争议的候选修订由显式冲突记录引用，不静默丢弃。不同逻辑 ID 间的矛盾也可进入冲突记录。删除或撤销属于有历史的治理事件，不直接删除内容对象。

三个独立状态维度：

| 维度 | 示例状态 |
| --- | --- |
| 审核 | pending / accepted / rejected |
| 证据 | unverified / corroborated / verified |
| 有效性 | active / disputed / superseded / retracted |

审核通过不代表实测验证，旧版有效不代表新版有效。状态及证据可随修订或范围绑定更新，而不改变相同正文的内容哈希。正式的状态转换、权限和冲突选定规则在治理子规范定义。

## 8. 变更提案

写入契约是提案，不是公开资产修改。支持 add、update、supersede、retract、merge、add_evidence、add_relation、report_conflict、change_scope。提案包含协议版本、操作/事务 ID、目标逻辑 ID 或新 ID、预期基础修订（新增要求不存在）、范围、候选内容、证据、生产者信息、未决引用。相关操作可组成原子事务。

无论人工还是 LLM，无法解析的引用不能进入已接受快照；应显式返回候选项、冲突或待确认状态。未经授权的提案不能直接获得发布权限。重复操作、基础修订不一致、引用丢失或范围错误应明确拒绝或进入冲突处理。完整 Schema 和事务语义由 GOVERNANCE 规范确定。

## 9. 边界

本模型不依赖游戏版本、模组加载器、存储平台、模型或网页。来源可不公开全文，但必须能区分证据不可访问与未提供证据。所有合成示例必须显式标记 synthetic。正式生产不得将演示内容伪装成真实整合包数据。
