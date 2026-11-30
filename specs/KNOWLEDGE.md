# MPKS 通用知识模型

目标协议：0.3.0-draft。逻辑契约，不是最终 wire Schema。所有例子为合成知识。

## 1. 核心对象及边界

| 对象 | 含义 |
| --- | --- |
| Record | 一个稳定 logical_id 的不可变修订；引用 Content、父 Record 修订及生产来源 |
| Content | 带类型版本的不可变 payload；可以跨逻辑身份及环境共享 |
| Binding | 一个逻辑 ID 在指定 Layer 中的权威选择/覆盖状态；含 Record 修订或屏蔽操作、证据、范围及状态 |
| Evidence | 来源定位、原始证据摘要、环境、采集方式、公开/许可约束 |
| ChangeSet | 待提交/已接受的原子变更集合及前置条件 |
| Snapshot | 固定组合计划及依赖下某基线或整合包 Profile 的有效投影、资源映射、适用性及覆盖信息 |
| Release | 固定 Snapshot 与类型注册及物理定位清单的发布根 |

Layer、Composition Plan、Profile、类型定义、资源映射、覆盖和本地化是支持性元数据，按规模选择内嵌或分块。Entity、Claim、Relation、Document、ExternalResource 是 Content 的语义类别；Revision ID 是 Record 修订的哈希，不另造一个重复修订对象。EvidenceLink 是绑定证据的结构，不要求独立文件或服务。Binding 也具有自己的不可变状态哈希，证据变化不要求重写 Content 或 Record。

逻辑独立不等于物理独立。常见读取应从实体/搜索索引取得定位和展示投影，从记录块取得正文及必要状态；证据全文和历史按需加载。物理聚合不能成为事实源或改变哈希语义。

## 2. 内容信封及引用

Content 的逻辑字段为 object_kind、format、type、type_version、payload。kind 和 format 固定于协议版本；具体 Schema 在 M1 落定。Content 不含逻辑 ID、生产者、环境、审核、物理位置。类型和类型版本参与哈希。

合成配方例：

```json
{
  "object_kind": "content",
  "format": "mpks/0.3",
  "type": "minecraft:recipe",
  "type_version": "1.0.0",
  "payload": {
    "recipe_type": "example:pressing",
    "inputs": [
      {
        "ref": {"kind": "resource", "registry": "minecraft:item", "id": "example:iron_dust"},
        "amount": "2", "unit": "item"
      }
    ],
    "outputs": [
      {
        "ref": {"kind": "resource", "registry": "minecraft:item", "id": "example:steel_ingot"},
        "amount": "1", "unit": "item"
      }
    ]
  }
}
```

资源引用是上下文符号，不是跨环境语义等价证明。同样的配方 Content 可共享字节，即使在不同 Profile 中解析至不同逻辑实体；使用时必须由固定 Snapshot 的资源映射解析。在已确认有效的投影中，必需实体引用必须唯一解析到目标种类；集合原料引用解析到已定义集合，不要求单一成员。源层上下文符号可待目标组合解析；未决引用不得进入已确认有效结果。语义相同与否还要看映射、条件和适用范围。派生计算和证据必须固定依赖修订或 Snapshot。见 IDENTITY。

Record 具有 logical_id、content_hash、父 Record 修订（新增无父）、生产来源、接受的变更关联；其哈希不得包含尚未生成的 ChangeSet/Commit 哈希，以避免循环，使用预先分配的 operation_id 或反向收录关系。Binding 具有 layer_id + logical_id 的稳定目标键、record_revision 或覆盖操作、状态、证据链接、必要本地化/适用依据及前态。Layer Revision 固定绑定和依赖。Compiler 为每个目标 Snapshot 生成 Effective Binding 投影，至多一个正常选定修订/逻辑 ID，争议候选显式记录。投影不是第二套可编辑源；公共 Record 不需要逐 Profile 重复提交。见 LAYERS。源 Binding 的 logical_id 是组合目标键；跨 authority 覆盖可以选择本地拥有的不同 logical_id 的 Record，但必须明确覆盖目标、预期前态、来源身份及类型兼容性，不隐式改写上游 Record 或建立全局别名。

## 3. 表达方式与条件

- 强类型：配方、物品等确定性数据，保留 n 元关系、输入输出角色、数量、可选/替代关系及有序步骤。
- 通用事实/关系：主体引用、谓词、对象或值、角色、简单条件。谓词可由类型声明；未知语义仅作为可读描述，不进行自动推断。
- 文档：语言、正文和结构化引用，适于攻略、经验及解释。正文不是可直接计算的数据。
- 外部资源：Wiki、教程、视频、官方文档、项目说明等链接及元数据，关联 MC/Mod/整合包/知识主题，独立可检索；不要求把资源转写为事实或文档全文。见 EXTERNAL-RESOURCES。

M1 只要求简单结构化条件（已注册键与相等/集合成员语义）和文本说明；不引入任意表达式或通用逻辑推理。条件是运行条件，Scope/Profile 是游戏知识环境。未声明条件不代表确定无条件；无法判定返回 indeterminate。精确数值用规范化十进制字符串和显式单位；缺字段、unknown、not_applicable、零和有证据的否定具有不同语义，按类型约束，禁止用 null 模糊代替。

## 4. 唯一性、合法多值与冲突

Logical ID 表示稳定事实身份，不是主题名称。来源有可靠原生键时（例如某 Profile 内 recipe registry 的原生 ID），使用稳定来源身份映射；否则分配稳定 ID。类型可声明 deterministic identity_key、conflict_key、cardinality 及条件区分字段，具体规则见 TYPES。

例：机器能耗在已知模式及条件下为 single；矿物在多个维度生成可为 multi/set。多个合法事实不得因主体相同而合并。相同冲突键且已知条件重叠、互斥值时才确定性报告冲突；未知或任意文本条件只报告 possible_conflict。通用语义查重不自动合并。不同来源的相同内容可以各有独立证据；多种配方可共享输入/输出但保持独立身份。

## 5. 证据和生产来源

Evidence 至少含种类、可定位来源、适用环境或观察描述、采集方法、可得时原始哈希和时间、许可证/公开限制。EvidenceLink 连接证据和具体 Record 修订、Layer/目标 Profile 或观察范围，并声明 supports/contradicts/contextualizes；可进一步限定字段，第一阶段允许整条 Record 的支持范围。来源无法访问与未提供来源不同。外部资源 Record 可被 Evidence 引用，但只有具体页面/章节/时间点及所支持的命题经确认后，才能作为该命题的依据；收藏链接本身不提供 verified。禁止把模型总结当成原始文件。

Record 生产来源单独记录 manual、extractor、importer、derivation、llm_assisted 及工具版本/操作者引用。人工和程序不需要 LLM。派生知识记录固定依赖修订、Snapshot、算法版本、必要参数；依赖改变时新视图标记 stale/待复核，旧结果可复现。仅最小依赖记录为核心；自动传播和通用计算引擎后置。

## 6. 状态与历史

分开描述审核（pending/accepted/rejected，主要是提案或决策）、证据（unverified/corroborated/verified）、有效性（active/disputed/superseded/retracted）。未核实不等于错误；接受不等于 verified。有效性与证据状态按 Binding 保存，不原地更新旧状态。证据追加、撤销、改范围必须产生新绑定状态或变更事件，而不改变 Content 哈希。

另行记录 scope_match、目标 applicability、impact 及 evidence method/命题范围（SCOPE/QUERY）。适用性为 confirmed、statically_resolved、inferred、baseline_only、unknown 或 not_applicable；潜在影响是独立维度，不把静态预测、推定或未知标为已实测。已接受但不确定适用的内容可作为明确标注的基线/候选展示，不能进入已确认有效结果；未知影响参与编译。覆盖独立于搜索完整性。分析指纹和工具版本是证据，不进入 Content。

## 7. 提案、事务与查询边界

贡献输入可以是简单的 typed payload、目标环境、来源；Write SDK 将它转换为 ChangeSet，生成 ID、解析引用、形成前置条件。提案不具有批准权限；人工、程序、LLM 全部进入 Repository。变更对象至少有 target kind/key 与 expected state hash（新增要求不存在）；仅检查 Record 修订不足以保护证据和范围。详见 REPOSITORY。

未接受的草稿、冲突候选及私有证据不得误入公开有效视图。读取、计算或模型回答不会自动产生提交。合成数据 MUST 标记 synthetic。M1 最终 JSON Schema 需明确必选字段、引用 union、对象哈希域及错误代码。
